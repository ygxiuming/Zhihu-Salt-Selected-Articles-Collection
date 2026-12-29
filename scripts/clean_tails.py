#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清洗文章正文末尾的源站页面 UI 残留。

典型残留（主要来自盐选站，其余来源少量）：
    编辑于 2022-04-01 18:52 · 禁止转载
    为你推荐热门书单 / 换一换 / 「xxx」高分代表作 / 包含…题材作品 / 82.8 万热度
    点击查看下一节 / 赞同 157 / 目录 / 15 评论 / 分享 / 页面异常
    拖拽到此处 / 图片将完成下载 / 由AIX智能下载器…Pro提供 / 沐雨阅文广告
规则见 cleanlib.find_tail_cut，幂等可重跑；同步落盘时 clean_paragraphs
也会调用同一规则，避免增量文章再次带入。

用法：
    python scripts/clean_tails.py --dry-run   # 只统计与抽样
    python scripts/clean_tails.py             # 执行清洗并重建索引/目录/订阅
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
from cleanlib import (SOURCES, _tail_marker_kind, find_tail_cut,
                      strip_inline_tail, yuque_block_span)

REPORT_PATH = "data/tail_clean_report.json"

# 清洗后仍值得人工留意的尾部（仅匹配明确的 UI 文案，避免误报正文）
_SUSPICIOUS_RE = re.compile(
    r"禁止转载|^(?:编辑于|编辑到|编辑人于|发布于|发表于)\s*\d|点击查看下[一⼀]节|"
    r"为你推荐热门书单|^换一换$|图片将完.{0,3}下载|^由AIX|沐雨阅文|拖拽到此处|"
    r"页面异常|会员即将到期|^赞同(?:\s*\d|$)|^目录$|^(?:\d+\s*)?评论$|^分享$|"
    r"未读继续阅读|会员专享¥|查看全部评论"
)


def split_front_matter(raw: str):
    """拆出 front matter 原文与正文，保留原始换行。"""
    lines = raw.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "".join(lines[:i + 1]), "".join(lines[i + 1:])
    return "", raw


def clean_body(body: str):
    """剥离正文末尾垃圾块与行内粘连残留，返回 (新正文, 被移除的行列表)。

    只做一次整块截断（避免多章节合并文章被逐段误切），
    行内粘连则允许连续处理被删行后新暴露的末尾行。
    """
    raw_lines = body.splitlines()
    removed = []

    def drop_blank_tail():
        while raw_lines and not raw_lines[-1].strip():
            raw_lines.pop()

    def inline_pass():
        for _ in range(6):
            nonempty = [(idx, ln.strip()) for idx, ln in enumerate(raw_lines) if ln.strip()]
            if not nonempty:
                break
            idx, s = nonempty[-1]
            if _tail_marker_kind(s) is not None:
                break
            fixed = strip_inline_tail(s)
            if fixed == s:
                break
            removed.append("（行内残留）" + (s[len(fixed):].strip()[:80] or s[:80]))
            if fixed:
                raw_lines[idx] = fixed
            else:
                raw_lines.pop(idx)
            drop_blank_tail()

    def scrub_mid_blocks():
        """原地清除正文中段的语雀导流块（多回答页面中段也有），不删后续回答。"""
        idxs = [idx for idx, ln in enumerate(raw_lines) if ln.strip()]
        texts = [raw_lines[i].strip() for i in idxs]
        drop = set()
        k = 0
        while k < len(texts):
            j = yuque_block_span(texts, k)
            if j > k:
                drop.update(idxs[k:j])
                k = j
            else:
                k += 1
        if drop:
            for idx in sorted(drop):
                removed.append(raw_lines[idx].strip())
            raw_lines[:] = [ln for idx, ln in enumerate(raw_lines) if idx not in drop]
            drop_blank_tail()

    inline_pass()
    scrub_mid_blocks()
    # 整块截断后可能露出更靠上的 UI 行（如书单卡片 → 日期 → 赞同/评论），
    # 迭代直到稳定；_tail_junkish 已排除正文句，不会吞掉后续章节正文。
    for _ in range(6):
        nonempty = [(idx, ln.strip()) for idx, ln in enumerate(raw_lines) if ln.strip()]
        if not nonempty:
            break
        cut = find_tail_cut([s for _, s in nonempty])
        if cut >= len(nonempty):
            break
        cut_raw = nonempty[cut][0]
        removed.extend(s for _, s in nonempty[cut:])
        raw_lines = raw_lines[:cut_raw]
        drop_blank_tail()
        inline_pass()

    if not removed:
        return body, []
    return "\n".join(raw_lines) + "\n", removed


def scan(dry_run: bool = False) -> dict:
    stats = Counter()
    by_source = Counter()
    samples = defaultdict(list)
    leftovers = defaultdict(list)
    changes = []

    for source in SOURCES:
        d = safe_dir(source)
        if not d.is_dir():
            continue
        files = [p for p in sorted(d.iterdir())
                 if p.is_file() and p.name.endswith(".md")
                 and not p.name.startswith(CATALOG_PREFIX)]
        for p in files:
            stats["scanned"] += 1
            try:
                raw = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                raw = p.read_text(encoding="utf-8", errors="replace")
            fm, body = split_front_matter(raw)
            new_body, removed = clean_body(body)
            check_body = new_body if removed else body
            if removed:
                stats["cleaned"] += 1
                stats["removed_lines"] += len(removed)
                by_source[source] += 1
                changes.append({"p": f"{source}/{p.name}",
                                "removed": len(removed),
                                "first": removed[0][:120]})
                if len(samples[source]) < 8:
                    samples[source].append(
                        f"{p.name}：移除 {len(removed)} 行，起始 {removed[0][:60]!r}，"
                        f"保留末尾 {(new_body.strip().splitlines() or [''])[-1][:40]!r}")
                if not dry_run:
                    p.write_text(fm + new_body, encoding="utf-8")
            if check_body.strip():
                last = [ln.strip() for ln in check_body.splitlines() if ln.strip()][-1]
                if _SUSPICIOUS_RE.search(last) or _tail_marker_kind(last):
                    stats["suspicious_left"] += 1
                    if len(leftovers[source]) < 8:
                        leftovers[source].append(f"{p.name}：{last[:80]!r}")
            else:
                stats["empty_body"] += 1

    if not dry_run:
        articles = rebuild_index()
        write_index(articles)
        write_catalog(articles)
        from build_feeds import build_all
        feeds = build_all()
        stats["feeds"] = feeds["status"]
        stats["total_articles"] = len(articles)
        (REPO / REPORT_PATH).write_text(
            json.dumps({
                "count": len(changes),
                "by_source": dict(by_source),
                "changes": changes,
            }, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        stats["total_articles"] = sum(1 for _ in article_files())

    return {"stats": dict(stats), "by_source": dict(by_source),
            "samples": dict(samples), "leftovers": dict(leftovers)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="只统计与抽样，不改动文件")
    args = ap.parse_args()
    result = scan(args.dry_run)
    print("【统计】" + ("(dry-run) " if args.dry_run else ""))
    for k, v in result["stats"].items():
        print(f"  {k}: {v}")
    if result["by_source"]:
        print("\n【按来源清洗】")
        for k, v in sorted(result["by_source"].items(), key=lambda kv: -kv[1]):
            print(f"  {k}: {v}")
    for source, lines in result["samples"].items():
        print(f"\n【{source} 清洗样例】")
        for line in lines:
            print(f"  {line}")
    for source, lines in result["leftovers"].items():
        print(f"\n【{source} 尾部仍可疑】")
        for line in lines:
            print(f"  {line}")


if __name__ == "__main__":
    main()
