#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""存量文章标题清洗：剥离源站序号与排版残留，同步更新文件名。

清洗规则见 cleanlib.clean_title；增量同步通过 Article.__post_init__ 自动
应用同一规则。本脚本用于一次性修复历史文章，幂等可重跑：

1. 扫描四源全部文章，用 parse_article 取清洗后的 title；
2. 仅替换 front matter 中的 title 行，正文与其他元数据保持原样；
3. 按清洗后的标题规范化文件名，冲突时用源文章 ID / 序号后缀区分，
   保证同目录内 Hugo slug 唯一；
4. 重建 data/articles_index.json、data/stats.json 与各目录页。

用法：
    python scripts/clean_titles.py --dry-run   # 只统计与抽样，不改动文件
    python scripts/clean_titles.py             # 执行修复
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import (CATALOG_PREFIX, REPO, article_files, rebuild_index,
                     safe_dir, write_catalog, write_index)
from cleanlib import (SOURCES, hugo_slug, normalize_filename, parse_article)

_TITLE_LINE_RE = re.compile(r'^(title:\s*)"(.*)"\s*$')
_DISAMBIG_SUFFIX_RE = re.compile(r"（(?:a\d+|\d+)）$")
REPORT_PATH = "data/title_clean_report.json"


def source_article_id(url: str) -> str:
    """从 source_url 提取源站文章 ID，用作同名文章的后缀。"""
    m = re.search(r"/[aAuU]?/(\d+)", url or "")
    return m.group(1) if m else ""


def replace_title_line(raw: str, new_title: str) -> str:
    """只改 front matter 的 title 行，保留原 CRLF/LF 换行风格。"""
    lines = raw.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return raw
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            break
        eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
        m = _TITLE_LINE_RE.match(line.rstrip("\r\n"))
        if m:
            lines[i] = m.group(1) + json.dumps(new_title, ensure_ascii=False) + eol
            return "".join(lines)
    return raw


def plan_and_apply(dry_run: bool = False) -> dict:
    stats = Counter()
    samples = defaultdict(list)
    changes = []
    # 上次清洗的产物映射：避免对「序号 + 真实标题内含数字.」的极少数
    # 标题（如「37. 度的夏天」）在重跑时二次剥离
    cleaned = set()
    report = REPO / REPORT_PATH
    if report.is_file():
        try:
            for row in json.loads(report.read_text(encoding="utf-8")).get("changes", []):
                cleaned.add((row["n"], row["nt"]))
        except (ValueError, KeyError):
            pass

    for source in SOURCES:
        d = safe_dir(source)
        if not d.is_dir():
            continue
        files = [p for p in sorted(d.iterdir())
                 if p.is_file() and p.name.endswith(".md")
                 and not p.name.startswith(CATALOG_PREFIX)]
        slug_count = Counter(hugo_slug(p.stem) for p in files)
        used_names = {p.name for p in files}

        for p in files:
            try:
                raw = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                raw = p.read_text(encoding="utf-8", errors="replace")
            parsed = parse_article(raw, source, p.stem)
            old_title = parsed["title"]
            new_title = parsed["title"]  # parse_article 已应用 clean_title
            # 从原始 front matter 取未清洗标题，用于判断是否有改动
            fm_lines = raw.splitlines()
            m = _TITLE_LINE_RE.match(fm_lines[1]) if len(fm_lines) > 1 else None
            orig_title = old_title
            if m:
                try:
                    orig_title = str(json.loads(m.group(2)))
                except ValueError:
                    orig_title = m.group(2)

            if ((f"{source}/{p.name}", orig_title) in cleaned
                    and normalize_filename(new_title) == p.stem):
                continue  # 已是上次清洗结果，跳过以免二次剥离

            title_changed = new_title != orig_title
            want_stem = normalize_filename(new_title)
            want_name = f"{want_stem}.md"
            # 已带消歧后缀的文件名视为已规范化，重跑不重复加后缀
            already_disambiguated = (
                _DISAMBIG_SUFFIX_RE.sub("", p.stem) == want_stem
                and not title_changed
            )
            need_rename = p.name != want_name and not already_disambiguated
            if not title_changed and not need_rename:
                continue

            stats["affected"] += 1
            if title_changed:
                stats["title_changed"] += 1
                if len(samples["title"]) < 15:
                    samples["title"].append(f"[{source}] {orig_title!r} → {new_title!r}")
            if need_rename:
                stats["would_rename"] += 1

            # 分配唯一文件名 / slug
            new_name = want_name
            if need_rename:
                old_slug = hugo_slug(p.stem)
                slug_count[old_slug] -= 1
                if slug_count[old_slug] <= 0:
                    del slug_count[old_slug]
                used_names.discard(p.name)

                cand = want_name
                cand_slug = hugo_slug(cand[:-3])
                n = 1
                while cand in used_names or slug_count.get(cand_slug, 0) > 0:
                    aid = source_article_id(parsed["source_url"])
                    suffix = f"（a{aid}）" if aid else f"（{n}）"
                    cand = f"{want_stem}{suffix}.md"
                    cand_slug = hugo_slug(cand[:-3])
                    n += 1
                    if n > 20:
                        suffix = f"（{int(p.stat().st_mtime)}）"
                        cand = f"{want_stem}{suffix}.md"
                        cand_slug = hugo_slug(cand[:-3])
                        break
                if cand != want_name:
                    stats["conflict_suffix"] += 1
                    if len(samples["conflict"]) < 10:
                        samples["conflict"].append(f"[{source}] {p.name} → {cand}")
                new_name = cand
                used_names.add(cand)
                slug_count[cand_slug] += 1
                stats["renamed"] += 1
                if len(samples["rename"]) < 15:
                    samples["rename"].append(f"[{source}] {p.name} → {new_name}")

            changes.append({"p": f"{source}/{p.name}", "n": f"{source}/{new_name}",
                            "t": orig_title, "nt": new_title})
            if dry_run:
                continue

            new_raw = replace_title_line(raw, new_title) if title_changed else raw
            target = d / new_name
            if new_raw != raw:
                p.write_text(new_raw, encoding="utf-8")
            if new_name != p.name:
                p.rename(target)

    if not dry_run:
        if changes:
            old_changes = []
            if (REPO / REPORT_PATH).is_file():
                try:
                    old_changes = json.loads(
                        (REPO / REPORT_PATH).read_text(encoding="utf-8")
                    ).get("changes", [])
                except ValueError:
                    pass
            merged = {row["n"]: row for row in old_changes}
            for row in changes:
                merged[row["n"]] = row
            all_changes = list(merged.values())
            (REPO / REPORT_PATH).write_text(
                json.dumps({"count": len(all_changes), "changes": all_changes},
                           ensure_ascii=False, indent=1), encoding="utf-8")
        articles = rebuild_index()
        write_index(articles)
        write_catalog(articles)
        from build_feeds import build_all
        feeds = build_all()
        stats["feeds"] = feeds["status"]
        stats["total_articles"] = len(articles)
    else:
        stats["total_articles"] = len(list(article_files()))
    return {"stats": dict(stats), "samples": dict(samples)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="只统计与抽样，不改动文件")
    args = ap.parse_args()
    result = plan_and_apply(args.dry_run)
    print("【统计】" + ("(dry-run) " if args.dry_run else ""))
    for k, v in result["stats"].items():
        print(f"  {k}: {v}")
    for key, title in (("title", "标题变更样例"),
                       ("rename", "文件重命名样例"),
                       ("conflict", "冲突加后缀样例")):
        if result["samples"].get(key):
            print(f"\n【{title}】")
            for line in result["samples"][key]:
                print(f"  {line}")


if __name__ == "__main__":
    main()
