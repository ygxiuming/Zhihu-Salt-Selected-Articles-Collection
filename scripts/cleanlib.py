#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""文章清洗共享库：解析旧模板、清洗正文、文件名规范化、拼音首字母、front matter 生成。

被 scripts/migrate.py（一次性迁移）与 scripts/sync/（增量同步）共同复用，
保证新旧文章最终落盘格式完全一致。
"""
import json
import re
import unicodedata
from urllib.parse import unquote, urlparse

# ---------------------------------------------------------------- 常量与正则

# 源站反爬水印，直接粘连在正文后：备案号:YX11ArJYRwx
WATERMARK_RE = re.compile(r"备案号[:：]\s*YX[0-9A-Za-z]+")
# HTML 缩进/空白实体
ENTITY_RE = re.compile(r"&emsp;|&ensp;|&nbsp;|&#8194;|&#8195;|&#160;")
# 裸 HTML 标签（仅当行内出现明显标签特征时才做剥离）
HTML_TAG_RE = re.compile(r"</?[A-Za-z][^>]{0,160}>")
# 行内疑似 HTML 结构特征
HTML_HINT_RE = re.compile(r"class=|<div|<span|<p[ >]|<a |<br", re.I)
# 零宽字符（源站排版残留）
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
SOURCES = ("我不是盐神", "知乎搬运工", "盐选文库", "语雀盐选库",
           "盐神居", "盐选站")


def normalize_filename(stem: str) -> str:
    """文件名（不含 .md）规范化：Windows 兼容 + 去尾随空格 + 压缩连续空格。

    半角括号转全角：括号在 markdown 链接目的地里会截断链接，
    中文语境下全角括号也更符合排版习惯。
    换行/制表符折叠为单个空格：NTFS 文件名禁止换行，且会破坏
    shell 工具的逐行输出（语雀文档标题常自带换行）。
    """
    stem = unicodedata.normalize("NFC", stem)
    for ch in '\\/:*?"<>|\n\r\t':
        stem = stem.replace(ch, " ")
    stem = stem.replace("(", "（").replace(")", "）")
    stem = re.sub(r"\s{2,}", " ", stem).strip().rstrip(".").strip()
    return stem


# ---------------------------------------------------------------- 标题清洗

# 源站列表序号残留：01. / 1. / 2.如何… / 01. 闪落女孩 等。
# 只剥一次「数字 + 点」，随后单独剥掉 1. . 之类粘连的孤立点号，
# 以免把真实标题里的「375. 路公交车」「37. 度的夏天」误当序号剥掉。
_LEAD_NUM_DOT_RE = re.compile(r"^\d{1,3}\s*[.．、]\s*")
_LEAD_NOISE_DOTS_RE = re.compile(r"^[.．·・]+\s*")
# 序号与标题直接粘连（10一米爱情线、094以…、517怎么…、633 2022年…）
_LEAD_NUM_GLUED_RE = re.compile(r"^(\d{1,3})([ \t\u3000]+)?(.*)$", re.S)
# 数字后紧跟这些量词/单位时，数字属于标题正文而非源站序号
_NUM_UNIT_CHARS = frozenset("年月日岁个月日次度元角分%％Kk号名位条个")
# 这三个源站存在「序号直接粘连标题」的历史数据
_GLUED_NUM_SOURCES = frozenset(("我不是盐神", "盐选文库", "盐选站"))


_SLUG_SERIAL_RE = re.compile(r"^(\d{1,3})-?")
_SECTION_NUM_RE = re.compile(r"^[\s]*-\s*\d")


def _url_slug_serial(source_url: str):
    """从文章 URL 末段提取源站序号及后续标题片段：('01', '满分男人')。"""
    path = urlparse(str(source_url or "")).path.rstrip("/")
    slug = unquote(path.rsplit("/", 1)[-1]) if path else ""
    m = _SLUG_SERIAL_RE.match(slug)
    return (m.group(1), slug[m.end():]) if m else ("", slug)


def clean_title(title: str, source: str = "", source_url: str = "") -> str:
    """剥离源站列表序号与排版残留，还原真实文章标题。

    处理对象：
    - 前导序号与点号：01. / 1. / 1. . / 2.如何… /
      4.  375.  路公交车…（仅剥外层 4.，保留 375.）
    - 序号直接粘连正文：10一米爱情线、094以…、517怎么…、633 2022年…
      （仅限已知存在该形态的源；数字后接年/岁/个/次/度等
      量词时保留，以免误伤「42度甜心」「100年以来…」）
    - 盐选站：以 source_url 末段序号为准精确剥离，可正确处理
      「01「满分」男人」「01年年不忘」「5分尸的艺术」这类标点/量词粘连，
      同时不会误伤「00后整顿职场实录」「1.1 未来预警」「199 管理类联考」
      「039号人蛇」等本身以数字开头的真实标题
    - 爬虫残留的结尾 .md、开头孤立点号、换行与零宽字符

    保留【天涯神贴】【已完结】等内容标签及问答标题本身的数字。
    """
    t = ZERO_WIDTH_RE.sub("", unicodedata.normalize("NFC", str(title or "")))
    t = re.sub(r"[\r\n\t]+", " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    t = re.sub(r"\.md$", "", t, flags=re.I).strip()

    # 盐选站：URL 末段形如 <序号>[-<标题>]，用序号做精确对齐
    if source == "盐选站" and source_url:
        num, rest_slug = _url_slug_serial(source_url)
        if num and t.startswith(num):
            rest = t[len(num):]
            stripped = rest.lstrip(" \t\u3000-—.、:：·")
            # 章节号（1-1 / 1-2）是标题本身的一部分，不剥
            if (stripped and not _SECTION_NUM_RE.match(rest)
                    and norm_title(rest) == norm_title(rest_slug)):
                t = stripped
        return re.sub(r"\s{2,}", " ", t).strip()

    # 1) 数字 + 点号（含「1. .」这种双重编号；只剥一层数字）
    t = _LEAD_NUM_DOT_RE.sub("", t, count=1)
    # 2) 残留的孤立点号（「.女儿的家庭保卫战」「.有没有…」）
    t = _LEAD_NOISE_DOTS_RE.sub("", t)

    # 3) 序号与标题直接粘连（盐神 / 盐选文库历史数据）
    if source in _GLUED_NUM_SOURCES:
        m = _LEAD_NUM_GLUED_RE.match(t)
        if m:
            rest = m.group(3)
            sep = m.group(2)
            # 有空格：只要不是「18 岁女孩」这类数量表达，即视为序号
            # 无空格：必须紧跟正文字符而非数字/标点/量词
            if sep:
                if rest and rest[0] not in _NUM_UNIT_CHARS:
                    t = rest.lstrip()
            elif rest and not rest[0].isdigit() and not rest[0].isspace() \
                    and not unicodedata.category(rest[0]).startswith(("P", "S")) \
                    and rest[0] not in _NUM_UNIT_CHARS:
                t = rest

    return re.sub(r"\s{2,}", " ", t).strip()


def escape_link_text(title: str) -> str:
    """目录页链接文字转义：方括号会破坏 [text](dest) 结构。"""
    return title.replace("[", "［").replace("]", "］")


def norm_title(title: str) -> str:
    """标题归一化指纹（跨源去重用）：NFKC 折叠全半角后去除所有空白与标点。"""
    t = unicodedata.normalize("NFKC", title)
    return re.sub(r"[\W_]+", "", t, flags=re.UNICODE).lower()


# ---------------------------------------------------------------- 拼音首字母

# GB2312 一级汉字（区 16-55）按拼音排序，用码位边界映射首字母；生僻字回退 '#'
_GB_RANGES = (
    (0xB0A1, "A"), (0xB0C5, "B"), (0xB2C1, "C"), (0xB4EE, "D"), (0xB6EA, "E"),
    (0xB7A2, "F"), (0xB8C1, "G"), (0xB9FE, "H"), (0xBBF7, "J"), (0xBFA6, "K"),
    (0xC0AC, "L"), (0xC2E8, "M"), (0xC4C3, "N"), (0xC5B6, "O"), (0xC5BE, "P"),
    (0xC6DA, "Q"), (0xC8BB, "R"), (0xC8F6, "S"), (0xCBFA, "T"), (0xCDDA, "W"),
    (0xCEF4, "X"), (0xD1B9, "Y"), (0xD4D1, "Z"),
)


_WS_RUN = re.compile(r"[ \t\xa0\u3000]+")


def hugo_slug(stem: str) -> str:
    """复现 Hugo 对文章路径段的 urlize 规则（已在全库 10416 篇上验证一致）：

    连续空白（含 NBSP/全角空格）折叠为单个 "-"；删除 Unicode 标点/符号/
    格式字符（但保留 URL 安全的 . + - _ ~）；ASCII 小写；去掉首尾的 "."。
    浏览组件依赖它把索引里的文件名映射为站点永久链接，改动需与 Hugo 版本联测。
    """
    s = _WS_RUN.sub("-", stem)
    out = []
    for ch in s:
        if ch in ".+-_~":
            out.append(ch)
            continue
        cat = unicodedata.category(ch)
        if cat[0] in ("P", "S") or cat == "Cf":
            continue
        out.append(ch.lower() if ch.isascii() else ch)
    return "".join(out).strip(".")


def pinyin_initial(text: str) -> str:
    """取标题首字符的拼音首字母（优先 pypinyin，缺失时回退 GB2312 码表）。"""
    if not text:
        return "#"
    ch = text[0]
    try:
        from pypinyin import lazy_pinyin  # type: ignore

        py = lazy_pinyin(ch)[0]
        if py and py[0].isascii() and py[0].isalpha():
            return py[0].upper()
    except Exception:
        pass
    if ch.isascii():
        if ch.isalpha():
            return ch.upper()
        if ch.isdigit():
            return "0"
        return "#"
    try:
        b = ch.encode("gb2312")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return "#"
    code = (b[0] << 8) | b[1]
    if not (0xB0A1 <= code <= 0xD7D9):
        return "#"
    letter = "#"
    for start, L in _GB_RANGES:
        if code >= start:
            letter = L
    return letter


# ---------------------------------------------------------------- 句子切分

# 长段落按句号/问号/叹号/省略号切分为短段落（盐选阅读风格：一句一段）
_SENT_RE = re.compile(r"[^。！？]*?[。！？]+[」』”’\"』]*|[^。！？]*?……[」』”’\"」]*|[^。！？……]+$")


def sentence_split(text: str) -> list:
    out = []
    for m in _SENT_RE.finditer(text):
        s = m.group(0).strip()
        if s:
            out.append(s)
    return out or [text]


# ---------------------------------------------------------------- 旧模板解析

_URL_MD_RE = re.compile(r"\[原文地址\]\((https?://[^)\s]+)\)")
_FOOTER_URL_RE = re.compile(r"本文搬运来自[：:]\s*(https?://\S+)")
_COLUMN_RE = re.compile(r"出自专栏[:：]\s*《(.+?)》")
_SUBTITLE_RE = re.compile(r"##\s*(.+?)\s*$")


def parse_article(text: str, source: str, fallback_title: str) -> dict:
    """解析文章，返回 title / source_url / column / 原始行列表。

    支持两种输入：
    - 已清洗格式（YAML front matter 开头）：直接取元数据，正文为其余行；
    - 旧爬虫模板（盐神 / 搬运工两种）：按模板特征解析。
    """
    lines = text.split("\n")
    title, url, column = None, None, None
    if lines and lines[0].strip() == "---":
        for i, raw in enumerate(lines[1:], start=1):
            s = raw.strip()
            if s == "---":
                body_start = i + 1
                break
            m = re.match(r"([A-Za-z_]+):\s*(.+)$", s)
            if m:
                key, val = m.group(1), m.group(2).strip()
                if val.startswith('"') and val.endswith('"'):
                    try:
                        val = json.loads(val)
                    except ValueError:
                        pass
                if key == "title":
                    title = val
                elif key == "source_url":
                    url = val
                elif key == "column":
                    column = val
        else:
            body_start = len(lines)
        return {"title": clean_title(title or fallback_title, source, url),
                "source_url": url, "column": column,
                "body_lines": lines[body_start:]}

    body_start = 1
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip().rstrip()
    else:
        title, body_start = fallback_title, 0
    # 头部 5 行内找 原文链接 与 专栏/副标题 行
    for i, raw in enumerate(lines[:5]):
        s = raw.strip()
        m = _URL_MD_RE.match(s)
        if m:
            url = m.group(1)
            body_start = max(body_start, i + 1)
            continue
        m = _SUBTITLE_RE.match(s)
        if m and i >= 1 and column is None:
            cm = _COLUMN_RE.match(m.group(1))
            if cm:
                column = cm.group(1)
                body_start = max(body_start, i + 1)
            # 不含「出自专栏」的 ## 行是爬虫残留碎片，直接跳过不收录
            else:
                body_start = max(body_start, i + 1)
    if url is None:
        m = _FOOTER_URL_RE.search(text)
        if m:
            url = m.group(1).strip()
    if title is None:
        title = fallback_title
    return {"title": clean_title(title, source, url), "source_url": url,
            "column": column,
            "body_lines": lines[body_start:] if body_start < len(lines) else []}


# ---------------------------------------------------------------- 正文清洗

_DROP_PREFIXES = ("[原文地址]", "本文搬运来自", "收藏于", "备案号")
_JUNK_LINE_RE = re.compile(r"^[\s.。、·,，×✕]*$")


def clean_paragraphs(body_lines, source: str) -> list:
    """逐行清洗并重组为段落列表。"""
    paras = []
    for raw in body_lines:
        ln = ZERO_WIDTH_RE.sub("", raw)
        ln = ln.replace("\u00a0", " ")
        ln = ENTITY_RE.sub("", ln)
        ln = WATERMARK_RE.sub("", ln)
        s = ln.strip()
        if not s:
            continue
        if s.lower().startswith("<br"):
            continue
        if any(s.startswith(p) for p in _DROP_PREFIXES):
            continue
        # 盐神模板中的分页符独立成行（"1"），整行丢弃
        if source == "我不是盐神" and re.fullmatch(r"\d{1,3}", s):
            continue
        if _JUNK_LINE_RE.match(s):
            continue
        if HTML_HINT_RE.search(s):
            s = HTML_TAG_RE.sub("", s).strip()
            if not s:
                continue
        if s.startswith("#"):
            continue
        if len(s) > 140:
            paras.extend(sentence_split(s))
        else:
            paras.append(s)
    # 相邻重复段落去重（源站重复推送段落）
    deduped = []
    for p in paras:
        if not deduped or deduped[-1] != p:
            deduped.append(p)
    return strip_tail_junk(deduped)


def build_markdown(meta: dict, paras: list) -> str:
    """统一落盘格式：YAML front matter + 空行分隔段落。"""
    fm = ["---"]
    for key in ("title", "source", "source_url", "column", "date"):
        val = meta.get(key)
        if val:
            fm.append(f"{key}: {json.dumps(str(val), ensure_ascii=False)}")
    fm.append("---")
    body = "\n\n".join(paras)
    return "\n".join(fm) + "\n\n" + body + "\n"


# ---------------------------------------------------------------- 尾部残留清洗

# 源站页面底部 UI（盐选站 / 语雀 / 盐神等）：
#   编辑于 2022-04-01 18:52 · 禁止转载
#   为你推荐热门书单 / 换一换 / 「xxx」高分代表作 / 包含…题材作品 / 82.8 万热度
#   点击查看下一节 / 赞同 157 / 目录 / 15 评论 / 分享 / 页面异常
#   拖拽到此处 / 图片将完成下载 / 由AIX智能下载器…Pro提供 / 沐雨阅文广告
# 这些内容都追加在正文末尾，按「从尾部向前匹配连续垃圾块」的方式剥离。
_TAIL_DATE_RE = re.compile(
    r"^(?:编辑于|编辑到|编辑人于|偏辑于|发布于|发表于)\s*"
    r"(?:\d{4}[-年]\d{1,2}[-月]\d{1,2}日?|\d{1,2}[-月]\d{1,2}日?|"
    r"昨天|前天|今天|刚刚|\d+\s*(?:秒|分钟|小时|天|周|个?月|年)前)"
    r"(?:\s*\d{1,2}[:：]\d{2}|\s*\d{3,4})?\s*[.。]?\s*(?:[·・•\-]\s*.*)?$"
)
_TAIL_HARD_RES = [
    _TAIL_DATE_RE,
    re.compile(r"^(?:编辑于|编辑到|编辑人于|偏辑于|发布于|发表于)\s*\d[\d\-:：\s]*$"),
    re.compile(r"^.*[·・•\-]\s*禁止转载$"),
    re.compile(r"^点击查看下[一⼀]节$"),
    re.compile(r"^为你推荐热门书单$"),
    re.compile(r"^换一换$"),
    re.compile(r"^拖拽到此处$"),
    re.compile(r"^图片将完.{0,3}下载$"),
    re.compile(r"^由AIX.*Pro提供$"),
    re.compile(r"^免费读书网站.*沐雨阅文.*$"),
    re.compile(r"^小说之家为广大书友们提供.*分享给更多的书友们[！!]?$"),
    re.compile(r"^扫码下载知乎APP\s*客户端$"),
    re.compile(r"^您的会员即将到期$"),
    re.compile(r"^还剩\s*\d+\s*天到期.*$"),
    re.compile(r"^页面异常$"),
    re.compile(r"^该盐选专栏共\s*\d+\s*章.*$"),
    re.compile(r"^该(?:电子书|盐选专栏)共.*$"),
    re.compile(r"^继续阅读下一篇[:：].*查看本专栏全部\s*\d+\s*篇$"),
    re.compile(r"^.*查看全部评论.*$"),
    re.compile(r"^.*已全部读完查看详情.*$"),
    re.compile(r"^以上回答来自.*$"),
    re.compile(r"^.*意犹未尽.*继续阅读.*$"),
    re.compile(r"^会员专享.*$"),
    re.compile(r"^予人玫瑰[，,]\s*手[留余]香$"),
    re.compile(r"^还没有人赞赏.*$"),
    re.compile(r"^.*快来当第一个赞赏的人吧.*$"),
    re.compile(r"^_?请点击下方书籍卡片.*$"),
    re.compile(r"^点击下方卡片[，,].*$"),
    re.compile(r"^¥\s*\d+(?:\.\d+)?$"),
    re.compile(r"^加载中[.…]*$"),
    re.compile(r"^.*\d+\s*赞同\s*[·・]\s*\d+\s*评论文章$"),
    re.compile(r"^推荐阅读查看更多\d+条评论.*$"),
    re.compile(r"^赞同\s*\d+\s*条评论.*$"),
    re.compile(r"^赞同\s*[\d.,]+\s*万?.*(?:条评论|收藏|喜欢|收起).*$"),
    re.compile(r"^\d{4}-\d{2}-\d{2}\s*\d{1,2}:\d{2}:\d{2}评论.*$"),
    # 知乎页面标题残留：问题 - xxx的回答 - 知乎
    re.compile(r"^.*\s[-–—]\s.*的回答\s[-–—]\s知乎$"),
]
# 书单推荐卡片里的说明行（单独出现不足以判定，只用于允许块内通过）
_TAIL_CARD_RES = [
    re.compile(r"^「.*」.*(?:高分代表作|热门代表作|代表作)$"),
    re.compile(r"^.*年度作者.*(?:热门代表作|代表作)$"),
    re.compile(r"^包含.*题材作品$"),
    re.compile(r"^\d+(?:\.\d+)?\s*万热度$"),
    re.compile(r"^[\u4e00-\u9fa5A-Za-z]{1,8}\s*[·・]\s*[\u4e00-\u9fa5A-Za-z]{1,8}$"),
    re.compile(r"^\d{1,3}$"),
    re.compile(r"^\d+\.\d$"),
]
_TAIL_SOFT_RES = [
    re.compile(r"^赞同(?:\s*\d+(?:\.\d+)?\s*万?)?$"),
    re.compile(r"^目录(?:\s*\d+)?\s*评论(?:\s*分享)?$"),
    re.compile(r"^\d+\s*评论\s*分享$"),
    re.compile(r"^查看全部评论$"),
    re.compile(r"^\d+\s*赞同\s*[·・]\s*\d+\s*评论$"),
    re.compile(r"^目录$"),
    re.compile(r"^赞赏$"),
    re.compile(r"^(?:\d+\s*)?评论$"),
    re.compile(r"^(?:\d+\s*)?分享$"),
    re.compile(r"^立即续费$"),
]
# 语雀专栏导流块：来自「xx」专栏《…》/ 继续阅读下一篇 / 该盐选专栏共…
_TAIL_YUQUE_BLOCK_RE = re.compile(
    r"^(?:来自.*专栏《.*》|继续阅读下一篇[:：].*查看本专栏全部\s*\d+\s*篇|该盐选专栏共\s*\d+\s*章.*)$"
)
_YUQUE_START_RE = re.compile(r"^来自.*专栏《.*》$")
# 多回答页面的结构标记：若出现在待删后缀中，说明后面还有真实回答，禁止整块截断
_TAIL_CONTENT_MARK_RE = re.compile(
    r"^(?:更多回答|\d[\d,]*\s*人赞同了该回答|展开阅读全文|创作声明|已?关注)$"
)
# 粘连在最后一段行内的 UI 残留（含零宽字符、加粗标记）
_INLINE_TAIL_RE = re.compile(
    r"(?:"
    r"(?:编辑于|编辑到|编辑人于|偏辑于|发布于|发表于)\s*"
    r"(?:\d{4}[-年]\d{1,2}[-月]\d{1,2}日?|\d{1,2}[-月]\d{1,2}日?)"
    r"(?:\s*\d{1,2}[:：]\d{2}|\s*\d{3,4})?"
    r"|真诚赞赏[，,]\s*手留余香"
    r"|%?未读继续阅读盐选专栏"
    r"|已全部读完查看详情"
    r"|查看全部评论"
    r"|点击查看下[一⼀]节"
    r"|盐选专栏|电子书|讲书|杂志"
    r"|\d+\s*条评论"
    r"|赞同\s*\d+(?:\.\d+)?\s*万?"
    r")"
)
_INLINE_TAIL_EVIDENCE_RE = re.compile(
    r"禁止转载|IP\s*属地|赞同|条评论|分享|收藏|喜欢|收起|"
    r"真诚赞赏|未读继续阅读|会员专享|加入书架|去查看|已全部读完|"
    r"发布于\s*\d|编辑于\s*\d"
)


def _tail_plain(line: str) -> str:
    """去掉零宽字符与 markdown 加粗标记，便于匹配源站 UI 文案。"""
    s = ZERO_WIDTH_RE.sub("", str(line or ""))
    s = s.replace("**", "").replace("__", "")
    return s.strip()


def strip_inline_tail(line: str) -> str:
    """截掉最后一段末尾粘连的源站 UI（如「…安息了。编辑于 2022-…赞同 1362」）。"""
    raw = ZERO_WIDTH_RE.sub("", str(line or ""))
    plain = _tail_plain(raw)
    for m in _INLINE_TAIL_RE.finditer(plain):
        rest = plain[m.start():]
        # 「盐选专栏 / 电子书 / 讲书 / 杂志」也可能是正文用词，须有 UI 证据才截断
        if re.match(r"^(?:盐选专栏|电子书|讲书|杂志)", rest) \
                and not _INLINE_TAIL_EVIDENCE_RE.search(rest):
            continue
        prefix = plain[:m.start()].rstrip(" \t\u3000.。，,;；")
        return prefix
    return line


def _tail_marker_kind(line: str):
    s = _tail_plain(line)
    if not s:
        return None
    for r in _TAIL_HARD_RES:
        if r.match(s):
            return "hard"
    for r in _TAIL_SOFT_RES:
        if r.match(s):
            return "soft"
    for r in _TAIL_CARD_RES:
        if r.match(s):
            return "card"
    return None


def _tail_block_start(line: str) -> bool:
    """明确的 UI 词（评论 / 目录 / 赞同 / 分享），可作为块起点。"""
    s = _tail_plain(line)
    return bool(re.match(
        r"^(?:赞同(?:\s*\d+(?:\.\d+)?\s*万?)?|目录(?:\s*\d+)?\s*评论(?:\s*分享)?|"
        r"\d+\s*评论\s*分享|目录|(?:\d+\s*)?评论|(?:\d+\s*)?分享)$", s))


def _tail_junkish(line: str, prev: str = "") -> bool:
    """垃圾块内的行：命中标记、短元数据行，或「点击查看下一节」后的标题行。

    正文句（以 。」』… 结尾、以引号开头、过长）一律视为故事内容，
    避免把多章节合并文章中「目录/评论」后的下一章正文误当尾部垃圾。
    """
    s = _tail_plain(line)
    if not s:
        return True
    if _tail_marker_kind(s):
        return True
    if len(s) > 45:
        return False
    if re.search(r"[。」』…]$", s) or s.startswith(("「", "“")):
        return False
    if re.search(r"[！？!?]$", s):
        # 下一节标题可能带问号/感叹号，但只在「点击查看下一节」正后方放行
        return bool(re.match(r"^点击查看下[一⼀]节$", _tail_plain(prev)))
    return True


def find_tail_cut(lines: list) -> int:
    """返回应从第几行（非空行序列）开始截断；无需截断返回 len(lines)。"""
    n = len(lines)
    if n == 0:
        return 0
    start = max(0, n - 28)

    # 1) 语雀专栏导流块：块内可能夹带一行长摘要，后续紧跟日期行
    def has_content_after(i: int) -> bool:
        return any(_TAIL_CONTENT_MARK_RE.match(_tail_plain(lines[k])) for k in range(i, n))

    for i in range(max(0, n - 16), n):
        if _TAIL_YUQUE_BLOCK_RE.match(_tail_plain(lines[i])):
            if (any(_TAIL_DATE_RE.match(_tail_plain(lines[k])) for k in range(i + 1, n))
                    and not has_content_after(i)):
                return i

    def suffix_ok(i: int) -> bool:
        for k in range(i, n):
            if _TAIL_CONTENT_MARK_RE.match(_tail_plain(lines[k])):
                return False
            prev = lines[k - 1] if k > i else ""
            if not _tail_junkish(lines[k], prev):
                return False
        return True

    def pull_column_line(i: int) -> int:
        # 「来自…专栏《…》」紧挨在导流块前，一并移除
        if i > 0 and re.match(r"^来自.*专栏", _tail_plain(lines[i - 1])):
            return i - 1
        return i

    # 2) 最早出现的硬标记（日期 / 点击查看下一节 / 书单 / 下载器水印…）
    for i in range(start, n):
        if _tail_marker_kind(lines[i]) == "hard" and suffix_ok(i):
            return pull_column_line(i)

    # 3) 仅有软标记的块（赞同 / 目录 / 评论 / 分享…）
    #    需块内至少两个标记、或末尾仅 1-2 行、或紧跟「作者 等」卡片行，
    #    以免把多章节正文中间的「目录 N 评论」分隔行当尾部。
    for i in range(start, n):
        if _tail_marker_kind(lines[i]) == "soft" and suffix_ok(i):
            marks = sum(1 for k in range(i, n) if _tail_marker_kind(lines[k]))
            has_card = bool(re.search(r"\s+等$", _tail_plain(lines[-1])))
            if marks >= 2 or (n - i) <= 2 or has_card:
                return i

    # 4) 无 UI 标记的书单推荐卡片：…\n<书名>\n<作者> 等
    #    「作者 等」几乎不会出现在正文结尾，作为强锚点；向前最多再吞一行书名/副标题。
    last_plain = _tail_plain(lines[-1])
    if (n >= 2 and len(last_plain) <= 24
            and re.search(r"\s+等$", last_plain)
            and _is_card_title(lines[-2])):
        cut = n - 2
        if cut >= 1 and _is_card_extra(lines[cut - 1]):
            cut -= 1
        return cut
    return n


_TAIL_END_MARK_RE = re.compile(
    r"^[（(【\[]?\s*(?:全文完|全文完结|完结|完|THE\s*END|END|—+\s*end)\s*[。.!！]?[）)】\]]?$",
    re.I,
)
_TAIL_META_PREFIX_RE = re.compile(
    r"^(?:作者|作者署名|作者名|文|图|编辑|责编|来源|注|PS|P\.S|原标题|原文)",
    re.I,
)


def _is_card_title(line: str) -> bool:
    s = _tail_plain(line)
    if not s or len(s) > 45:
        return False
    if _TAIL_END_MARK_RE.match(s):
        return False
    return not s.endswith(("。", "；", ";", "」", "』", "）", ")"))


def _is_card_extra(line: str) -> bool:
    """书单卡片第三行（副标题/标签），需比书名更短且不是正文句或作者行。"""
    s = _tail_plain(line)
    if not s or len(s) > 30:
        return False
    if _TAIL_END_MARK_RE.match(s) or _TAIL_META_PREFIX_RE.match(s):
        return False
    return not s.endswith(("。", "！", "？", "!", "?", "；", ";", "…", "」", "』", "）", ")"))


def yuque_block_span(lines: list, i: int) -> int:
    """lines[i] 起若是语雀专栏导流块，返回块结束下标（不含）；否则返回 i。

    块结构：来自…专栏《…》/ 继续阅读下一篇…查看本专栏全部 N 篇 /
    [一行长摘要] / 日期行 / 赞同…条评论… / 分享 等 UI 行。
    用于多回答页面中间导流块的原地清除（不截断后续回答）。
    """
    n = len(lines)
    if i >= n or not _YUQUE_START_RE.match(_tail_plain(lines[i])):
        return i
    j = i + 1
    has_next = False
    if j < n and re.match(r"^继续阅读下一篇[:：]", _tail_plain(lines[j])):
        j += 1
        has_next = True
    elif j < n and _TAIL_YUQUE_BLOCK_RE.match(_tail_plain(lines[j])):
        j += 1
    if j < n and not _tail_marker_kind(lines[j]) and len(_tail_plain(lines[j])) > 30:
        j += 1  # 导流摘要
    saw_date = False
    while j < n and _tail_marker_kind(lines[j]) in ("hard", "soft"):
        if _TAIL_DATE_RE.match(_tail_plain(lines[j])):
            saw_date = True
        j += 1
    # 至少要有「继续阅读下一篇」或日期行佐证，避免把正文里引用专栏名的一行当导流块
    if not (has_next or saw_date):
        return i
    return j


def strip_tail_junk(paras: list) -> list:
    """清洗段落列表末尾的源站 UI 残留。"""
    out = list(paras)
    if out:
        fixed = strip_inline_tail(str(out[-1]))
        if fixed != str(out[-1]).strip():
            if fixed:
                out[-1] = fixed
            else:
                out.pop()
    lines = [str(p).strip() for p in out if str(p).strip()]
    cut = find_tail_cut(lines)
    return out[:cut] if cut < len(out) else out


def preview_of(paras: list, limit: int = 80) -> str:
    text = paras[0] if paras else ""
    return text[:limit] + ("…" if len(text) > limit else "")


# ---------------------------------------------------------------- 语雀 markdown 清洗

# markdown 图片（本库无图惯例，整行丢弃）
_MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>", re.I)
# markdown 链接保留文字丢弃目标
_MD_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
# 行内 HTML 标签（font/span 等）
_INLINE_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")
# HTML 实体
_ENTITY_DEC_RE = re.compile(r"&#(\d+);")
_MD_HEADING_RE = re.compile(r"^#{1,6}\s+")


def clean_markdown_source(md: str) -> list:
    """清洗语雀导出的 markdown 正文为段落列表。"""
    out = []
    for raw in md.split("\n"):
        ln = _MD_IMAGE_RE.sub("", raw)
        ln = _MD_LINK_RE.sub(r"\1", ln)
        ln = _INLINE_TAG_RE.sub("", ln)
        ln = _ENTITY_DEC_RE.sub(lambda m: chr(int(m.group(1))), ln)
        ln = ZERO_WIDTH_RE.sub("", ln)
        s = ln.strip()
        if not s:
            continue
        s = _MD_HEADING_RE.sub("", s).strip()
        s = WATERMARK_RE.sub("", s)
        if not s or _JUNK_LINE_RE.match(s):
            continue
        out.append(s)
    return out
