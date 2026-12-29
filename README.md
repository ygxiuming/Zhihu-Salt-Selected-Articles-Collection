<div align="center">

# 🧂 知乎盐选文章收藏

**收集 · 清洗 · 在线阅读 · 自动同步** —— 一个会自己长大的盐选文章库

[![在线阅读](https://img.shields.io/badge/%F0%9F%93%96-在线阅读站点-8a5a2b?style=for-the-badge)](https://ygxiuming.github.io/Zhihu-Salt-Selected-Articles-Collection/)
[![GitHub 仓库](https://img.shields.io/badge/%E2%98%85-Star%20%E6%94%AF%E6%8C%81-24292e?style=for-the-badge&logo=github)](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection)

[![部署状态](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/actions/workflows/deploy.yml/badge.svg)](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/actions/workflows/deploy.yml)
[![同步源站](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/actions/workflows/sync.yml/badge.svg)](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/actions/workflows/sync.yml)
[![收录文章](https://img.shields.io/badge/dynamic/json?query=total&url=https%3A%2F%2Fraw.githubusercontent.com%2Fygxiuming%2FZhihu-Salt-Selected-Articles-Collection%2Fmain%2Fdata%2Fstats.json&label=%E6%94%B6%E5%BD%95&color=8a5a2b&suffix=%20%E7%AF%87)](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/tree/main)
[![最近同步](https://img.shields.io/badge/dynamic/json?query=updated&url=https%3A%2F%2Fraw.githubusercontent.com%2Fygxiuming%2FZhihu-Salt-Selected-Articles-Collection%2Fmain%2Fdata%2Fstats.json&label=%E6%9C%80%E8%BF%91%E5%90%8C%E6%AD%A5&color=6f6c64)](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/actions)
[![Release](https://img.shields.io/github/v/release/ygxiuming/Zhihu-Salt-Selected-Articles-Collection?color=b0854f)](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/releases)
[![仓库体积](https://img.shields.io/github/repo-size/ygxiuming/Zhihu-Salt-Selected-Articles-Collection?color=6f6c64)](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection)

[在线阅读](https://ygxiuming.github.io/Zhihu-Salt-Selected-Articles-Collection/) ·
[总目录](./目录.md) ·
[数据源](#-数据源) ·
[同步机制](#-自动同步机制) ·
[快照下载](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/releases) ·
[本地开发](#%EF%B8%8F-本地开发)

![在线阅读站点首页](docs/images/home-light.png)

</div>

---

> 由于该死的抖音老是推送，让我有时候想看盐选文章，但是又不甘心花这个钱。
> 所以一般都是从知乎盐选搬运工和我不是盐神的网站上进行观看的，在这感谢大佬的付出。
> 可能是由于网站的不稳定，有时候访问不了，所以创建该仓库收藏大佬网站上的文章。
> 仅供个人收藏，解解书瘾。如有其他意见，可联系本人，将会把该仓库转为私有。

## ✨ 特性

- 🎨 **全新阅读界面** — 「暖纸阅读 · 盐晶琥珀」设计：明暗双主题、衬线正文、阅读进度条、字号调节，偏好本地记忆
- 📑 **悬浮目录 + 返回目录** — 阅读页右侧（移动端为抽屉）自动生成本文目录，支持 **章节搜索** 与 **分页**（每页 12 节）；自动识别「第 N 章 / 第 N 节 / 番外 / 尾声 / 后记」等纯文本章节标题并排版为小标题，滚动时高亮当前章节，一键定位或返回文章列表
- 🔍 **标题/专栏即时搜索 + 分页** — 首页搜索框与「全部文章」浏览区直接读取仓库元数据索引，支持关键词过滤、高亮、拼音首字母分组与 **每页 50 篇分页**，4.8 万篇毫秒级响应
- 🪶 **极简站壳** — GitHub Pages 只发布一个首页 HTML + 静态资源（约百 KB），不生成逐篇卡片页，也无需 Pagefind 分片
- 📡 **正文按需加载** — 全文从 GitHub raw 直链拉取（jsDelivr 备用线路），单页阅读器即时渲染，**Pages 体积恒定不随文章数增长**
- 🔄 **一键手动同步** — Actions 页面手动触发（可选来源与数量），新文章抓取后自动更新索引与订阅，站内即时可读
- 🧹 **深度清洗** — 去水印/去排版噪音/统一元数据，并剥离正文末尾的源站 UI 残留（`编辑于 … · 禁止转载`、热门书单推荐、`点击查看下一节`、`赞同 / 目录 / 评论 / 分享`、下载器水印、多回答页面的专栏导流块等），目录内链由文件系统生成，0 死链
- 📦 **全量快照** — 每月 1 号自动发布 ZIP 到 Releases（无更新则跳过），免克隆获取全量
- 🛡️ **多源容错** — 任一源站失联自动跳过，恢复后自动续传，互不阻塞

## 📖 三种阅读方式

**① 在线站点（推荐）** — 打开 [阅读站](https://ygxiuming.github.io/Zhihu-Salt-Selected-Articles-Collection/)，搜索框即时检索标题与专栏，点击文章进入单页阅读器（全文从 raw 直链加载）：

| 首页（浅色） | 阅读页（夜间） |
|:---:|:---:|
| ![首页浅色](docs/images/home-light.png) | ![文章页夜间](docs/images/article-dark.png) |

| 阅读页（浅色） | 首页（夜间） |
|:---:|:---:|
| ![文章页浅色](docs/images/article-light.png) | ![首页夜间](docs/images/home-dark.png) |

**② GitHub 内浏览** — 从 [目录.md](./目录.md) 进入，各源目录按拼音首字母分组（如 [我不是盐神/目录-A.md](./我不是盐神/目录-A.md)），内链直达 Markdown 原文。

**③ 全量下载** — [Releases](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/releases) 每月发布全量 ZIP 快照。

## 🔖 订阅链接（RSS / 自定义阅读壳）

**一个订阅源即可获取当前仓库内全部 6 个来源的所有文章**（4.87 万篇，随同步自动更新），
按阅读器/壳子支持的格式选用对应地址，前缀统一为
`https://raw.githubusercontent.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/main/`：

| 格式 | 完整地址 | 说明 |
|---|---|---|
| **RSS 2.0（主推）** | `https://raw.githubusercontent.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/main/feeds/rss.xml` | 全库统一订阅，约 30MB，每条以 `<category>` 标注来源；适合 RSS 阅读器 |
| **JSON Feed 1.1** | `https://raw.githubusercontent.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/main/feeds/feed.json` | 同一全库统一订阅的 **JSON** 版，适合支持 JSON 的阅读器/壳子 |
| **书单 JSON** | `https://raw.githubusercontent.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/main/feeds/catalog.json` | 纯 JSON 书单，含标题 + 在线阅读链接 + GitHub raw 全文直链，方便自定义书源解析 |
| Atom 1.0 | `https://raw.githubusercontent.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/main/feeds/atom.xml` | 同一全库统一订阅的 Atom 版 |
| OPML 清单 | `https://raw.githubusercontent.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/main/feeds/subscriptions.opml` | 一键导入上述全部订阅地址 |
| 轻量 RSS（备选） | `https://raw.githubusercontent.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/main/feeds/rss-lite.xml` | 每源前 100 篇（约 445KB），仅在阅读器拉不动全量时使用 |
| 按源 RSS（备选） | 前缀 + `feeds/yanshen.xml` · `yanxuanwk.xml` · `zhbyg.xml` · `yuque.xml` · `saltsgod.xml` · `yanxuanorg.xml` | 只在需要单独订阅某个来源时使用 |

> **关于多格式**：订阅文件是 GitHub 仓库里的静态文件，同一个 URL 不会按请求自动返回 XML 或 JSON；
> 全库内容在各格式中完全一致，只是地址不同（如 `rss.xml` = XML、`feed.json` / `catalog.json` = JSON）。

所有订阅条目中的链接都指向在线阅读站的单页阅读器（`.../#/read/<仓库路径>`），正文在页面打开时按需从 raw 直链加载。
订阅文件统一放在仓库根目录 [`feeds/`](./feeds/)，由 `scripts/build_feeds.py` 在同步与标题清洗后自动重建；网页「统一订阅源」区块及各格式卡片均支持一键复制。

## 📡 数据源

| 来源 | 状态 | 说明 |
|---|:---:|---|
| [我不是盐神](https://onehu.xyz/) | ✅ 活跃 | 最老牌盐选站，每日增量同步 |
| [盐选文库](https://www.yanxuanwk.com/) | ✅ 静态归档 | 收录 1.1 万+ 篇，免登录 |
| [知乎搬运工](https://www.zhbyg.top/) | ⚠️ 常失联 | 存量 7000+ 篇，恢复后自动续传 |
| [语雀·知乎盐选库](https://www.yuque.com/dayuyu-ualcu/azo1ge) | 🧪 已停更 | 1000+ 篇精选全文（登录态导入） |
| [盐神居](https://saltsgod.com/) | 📦 静态补录 | 833 篇完整篇目（已滤除「第 N 节」专栏分节碎片），2024-05 后停更；随 `all` 自动同步 |
| [盐选站](https://www.yanxuan.org/) | 🔒 默认关闭 | 4.16 万篇归档，2026-02 后停更；**原站要求「只用作试读欣赏，请 24 小时内删除」**，需 `SYNC_ENABLE_YANXUANORG=1` 显式启用，建议配合 `--limit` 分批 |

各源文章**跨源自动去重**（标题归一化指纹 + 原文 URL 双保险）。

> **合规提示**：以上均为第三方公开搬运站，内容版权归知乎及原作者所有。本仓库仅作个人非商业阅读备份，
> 每篇文章均保留 `source` / `source_url` 溯源信息，并设有 24 小时侵权删除响应机制。
> 详见文末「⚖️ 版权与免责声明」。

## 🔄 自动同步机制

```mermaid
flowchart LR
    A["📡 源站<br/>我不是盐神 · 盐选文库 · 盐神居<br/>（语雀 / 知乎搬运工 / 盐选站按需）"] -->|"Actions 手动触发 · 限速 1 req/s<br/>双重去重 · 提前退出"| B["⚙️ GitHub Actions"]
    B -->|"有新增才提交"| C[("🗃️ 本仓库<br/>Markdown + 索引 + feeds/ 订阅")]
    C -->|"自动构建（仅站壳变更时）"| D["🪶 首页 HTML + CSS/JS<br/>约百 KB"]
    D --> E["🚀 GitHub Pages<br/>ygxiuming.github.io"]
    C -->|"索引 / 正文 / 订阅均走 raw 直链"| E
    C -->|"每月 1 号（有更新才发布）"| F["📦 Release 全量 ZIP"]
```

- **增量友好**：列表页严格按时间倒序，连续 5 页无新增即提前结束，单次扫描分钟级
- **永不漏抓**：URL 与标题指纹双重去重替代断点标记，对漏抓免疫
- **防禁用**：定时任务临近 GitHub「60 天无活动」限制时自动空提交保活
- **产物校验**：CI 构建后校验首页 HTML 完整性；部署体积恒定，不受文章数影响
- **容量预案**：站点/仓库/快照三层限额的分级应对方案见 [docs/存储与扩容预案.md](./docs/存储与扩容预案.md)

## 📁 仓库结构

```
├── 我不是盐神/ 知乎搬运工/ 盐选文库/ 语雀盐选库/   # 文章（front matter + 规范正文）
├── 盐神居/ 盐选站/                                 # 新增两源（盐选站默认关闭，按需启用）
│   └── 目录-*.md                                   # 拼音首字母分组目录（脚本生成，永不失配）
├── 目录.md               # 总目录入口
├── feeds/                # 全部订阅文件（RSS / Atom / JSON Feed / OPML / 书单 JSON，走 raw）
├── data/
│   ├── articles_index.json   # 全库元数据索引（去重 / 目录生成 / 浏览筛选，走 raw）
│   ├── stats.json            # 统计（本页徽章数据源）
│   └── progress/             # 各源同步进度
├── scripts/              # 迁移 / 校验 / 同步工具链（Python）
│   ├── cleanlib.py       #   清洗与规范化共享库（含标题清洗 / Hugo slug 复现）
│   ├── clean_titles.py   #   存量标题与文件名清洗（幂等，含改名映射报告）
│   ├── clean_tails.py    #   正文末尾源站 UI 残留清洗（幂等，含移除明细报告）
│   ├── build_feeds.py    #   订阅源生成（RSS / Atom / JSON Feed / OPML / 书单 JSON）
│   ├── catalog.py        #   索引 / 目录 / 统计生成
│   ├── validate.py       #   六项校验（文件名 / front matter / 残留 / 目录内链 / 收录 / slug 冲突）
│   ├── verify_site.py    #   构建产物完整性校验（CI 用）
│   └── sync/             #   同步框架 + 六源适配器
├── layouts/ static/ hugo.toml   # 极简站壳（暖纸主题 / 单页 raw 阅读器 / 即时筛选）
└── .github/workflows/    # 同步 / 部署 / 快照 三个工作流
```

## 🛠️ 本地开发

```bash
# 环境要求：Python 3.12+（uv）、Hugo extended ≥0.154
uv venv && uv pip install -r scripts/requirements.txt

# 校验仓库（文件名 / front matter / 清洗残留 / 目录内链 / 收录 / slug 冲突）
uv run python scripts/validate.py

# 清洗正文末尾的源站 UI 残留（--dry-run 只统计不改动；执行后自动重建索引/目录/订阅）
uv run python scripts/clean_tails.py --dry-run
uv run python scripts/clean_tails.py

# 手动同步（增量，--limit 0 为不限；GitHub Actions 默认每源 800 篇）
uv run python scripts/sync/run_sync.py --sources all --limit 800

# 只同步活跃源 / 指定源
uv run python scripts/sync/run_sync.py --sources yanshen,yanxuanwk,saltsgod --limit 800

# 启用默认关闭的 4 万篇归档源（请先阅读下方版权与容量说明，建议分批）
SYNC_ENABLE_YANXUANORG=1 uv run python scripts/sync/run_sync.py \
  --sources yanxuanorg --limit 500

# 本地建站预览（只构建单页站壳，索引与正文直接走 GitHub raw）
hugo --minify --gc && python3 scripts/verify_site.py public
python3 -m http.server -d public 8000
```

## ⚖️ 版权与免责声明

- **权利归属**：本仓库与在线站点收录的内容均采集自上述第三方公开搬运站，**著作权归原作者及知乎所有**；本仓库与知乎官方无任何关联，也不代表其立场。
- **使用范围**：**仅供个人非商业阅读、学习与收藏备份**。不提供付费内容破解、批量下载或任何牟利渠道，建议通过知乎盐选官方渠道支持正版。
- **来源溯源**：每篇 Markdown 的 front matter 均保留 `source`（来源站）与 `source_url`（原文地址），在线阅读页与目录页亦展示「阅读原文 ↗」，便于权利人核对与追溯。
- **侵权删除机制**：如原作者、知乎或任何权利人认为某篇文章涉及侵权，请在本仓库 [Issues](https://github.com/ygxiuming/Zhihu-Salt-Selected-Articles-Collection/issues) 中说明文章标题或原文链接，**核实后 24 小时内删除**，并同步移除索引、目录页与站点发布内容；必要时可将仓库立即转为私有。
- **源站特别要求**：`yanxuan.org`（盐选站）页面明确声明「本站（yanxuan.org）只用作试读欣赏！请二十四小时内删除，并支持正版！」。为尊重源站要求并控制风险，该源**默认关闭**（不随 `--sources all` 自动抓取，也不建议在公开站点批量展示），仅在设置 `SYNC_ENABLE_YANXUANORG=1` 后用于本地试读归档；启用前请自行评估版权合规与容量影响。
- **容量提示**：盐选站已导入约 3 万篇，仓库正文约 2.1GB；但采用「极简站壳 + raw 直链」架构后，GitHub Pages 仅发布约百 KB，不再受 1GB 发布上限约束。仓库与快照容量仍请留意 [存储与扩容预案](./docs/存储与扩容预案.md)。
- **免责**：本仓库不对第三方站点的可用性、内容准确性或合法性作任何保证；任何访问、下载或使用行为由使用者自行判断并承担相应责任。

---

<div align="center">

**如果这个仓库对你有帮助，欢迎 Star ⭐ 让更多人看到**

</div>
