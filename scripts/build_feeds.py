#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成静态订阅源，供 RSS 阅读器 / 自定义「壳子」直接订阅。

全部订阅文件输出到仓库根目录 feeds/（纳入 Git，通过 GitHub raw 直链订阅，
不发布到 GitHub Pages，避免占用 Pages 1GB 配额）：
- rss.xml             全库统一订阅（RSS 2.0，一个地址含全部 6 个来源 4.8 万+ 篇）
- rss-lite.xml        轻量 RSS（每源前 100 篇，仅作备选）
- atom.xml            全库 Atom 1.0
- feed.json           全库 JSON Feed 1.1
- catalog.json        全库精简书单 JSON（含在线阅读 URL + GitHub raw 全文 URL）
- subscriptions.opml  OPML 2.0 订阅清单（一键导入全部订阅地址）
- <source>.xml        按源 RSS 2.0（六源全支持）

条目中的「在线阅读」链接指向极简站壳的单页阅读器：BASE#/read/<仓库路径>，
正文由浏览器从 GitHub raw 按需拉取。

可独立运行（python scripts/build_feeds.py），也由 catalog.finalize()
在增量同步后自动重建；标题清洗脚本执行后同样会调用。
"""
import json
import re
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import REPO, safe_dir

SOURCE_SLUG = {
    "我不是盐神": "yanshen",
    "知乎搬运工": "zhbyg",
    "盐选文库": "yanxuanwk",
    "语雀盐选库": "yuque",
    "盐神居": "saltsgod",
    "盐选站": "yanxuanorg",
}


def _hugo_param(key: str, default: str = "") -> str:
    m = re.search(rf"^\s*{re.escape(key)}\s*=\s*['\"]([^'\"]+)['\"]",
                  (REPO / "hugo.toml").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else default


BASE = _hugo_param("baseURL").rstrip("/") + "/"
OWNER = _hugo_param("repoOwner", "ygxiuming")
REPO_NAME = _hugo_param("repoName", "Zhihu-Salt-Selected-Articles-Collection")
BRANCH = _hugo_param("repoBranch", "main")
RAW_BASE = f"https://raw.githubusercontent.com/{OWNER}/{REPO_NAME}/{BRANCH}/"
SITE_TITLE = "知乎盐选文章收藏"
SITE_DESC = "收集 · 清洗 · 在线阅读 · 自动同步 —— 知乎盐选文章收藏库"


def site_url(link: str) -> str:
    """文章在线阅读链接：极简站壳的单页阅读器 hash 路由。"""
    return BASE + "#/read/" + quote(link.lstrip("/"), safe="/")


def raw_url(path: str) -> str:
    return RAW_BASE + quote(path.lstrip("/"), safe="/")


def feed_url(name: str) -> str:
    """订阅文件自身的 GitHub raw 直链。"""
    return raw_url("feeds/" + name)


def xml_text(s: str) -> str:
    return escape(str(s or ""), {'"': "&quot;", "'": "&apos;"})


def rss_xml(articles: list, title: str, self_name: str, when: datetime) -> str:
    last_build = format_datetime(when)
    items = []
    for a in articles:
        url = site_url(a["p"])
        items.append(
            "    <item>\n"
            f"      <title>{xml_text(a['t'])}</title>\n"
            f"      <link>{xml_text(url)}</link>\n"
            f"      <guid isPermaLink=\"true\">{xml_text(url)}</guid>\n"
            f"      <category>{xml_text(a['s'])}</category>\n"
            f"      <description>{xml_text(a.get('v') or a['t'])}</description>\n"
            "    </item>"
        )
    return (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<rss version=\"2.0\" xmlns:atom=\"http://www.w3.org/2005/Atom\">\n"
        "  <channel>\n"
        f"    <title>{xml_text(title)}</title>\n"
        f"    <link>{xml_text(BASE)}</link>\n"
        f"    <description>{xml_text(SITE_DESC)}</description>\n"
        "    <language>zh-CN</language>\n"
        f"    <lastBuildDate>{last_build}</lastBuildDate>\n"
        f"    <atom:link href=\"{xml_text(feed_url(self_name))}\" "
        "rel=\"self\" type=\"application/rss+xml\"/>\n"
        + "\n".join(items) + "\n"
        "  </channel>\n</rss>\n"
    )


def atom_xml(articles: list, when: datetime, self_name: str) -> str:
    updated = when.strftime("%Y-%m-%dT%H:%M:%SZ")
    entries = []
    for a in articles:
        url = site_url(a["p"])
        entries.append(
            "  <entry>\n"
            f"    <title>{xml_text(a['t'])}</title>\n"
            f"    <id>{xml_text(url)}</id>\n"
            f"    <link href=\"{xml_text(url)}\"/>\n"
            f"    <updated>{updated}</updated>\n"
            f"    <category term=\"{xml_text(a['s'])}\"/>\n"
            f"    <summary>{xml_text(a.get('v') or a['t'])}</summary>\n"
            "  </entry>"
        )
    return (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<feed xmlns=\"http://www.w3.org/2005/Atom\">\n"
        f"  <title>{xml_text(SITE_TITLE)}</title>\n"
        f"  <id>{xml_text(BASE)}</id>\n"
        f"  <updated>{updated}</updated>\n"
        f"  <link href=\"{xml_text(feed_url(self_name))}\" rel=\"self\"/>\n"
        f"  <link href=\"{xml_text(BASE)}\"/>\n"
        f"  <subtitle>{xml_text(SITE_DESC)}</subtitle>\n"
        + "\n".join(entries) + "\n</feed>\n"
    )


def json_feed(articles: list, when: datetime, self_name: str) -> str:
    return json.dumps({
        "version": "https://jsonfeed.org/version/1.1",
        "title": SITE_TITLE,
        "description": SITE_DESC,
        "home_page_url": BASE,
        "feed_url": feed_url(self_name),
        "date_modified": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "language": "zh-CN",
        "items": [
            {
                "id": site_url(a["p"]),
                "url": site_url(a["p"]),
                "title": a["t"],
                "content_text": a.get("v") or a["t"],
                "tags": [a["s"]],
            }
            for a in articles
        ],
    }, ensure_ascii=False, indent=1) + "\n"


def opml_xml(when: datetime) -> str:
    u = lambda name: xml_text(feed_url(name))
    outlines = [
        f'    <outline text="{SITE_TITLE} · 全库统一订阅（全部来源）" '
        f'title="{SITE_TITLE} · 全库统一订阅（全部来源）" '
        f'type="rss" xmlUrl="{u("rss.xml")}"/>',
        '    <outline text="其他格式（可选）" title="其他格式（可选）">',
        f'      <outline text="{SITE_TITLE} · Atom 1.0" title="Atom 1.0" '
        f'type="rss" xmlUrl="{u("atom.xml")}"/>',
        f'      <outline text="{SITE_TITLE} · JSON Feed" title="JSON Feed" '
        f'type="json" xmlUrl="{u("feed.json")}"/>',
        f'      <outline text="{SITE_TITLE} · 书单 JSON" title="书单 JSON" '
        f'type="json" xmlUrl="{u("catalog.json")}"/>',
        f'      <outline text="{SITE_TITLE} · 轻量订阅" title="轻量订阅" '
        f'type="rss" xmlUrl="{u("rss-lite.xml")}"/>',
        '      <outline text="按来源订阅" title="按来源订阅">',
    ]
    for source, slug in SOURCE_SLUG.items():
        outlines.append(
            f'        <outline text="{xml_text(source)}" title="{xml_text(source)}" '
            f'type="rss" xmlUrl="{u(slug + ".xml")}"/>'
        )
    outlines += [
        "      </outline>",
        "    </outline>",
    ]
    return (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<opml version=\"2.0\">\n"
        "  <head>\n"
        f"    <title>{xml_text(SITE_TITLE)} · 订阅清单</title>\n"
        f"    <dateCreated>{when.strftime('%a, %d %b %Y %H:%M:%S GMT')}</dateCreated>\n"
        "  </head>\n  <body>\n"
        + "\n".join(outlines) + "\n  </body>\n</opml>\n"
    )


def build_all() -> dict:
    idx = REPO / "data" / "articles_index.json"
    if not idx.is_file():
        return {"status": "skip", "reason": "articles_index.json 不存在"}
    data = json.loads(idx.read_text(encoding="utf-8"))
    articles = data.get("articles", [])
    stats_path = REPO / "data" / "stats.json"
    updated = "2026-01-01"
    if stats_path.is_file():
        updated = json.loads(stats_path.read_text(encoding="utf-8")).get("updated", updated)
    try:
        when = datetime.strptime(updated, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        when = datetime.now(timezone.utc)

    out = safe_dir("feeds")
    out.mkdir(parents=True, exist_ok=True)
    # 清理旧版放在 static/feeds/ 的产物，避免被发布到 Pages
    legacy = safe_dir("static") / "feeds"
    if legacy.is_dir():
        for f in legacy.glob("*"):
            if f.is_file():
                f.unlink()
        legacy.rmdir()

    (out / "rss.xml").write_text(
        rss_xml(articles, SITE_TITLE + " · 全库统一订阅（全部来源）",
                "rss.xml", when), encoding="utf-8")
    lite = []
    for source in SOURCE_SLUG:
        lite += [a for a in articles if a["s"] == source][:100]
    (out / "rss-lite.xml").write_text(
        rss_xml(lite, SITE_TITLE + " · 轻量订阅（每源前 100 篇）",
                "rss-lite.xml", when), encoding="utf-8")
    (out / "atom.xml").write_text(
        atom_xml(articles, when, "atom.xml"), encoding="utf-8")
    (out / "feed.json").write_text(
        json_feed(articles, when, "feed.json"), encoding="utf-8")
    (out / "subscriptions.opml").write_text(opml_xml(when), encoding="utf-8")
    (out / "catalog.json").write_text(json.dumps([
        {"title": a["t"], "source": a["s"], "url": site_url(a["p"]),
         "raw": raw_url(a["p"])}
        for a in articles
    ], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    by_source = {}
    for a in articles:
        by_source.setdefault(a["s"], []).append(a)
    for source, slug in SOURCE_SLUG.items():
        (out / f"{slug}.xml").write_text(
            rss_xml(by_source.get(source, []), SITE_TITLE + " · " + source,
                    f"{slug}.xml", when), encoding="utf-8")

    return {"status": "ok", "count": len(articles), "dir": str(out.relative_to(REPO)),
            "by_source": {s: len(by_source.get(s, [])) for s in SOURCE_SLUG}}


if __name__ == "__main__":
    print(json.dumps(build_all(), ensure_ascii=False, indent=2))
