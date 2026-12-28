#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「盐神居」适配器（saltsgod.com，Docusaurus 静态站，833 篇完整篇目，2024-05 后停更）。

站点结构（2026-12 实测）：
- 目录：/sitemap.xml 列出全部 URL 与 <lastmod>，文章路径为 /blog/<标题>
- 文章：//article//div[@class='markdown']//p 为正文；h1 为标题；
  meta[property='article:published_time'] 为发布日期
- 正文末尾固定带「该盐选专栏共 N 章 / 盐选专栏…会员专享 / 编辑于 /
  赞同…条评论 / 分享」等站务 UI 段落，需截断
- 源站将部分长篇专栏拆成「第 N 节/章 …」单节页面；这类分节碎片不收录，
  在 sitemap 阶段直接过滤，避免割裂阅读与整篇重复

策略：解析 sitemap（约 1 次请求）→ 过滤分节碎片 → 按 lastmod 倒序 →
URL/标题指纹双重去重 → 只有新文章才抓正文页，每轮同步开销极低。
"""
import os
import re
import urllib.parse

from lxml import etree

from base import Article, SourceAdapter, polite_get
from cleanlib import clean_paragraphs, clean_title

SITEMAP_URL = "https://saltsgod.com/sitemap.xml"
EARLY_EXIT_ITEMS = 200  # 已按时间倒序，连续这么多条已收录即视为追平
# 正文尾部的站务 UI 段落前缀（命中即截断后续内容）
_TAIL_NOISE_RE = re.compile(
    r"^(该盐选专栏共|盐选专栏|继续阅读|编辑于|赞同\s*\d+|分享$|加入书架)")
_PAGENUM_RE = re.compile(r"^\d{1,3}$")
# 源站专栏分节页面（第 3 节 / 第十节 / 第1章 …），不作为独立文章收录
_SECTION_TITLE_RE = re.compile(
    r"^第\s*[0-9０-９一二三四五六七八九十百千两]+\s*[章节回集话](?:\s|[:：]|$)")


def _is_duplicate_lead(ps) -> bool:
    """判断首个 <p> 是否为与后续逐段正文重复的站点导语/摘要。"""
    if len(ps) < 3:
        return False
    first = re.sub(r"\s+", "", "".join(ps[0].itertext()))
    first = re.sub(r"^简介[:：]", "", first).strip()
    if len(first) < 30:
        return False
    rest = re.sub(r"\s+", "", "".join(
        "".join(p.itertext()) for p in ps[1:min(16, len(ps))]))
    return first[:30] in rest


class SaltsgodAdapter(SourceAdapter):
    name = "盐神居"
    BASE = "https://saltsgod.com"

    def health(self) -> bool:
        try:
            r = polite_get(self.sess, SITEMAP_URL, timeout=25)
            if r.status_code == 200 and "<loc>" in r.text:
                return True
            print(f"  [{self.name}] 健康检查失败: HTTP {r.status_code}")
        except Exception as exc:
            print(f"  [{self.name}] 健康检查失败（站点不可达，已跳过）: {exc}")
        return False

    def sitemap_entries(self):
        """返回 [(标题, URL, 日期)]，按发布日期倒序。"""
        r = polite_get(self.sess, SITEMAP_URL, timeout=30)
        tree = etree.fromstring(r.content)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        out = []
        for url_el in tree.xpath("//sm:url", namespaces=ns) or tree.xpath("//url"):
            loc = url_el.xpath("string(sm:loc)", namespaces=ns) \
                or url_el.xpath("string(loc)")
            loc = loc.strip()
            parts = [s for s in urllib.parse.urlparse(loc).path.split("/") if s]
            # 仅保留 /blog/<文章>，排除 /blog、/blog/page/N、/blog/tags/... 与站务页
            if len(parts) != 2 or parts[0] != "blog":
                continue
            title = clean_title(
                urllib.parse.unquote(parts[1]).replace("_", " "), self.name)
            lastmod = (url_el.xpath("string(sm:lastmod)", namespaces=ns)
                       or url_el.xpath("string(lastmod)")).strip()[:10]
            if not loc or not title or _SECTION_TITLE_RE.match(title):
                continue
            out.append((title, loc, lastmod))
        out.sort(key=lambda x: x[2], reverse=True)
        self.tick(f"sitemap 共 {len(out)} 篇文章")
        return out

    def fetch_new(self):
        entries = self.sitemap_entries()
        known_run = 0
        for i, (title, url, sitemap_date) in enumerate(entries, 1):
            if self.already_known(title, url):
                known_run += 1
                if known_run >= EARLY_EXIT_ITEMS and self.written > 0:
                    print(f"  [{self.name}] 连续 {EARLY_EXIT_ITEMS} 条已收录，提前结束")
                    return
                continue
            known_run = 0
            art = self.fetch_article(title, url, sitemap_date)
            if art is not None:
                # 正文页 h1 可能与 URL 末段不同，再按真实标题去重一次
                if not self.already_known(art.title, url):
                    yield art
            if i % 200 == 0:
                self.tick(f"扫描 {i}/{len(entries)} · 新增 {self.written}")

    def fetch_article(self, listing_title: str, url: str, sitemap_date: str = ""):
        try:
            r = polite_get(self.sess, url, timeout=30)
        except Exception as exc:
            print(f"  [{self.name}] 请求失败 {url}: {exc}")
            return None
        if r.status_code != 200:
            return None
        tree = etree.HTML(r.content)
        h1 = tree.xpath("string(//article//h1)").strip()
        title = h1 or listing_title
        dates = tree.xpath("//meta[@property='article:published_time']/@content") \
            or tree.xpath("//article//time/@datetime")
        date = (dates[0].strip()[:10] if dates else sitemap_date)
        md = tree.xpath("//article//div[contains(@class, 'markdown')]")
        ps = md[0].xpath(".//p") if md else tree.xpath("//article//p")
        if _is_duplicate_lead(ps):
            ps = ps[1:]
        lines = []
        for p in ps:
            s = "".join(p.itertext()).strip()
            if not s or _PAGENUM_RE.match(s):
                continue
            if _TAIL_NOISE_RE.match(s):
                break
            lines.append(s)
        paragraphs = clean_paragraphs(lines, self.name)
        if not paragraphs:
            return None
        return Article(title=title, source=self.name, source_url=url,
                       paragraphs=paragraphs, date=date)
