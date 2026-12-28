#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「盐选站」适配器（yanxuan.org，静态归档，sitemap 共 41619 篇，2026-02 后停更）。

站点结构（2026-12 实测）：
- 目录：/sitemap.xml 为索引，指向 sitemap-part-1.xml / sitemap-part-2.xml，
  每条含 <loc> 与 <lastmod>；文章路径 /yanxuan/<首字母>/<专栏>/<标题>/
- 正文：div.content_raw 内为 base64 + zlib 压缩的 HTML 片段（<p>...<br>...），
  Python 标准库即可解压，解压内容为完整正文（末尾带「备案号:」水印，
  由 clean_paragraphs 统一清除）

合规与容量开关（默认关闭）：
- 该站页面声明「只用作试读欣赏，请二十四小时内删除，并支持正版」，
  且体量达 4 万+ 篇，故不随 --sources all 自动抓取；
  需显式设置 SYNC_ENABLE_YANXUANORG=1 才启用，并建议配合 --limit 分批导入。
- 大批量追平时可设 SYNC_WORKERS=N（默认 1）启用 N 路正文预取，
  网络请求并行、去重与落盘仍串行，显著缩短耗时。
"""
import base64
import os
import re
import threading
import urllib.parse
import zlib
from concurrent.futures import ThreadPoolExecutor

from lxml import etree

from base import Article, SourceAdapter, polite_get, session
from cleanlib import clean_paragraphs, clean_title

SITEMAP_INDEX = "https://www.yanxuan.org/sitemap.xml"
EARLY_EXIT_ITEMS = 300  # 已按 lastmod 倒序，连续这么多条已收录即视为追平
_REDUNDANT_RE = re.compile(r"只用作试读欣赏|请二十四小时内删除|版权归作者所有|侵删")
_WS_RE = re.compile(r"\s+")
# 并发预取正文（仅网络请求并行，去重与写盘仍在主循环串行执行）
WORKERS = max(1, int(os.environ.get("SYNC_WORKERS", "1") or "1"))
_TLS = threading.local()


class YanxuanorgAdapter(SourceAdapter):
    name = "盐选站"
    BASE = "https://www.yanxuan.org"
    enabled = bool(os.environ.get("SYNC_ENABLE_YANXUANORG"))

    def health(self) -> bool:
        if not self.enabled:
            print(f"  [{self.name}] 跳过：未设置 SYNC_ENABLE_YANXUANORG"
                  "（大体积归档源，需显式启用；详见 README 版权与容量说明）")
            return False
        try:
            r = polite_get(self.sess, SITEMAP_INDEX, timeout=25)
            if r.status_code == 200 and "<loc>" in r.text:
                return True
            print(f"  [{self.name}] 健康检查失败: HTTP {r.status_code}")
        except Exception as exc:
            print(f"  [{self.name}] 健康检查失败（站点不可达，已跳过）: {exc}")
        return False

    def sitemap_entries(self):
        """解析全部 sitemap 分片，返回 [(标题, URL, 日期, 专栏)]，按日期倒序。"""
        r = polite_get(self.sess, SITEMAP_INDEX, timeout=30)
        parts = [u.strip() for u in re.findall(r"<loc>(.*?)</loc>", r.text)]
        if not parts:
            parts = [SITEMAP_INDEX]
        entries = []
        for part in parts:
            try:
                pr = polite_get(self.sess, part, timeout=40)
            except Exception as exc:
                print(f"  [{self.name}] sitemap 分片失败 {part}: {exc}")
                continue
            root = etree.fromstring(pr.content)
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for el in root.xpath("//sm:url", namespaces=ns) or root.xpath("//url"):
                loc = (el.xpath("string(sm:loc)", namespaces=ns)
                       or el.xpath("string(loc)")).strip()
                if "/yanxuan/" not in loc:
                    continue
                lastmod = (el.xpath("string(sm:lastmod)", namespaces=ns)
                           or el.xpath("string(lastmod)")).strip()[:10]
                seg = [urllib.parse.unquote(s) for s in
                       urllib.parse.urlparse(loc).path.strip("/").split("/")]
                title = clean_title(seg[-1], self.name, loc) if seg else ""
                column = seg[-2] if len(seg) >= 4 else ""
                if loc and title:
                    entries.append((title, loc, lastmod, column))
            self.tick(f"已解析 sitemap 分片 {urllib.parse.urlparse(part).path}"
                      f" · 累计 {len(entries)} 篇")
        entries.sort(key=lambda x: x[2], reverse=True)
        return entries

    @staticmethod
    def decode_content(raw: str) -> str:
        """解压 content_raw 的 base64+zlib 正文；若站点改版为明文则原样返回。"""
        compact = _WS_RE.sub("", raw.strip())
        if not compact:
            return ""
        try:
            return zlib.decompress(base64.b64decode(compact)).decode("utf-8")
        except Exception:
            return raw

    @staticmethod
    def html_to_lines(fragment: str) -> list:
        """把含 <p> 与 <br> 的 HTML 片段按行拆开。"""
        tree = etree.HTML(fragment)
        if tree is None:
            return []
        lines = []
        for p in tree.xpath("//p"):
            buf = [p.text or ""]
            for child in p:
                if child.tag == "br":
                    buf.append("\n")
                else:
                    buf.append("".join(child.itertext()))
                buf.append(child.tail or "")
            lines.extend("".join(buf).split("\n"))
        if not lines:
            lines = ["".join(tree.itertext()).splitlines()]
            lines = [x for group in lines for x in group]
        return lines

    def _thread_sess(self):
        """并发模式下每个线程使用独立 requests.Session（Session 非线程安全）。"""
        if WORKERS <= 1:
            return self.sess
        s = getattr(_TLS, "sess", None)
        if s is None:
            s = session()
            _TLS.sess = s
        return s

    def _drain_one(self, pending):
        fut, url = pending.pop(0)
        try:
            art = fut.result()
        except Exception as exc:
            self.failed += 1
            print(f"  [{self.name}] 解析失败 {url}: {exc}")
            return
        if art is not None and not self.already_known(art.title, url):
            yield art

    def fetch_new(self):
        entries = self.sitemap_entries()
        self.tick(f"开始逐篇去重扫描（共 {len(entries)} 条，并发 {WORKERS}）")
        known_run = 0
        if WORKERS <= 1:
            for title, url, sitemap_date, column in entries:
                if self.already_known(title, url):
                    known_run += 1
                    # 仅在本轮已有新增时才允许提前退出，避免分批/续传时
                    # 开头一大段已收录条目误触发退出而漏掉后续未抓文章
                    if known_run >= EARLY_EXIT_ITEMS and self.written > 0:
                        print(f"  [{self.name}] 连续 {EARLY_EXIT_ITEMS} 条已收录，提前结束")
                        return
                    continue
                known_run = 0
                art = self.fetch_article(title, url, sitemap_date, column)
                if art is not None and not self.already_known(art.title, url):
                    yield art
            return

        window = WORKERS * 3
        pending = []
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for i, (title, url, sitemap_date, column) in enumerate(entries, 1):
                if self.already_known(title, url):
                    known_run += 1
                    if known_run >= EARLY_EXIT_ITEMS and self.written > 0:
                        print(f"  [{self.name}] 连续 {EARLY_EXIT_ITEMS} 条已收录，提前结束")
                        break
                    continue
                known_run = 0
                pending.append((pool.submit(self.fetch_article,
                                            title, url, sitemap_date, column), url))
                if len(pending) >= window:
                    yield from self._drain_one(pending)
                if i % 1000 == 0:
                    self.tick(f"扫描 {i}/{len(entries)} · 新增 {self.written}"
                              f" · 失败 {self.failed}")
            while pending:
                yield from self._drain_one(pending)

    def fetch_article(self, listing_title: str, url: str,
                      sitemap_date: str = "", column: str = ""):
        try:
            r = polite_get(self._thread_sess(), url, timeout=30)
        except Exception as exc:
            print(f"  [{self.name}] 请求失败 {url}: {exc}")
            return None
        if r.status_code != 200:
            return None
        tree = etree.HTML(r.content)
        h1 = tree.xpath("string(//article//h1)").strip()
        title = h1 or listing_title
        times = tree.xpath("//article//time/@datetime")
        date = times[0].strip()[:10] if times else sitemap_date
        raw_els = tree.xpath("//div[contains(@class, 'content_raw')]")
        if not raw_els:
            return None
        raw = "".join(raw_els[0].itertext())
        lines = [ln for ln in self.html_to_lines(self.decode_content(raw))
                 if not _REDUNDANT_RE.search(ln)]
        paragraphs = clean_paragraphs(lines, self.name)
        if not paragraphs:
            return None
        return Article(title=title, source=self.name, source_url=url,
                       paragraphs=paragraphs, column=column, date=date)
