/* 盐选收藏 · 极简站壳交互层（零外部依赖，配合 style.css）
   - 主题/字号持久化、移动端抽屉、阅读进度、返回顶部
   - 索引与全文全部从 GitHub raw 按需加载（jsDelivr 备用线路）
   - 首页标题/专栏即时搜索 + 按来源筛选 + 拼音首字母分组
   - 单页阅读器：hash 路由 #/read/<仓库路径>，marked 渲染正文
   - 订阅地址一键复制
   */
(function () {
  "use strict";

  var $ = function (s, el) { return (el || document).querySelector(s); };
  var $$ = function (s, el) { return [].slice.call((el || document).querySelectorAll(s)); };
  var esc = function (s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  };
  var encodePath = function (p) {
    return String(p || "").split("/").map(encodeURIComponent).join("/");
  };
  var SITE_PREFIX = location.pathname + location.search;

  /* ---------- 主题 ---------- */
  var themeBtn = $("#theme-toggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var pref = localStorage.getItem("theme") || "auto";
      var next = pref === "dark" ? "light" : "dark";
      localStorage.setItem("theme", next);
      document.documentElement.dataset.theme = next;
    });
  }

  /* ---------- 字号（FAB 簇） ---------- */
  var clamp = function (v) { return Math.min(22, Math.max(15, v)); };
  function applyFont(v) {
    document.documentElement.style.setProperty("--read-scale", v / 18);
    localStorage.setItem("font-size", v);
  }
  document.documentElement.style.setProperty(
    "--read-scale", (parseInt(localStorage.getItem("font-size") || "18", 10)) / 18);
  [["font-minus", -1], ["font-plus", 1], ["font-reset", 0]].forEach(function (pair) {
    var el = document.getElementById(pair[0]);
    if (!el) return;
    el.addEventListener("click", function () {
      var cur = parseInt(localStorage.getItem("font-size") || "18", 10);
      applyFont(pair[1] === 0 ? 18 : clamp(cur + pair[1]));
    });
  });

  /* ---------- 移动端抽屉 ---------- */
  var drawer = $("#drawer"), backdrop = $("#drawer-backdrop"), navToggle = $("#nav-toggle");
  function closeDrawer() {
    if (drawer) drawer.classList.remove("open");
    if (backdrop) backdrop.classList.remove("open");
  }
  if (navToggle && drawer) {
    navToggle.addEventListener("click", function () {
      drawer.classList.add("open");
      if (backdrop) backdrop.classList.add("open");
    });
  }
  if (backdrop) backdrop.addEventListener("click", closeDrawer);

  /* ---------- 阅读进度条 + FAB 显隐 ---------- */
  var progress = $("#read-progress"), fabs = $("#fabs");
  var tocRaf = 0;
  function onScroll() {
    var st = window.scrollY;
    if (progress) {
      var h = document.documentElement.scrollHeight - window.innerHeight;
      progress.style.width = (h > 0 ? Math.min(100, st / h * 100) : 0) + "%";
    }
    if (fabs) fabs.classList.toggle("show", st > 500);
    if (window.__tocSpy && !tocRaf) {
      tocRaf = requestAnimationFrame(function () {
        tocRaf = 0;
        if (window.__tocSpy) window.__tocSpy();
      });
    }
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
  var toTop = $("#back-top");
  if (toTop) toTop.addEventListener("click", function () {
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  /* ---------- 首页统计数字滚动 ---------- */
  $$("[data-countup]").forEach(function (el) {
    var target = parseInt(el.dataset.countup, 10) || 0;
    var t0 = null, dur = 900;
    function tick(t) {
      if (!t0) t0 = t;
      var p = Math.min(1, (t - t0) / dur);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(target * eased).toLocaleString("zh-Hans-CN");
      if (p < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });

  /* ---------- 订阅地址一键复制 ---------- */
  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }
  $$(".copy-btn[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var url = btn.dataset.copy || "";
      var prev = btn.textContent;
      function feedback(text, cls) {
        btn.textContent = text;
        if (cls) btn.classList.add(cls);
        window.setTimeout(function () {
          btn.textContent = prev;
          btn.classList.remove("copied");
        }, 1800);
      }
      function done() { feedback("已复制", "copied"); }
      function fail() { feedback("请手动复制", ""); }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done, function () {
          fallbackCopy(url) ? done() : fail();
        });
      } else {
        fallbackCopy(url) ? done() : fail();
      }
    });
  });

  /* ---------- 索引加载：raw 主线路 + jsDelivr 兜底 ---------- */
  var browser = $("#browser");
  var rawBase = (browser && browser.dataset.raw) || "";
  var repoUrl = (browser && browser.dataset.repoUrl) || "#";
  var indexPromise = null;
  function loadIndex() {
    if (indexPromise) return indexPromise;
    var url = (browser && browser.dataset.index) || "";
    var owner = "", repo = "", branch = "main";
    var m = rawBase.match(/raw\.githubusercontent\.com\/([^/]+)\/([^/]+)\/([^/]+)\//);
    if (m) { owner = m[1]; repo = m[2]; branch = m[3]; }
    var alt = owner ? "https://cdn.jsdelivr.net/gh/" + owner + "/" + repo +
      "@" + branch + "/data/articles_index.json" : "";
    var urls = alt ? [url, alt] : [url];
    function tryLoad(i) {
      if (i >= urls.length) return Promise.reject(new Error("index failed"));
      return fetch(urls[i], { mode: "cors" }).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).catch(function () { return tryLoad(i + 1); });
    }
    indexPromise = tryLoad(0);
    return indexPromise;
  }

  var SRC_COLORS = {
    "我不是盐神": "var(--src-yanshen)",
    "盐选文库": "var(--src-yanxuanwk)",
    "知乎搬运工": "var(--src-zhbyg)",
    "语雀盐选库": "var(--src-yuque)",
    "盐神居": "var(--src-saltsgod)",
    "盐选站": "var(--src-yanxuanorg)"
  };

  function readerHref(a) {
    return SITE_PREFIX + "#/read/" + encodePath(a.p);
  }

  /* ---------- 首页标题/专栏即时搜索 ---------- */
  var heroInput = $("#hero-search-input"), heroResults = $("#search-results");
  if (heroInput && heroResults) {
    var deb = null;
    var collator = null;
    try { collator = new Intl.Collator("zh-Hans-CN", { numeric: true }); } catch (e) {}
    function doHeroSearch() {
      var q = heroInput.value.trim().toLowerCase();
      if (!q) { heroResults.hidden = true; heroResults.innerHTML = ""; return; }
      loadIndex().then(function (data) {
        var arts = data.articles || [];
        var hits = arts.filter(function (a) {
          return (a.t && a.t.toLowerCase().indexOf(q) >= 0) ||
            (a.c && a.c.toLowerCase().indexOf(q) >= 0);
        });
        if (collator) hits.sort(function (a, b) { return collator.compare(a.t, b.t); });
        var top = hits.slice(0, 12);
        heroResults.innerHTML = top.length
          ? '<div class="sr-head">命中 ' + hits.length.toLocaleString("zh-Hans-CN") + ' 篇 · 显示前 ' + top.length + '</div>' +
            top.map(function (a) {
              return '<a class="sr-item" href="' + esc(readerHref(a)) + '">' +
                '<span class="sr-title">' + esc(a.t) + '</span>' +
                '<span class="sr-src">' + esc(a.s) + '</span></a>';
            }).join("") +
            '<button type="button" class="sr-all">在下方列表中查看全部 →</button>'
          : '<div class="sr-empty">没有匹配的标题，换个关键词试试</div>';
        heroResults.hidden = false;
        var all = $(".sr-all", heroResults);
        if (all) all.addEventListener("click", function () {
          heroResults.hidden = true;
          if (window.__browseSetQuery) window.__browseSetQuery(heroInput.value.trim());
          var b = $("#browse");
          if (b) b.scrollIntoView({ behavior: "smooth" });
        });
      }).catch(function () {
        heroResults.innerHTML = '<div class="sr-empty">索引加载失败，稍后重试</div>';
        heroResults.hidden = false;
      });
    }
    heroInput.addEventListener("input", function () {
      clearTimeout(deb);
      deb = setTimeout(doHeroSearch, 150);
    });
    heroInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && heroInput.value.trim()) {
        e.preventDefault();
        heroResults.hidden = true;
        if (window.__browseSetQuery) window.__browseSetQuery(heroInput.value.trim());
        var b = $("#browse");
        if (b) b.scrollIntoView({ behavior: "smooth" });
      }
      if (e.key === "Escape") { heroResults.hidden = true; }
    });
    document.addEventListener("click", function (e) {
      if (!heroResults.hidden && !$("#search").contains(e.target)) heroResults.hidden = true;
    });
  }

  /* ---------- 浏览区：标题即时筛选 + 拼音首字母 + 分页 ---------- */
  var BROWSE_PAGE = 50;
  var browseState = { q: "", letter: "全部", page: 1, source: "" };
  var browseMount = null;
  function setBrowseQuery(q) {
    browseState.q = q || "";
    browseState.page = 1;
    if (browseMount) browseMount();
  }
  window.__browseSetQuery = setBrowseQuery;
  function setBrowseSource(s) {
    browseState.source = s || "";
    browseState.q = "";
    browseState.letter = "全部";
    browseState.page = 1;
    if (browseMount) browseMount();
  }

  if (browser) {
    var collator = null;
    try { collator = new Intl.Collator("zh-Hans-CN", { numeric: true }); } catch (e) {}
    var allArts = [];

    function normLetter(a) { return a.i === "0" ? "#" : a.i; }
    function filtered(arts) {
      var q = browseState.q.toLowerCase();
      return arts.filter(function (a) {
        if (browseState.source && a.s !== browseState.source) return false;
        if (browseState.letter !== "全部" && normLetter(a) !== browseState.letter) return false;
        if (!q) return true;
        if (a.t.toLowerCase().indexOf(q) >= 0) return true;
        return a.c && a.c.toLowerCase().indexOf(q) >= 0;
      });
    }
    function hi(title) {
      var q = browseState.q.trim();
      if (!q) return esc(title);
      var i = title.toLowerCase().indexOf(q.toLowerCase());
      if (i < 0) return esc(title);
      return esc(title.slice(0, i)) + "<mark>" + esc(title.slice(i, i + q.length)) + "</mark>" +
        esc(title.slice(i + q.length));
    }
    function pagerHtml(cur, total) {
      var nums = [];
      var last = 0;
      for (var p = 1; p <= total; p++) {
        if (p === 1 || p === total || Math.abs(p - cur) <= 2) {
          if (last && p - last > 1) nums.push("…");
          nums.push(p);
          last = p;
        }
      }
      return '<button type="button" class="bp-btn" data-page="' + (cur - 1) + '"' +
        (cur <= 1 ? " disabled" : "") + '>‹ 上一页</button>' +
        '<span class="bp-nums">' + nums.map(function (n) {
          if (n === "…") return '<span class="bp-gap">…</span>';
          return '<button type="button" class="bp-num' + (n === cur ? " on" : "") +
            '" data-page="' + n + '"' + (n === cur ? ' aria-current="page"' : "") + ">" + n + "</button>";
        }).join("") + "</span>" +
        '<button type="button" class="bp-btn" data-page="' + (cur + 1) + '"' +
        (cur >= total ? " disabled" : "") + '>下一页 ›</button>';
    }

    browser.innerHTML = '<div class="browse-skeleton">' +
      '<div class="sk"></div>'.repeat(6) + "</div>";

    loadIndex().then(function (data) {
      allArts = data.articles || [];
      if (collator) allArts.sort(function (a, b) { return collator.compare(a.t, b.t); });
      var letters = ["全部"].concat(
        allArts.map(normLetter).filter(function (v, i, arr) {
          return v !== "0" && arr.indexOf(v) === i;
        }).sort());

      browser.innerHTML =
        '<div class="browse-bar">' +
        '<input class="browse-filter" type="search" placeholder="输入标题或专栏关键词，即时筛选" autocomplete="off">' +
        '<div class="browse-letters" role="tablist">' +
        letters.map(function (L) {
          return '<button type="button" role="tab" data-l="' + esc(L) + '"' +
            (L === "全部" ? ' class="on"' : "") + ">" + esc(L) + "</button>";
        }).join("") +
        "</div></div>" +
        '<div class="browse-meta"></div>' +
        '<ul class="browse-list"></ul>' +
        '<nav class="browse-pager" aria-label="文章列表分页"></nav>';

      var input = $(".browse-filter", browser);
      var meta = $(".browse-meta", browser);
      var list = $(".browse-list", browser);
      var pager = $(".browse-pager", browser);
      var deb = null;

      input.addEventListener("input", function () {
        clearTimeout(deb);
        var v = input.value;
        deb = setTimeout(function () {
          browseState.q = v.trim();
          browseState.page = 1;
          browseMount();
        }, 120);
      });
      $$(".browse-letters button", browser).forEach(function (b) {
        b.addEventListener("click", function () {
          $$(".browse-letters button", browser).forEach(function (x) { x.classList.remove("on"); });
          b.classList.add("on");
          browseState.letter = b.dataset.l;
          browseState.page = 1;
          browseMount();
        });
      });
      pager.addEventListener("click", function (e) {
        var btn = e.target && e.target.closest ? e.target.closest("button[data-page]") : null;
        if (!btn || btn.disabled) return;
        var p = parseInt(btn.dataset.page, 10);
        if (!p || p === browseState.page) return;
        browseState.page = p;
        browseMount();
        var top = browser.getBoundingClientRect().top + window.scrollY - 76;
        window.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
      });

      browseMount = function () {
        var rows = filtered(allArts);
        var pages = Math.max(1, Math.ceil(rows.length / BROWSE_PAGE));
        if (browseState.page > pages) browseState.page = pages;
        if (browseState.page < 1) browseState.page = 1;
        var start = (browseState.page - 1) * BROWSE_PAGE;
        var view = rows.slice(start, start + BROWSE_PAGE);
        meta.textContent = (browseState.source ? browseState.source + " · " : "") +
          "共 " + rows.length.toLocaleString("zh-Hans-CN") + " 篇" +
          (pages > 1 ? " · 第 " + browseState.page + " / " + pages + " 页" : "") +
          (browseState.q ? " · 关键词「" + browseState.q + "」" : "");
        list.innerHTML = view.map(function (a) {
          return "<li><a href='" + esc(readerHref(a)) + "'>" +
            "<span class='bl-letter'>" + esc(normLetter(a)) + "</span>" +
            "<span class='bl-title'>" + hi(a.t) + "</span>" +
            (a.c ? "<span class='bl-col'>《" + esc(a.c) + "》</span>" : "") +
            (browseState.source ? "" :
              "<span class='bl-src' style='--sc:" + (SRC_COLORS[a.s] || "var(--accent)") + "'>" +
              esc(a.s) + "</span>") +
            "</a></li>";
        }).join("");
        if (rows.length === 0) {
          list.innerHTML = "<li><a style='pointer-events:none;color:var(--muted)'>" +
            "没有匹配的文章，换个关键词试试</a></li>";
        }
        pager.innerHTML = pages > 1 ? pagerHtml(browseState.page, pages) : "";
      };
      browseMount();
      setBrowseSource(browseState.source);
    }).catch(function () {
      browser.innerHTML = '<div class="read-error">索引加载失败，' +
        '可刷新重试或前往 <a class="btn" href="' + esc(repoUrl) + '">GitHub 仓库</a> 浏览目录。</div>';
    });
  }

  /* ---------- 单页阅读器：hash 路由 + raw 全文 + 悬浮目录 ---------- */
  var readerEl = $("#reader");
  var heroSection = $("#hero");
  var homeSections = $("#home-sections");
  var subscribeSection = $("#subscribe");
  var browseSection = $("#browse");
  var aboutSection = $("#about");
  var readerTools = $("#reader-tools");
  var tocToggle = $("#toc-toggle");
  var tocToggleLabel = $("#toc-toggle-label");
  var backBtn = $("#reader-back-btn");
  var mqDesktop = window.matchMedia("(min-width: 1100px)");
  var lastReadKey = "";
  var lastListHash = "#browse";
  var tocHeads = [];
  var tocItems = [];
  var tocLinks = [];
  var TOC_PAGE = 12;
  var tocState = { q: "", page: 1, active: "" };

  function homeBlocks() {
    return [heroSection, homeSections, subscribeSection, browseSection, aboutSection];
  }
  function setHomeHidden(hidden) {
    homeBlocks().forEach(function (el) { if (el) el.hidden = hidden; });
  }

  function isTocOpen() {
    return mqDesktop.matches
      ? !document.body.classList.contains("toc-collapsed")
      : document.body.classList.contains("toc-open");
  }
  function syncTocUi() {
    if (!tocToggle) return;
    var open = isTocOpen();
    tocToggle.setAttribute("aria-expanded", open ? "true" : "false");
    if (tocToggleLabel) {
      tocToggleLabel.textContent = mqDesktop.matches
        ? (open ? "收起目录" : "展开目录")
        : "目录";
    }
  }
  function setTocOpen(open) {
    if (mqDesktop.matches) {
      document.body.classList.toggle("toc-collapsed", !open);
      document.body.classList.remove("toc-open");
    } else {
      document.body.classList.toggle("toc-open", open);
    }
    syncTocUi();
  }
  function resetTocState() {
    document.body.classList.remove("toc-open", "toc-collapsed", "no-toc");
    tocHeads = [];
    tocItems = [];
    tocLinks = [];
    tocState = { q: "", page: 1, active: "" };
    window.__tocSpy = null;
  }
  if (tocToggle) {
    tocToggle.addEventListener("click", function () { setTocOpen(!isTocOpen()); });
  }
  if (mqDesktop.addEventListener) {
    mqDesktop.addEventListener("change", function () {
      document.body.classList.remove("toc-open", "toc-collapsed");
      syncTocUi();
    });
  } else if (mqDesktop.addListener) {
    mqDesktop.addListener(function () {
      document.body.classList.remove("toc-open", "toc-collapsed");
      syncTocUi();
    });
  }

  function markTocActive() {
    tocLinks.forEach(function (b) { b.classList.toggle("on", b.dataset.t === tocState.active); });
    var locate = $("#toc-locate", readerEl);
    if (locate) {
      var visible = tocLinks.some(function (b) { return b.dataset.t === tocState.active; });
      locate.hidden = !(tocState.active && !visible && !tocState.q.trim());
    }
  }
  function setTocActive(id) {
    if (!id || tocState.active === id) return;
    tocState.active = id;
    markTocActive();
    var activeBtn = tocLinks.filter(function (b) { return b.dataset.t === id; })[0];
    if (!activeBtn) return;
    var listEl = activeBtn.closest(".toc-list");
    if (listEl && listEl.scrollHeight > listEl.clientHeight + 4) {
      var target = activeBtn.offsetTop - listEl.clientHeight / 2 + activeBtn.offsetHeight / 2;
      listEl.scrollTop = Math.max(0, target);
    }
  }
  function tocSpy() {
    if (!tocHeads.length) return;
    var current = tocHeads[0].id;
    for (var i = 0; i < tocHeads.length; i++) {
      if (tocHeads[i].getBoundingClientRect().top <= 120) current = tocHeads[i].id;
      else break;
    }
    var doc = document.documentElement;
    if (window.innerHeight + window.scrollY >= doc.scrollHeight - 4) {
      current = tocHeads[tocHeads.length - 1].id;
    }
    if (current !== tocSpy.last) {
      tocSpy.last = current;
      setTocActive(current);
    }
  }

  function tocFiltered() {
    var q = tocState.q.trim().toLowerCase();
    if (!q) return tocItems;
    return tocItems.filter(function (it) {
      return it.text.toLowerCase().indexOf(q) >= 0;
    });
  }

  function renderToc() {
    var tocList = $("#toc-list", readerEl);
    if (!tocList) return;
    var rows = tocFiltered();
    var pages = Math.max(1, Math.ceil(rows.length / TOC_PAGE));
    if (tocState.page > pages) tocState.page = pages;
    if (tocState.page < 1) tocState.page = 1;
    var start = (tocState.page - 1) * TOC_PAGE;
    var view = rows.slice(start, start + TOC_PAGE);
    tocList.innerHTML = view.length
      ? view.map(function (it) {
          return '<button type="button" class="toc-link' + (it.h3 ? " toc-h3" : "") +
            '" data-t="' + it.id + '">' + esc(it.text) + "</button>";
        }).join("")
      : '<div class="toc-empty">没有匹配的章节</div>';
    tocLinks = $$(".toc-link", tocList);
    tocLinks.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = document.getElementById(btn.dataset.t);
        if (!target) return;
        if (!mqDesktop.matches) setTocOpen(false);
        var y = target.getBoundingClientRect().top + window.scrollY - 78;
        window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
        tocState.active = btn.dataset.t;
        markTocActive();
      });
    });
    var countEl = $("#toc-count", readerEl);
    if (countEl) {
      countEl.textContent = tocState.q.trim()
        ? "命中 " + rows.length + " / " + tocItems.length
        : "共 " + tocItems.length + " 节";
    }
    var pager = $("#toc-pager", readerEl);
    if (pager) pager.hidden = pages <= 1;
    var info = $("#toc-page-info", readerEl);
    if (info) info.textContent = tocState.page + " / " + pages;
    var prev = $("#toc-prev", readerEl);
    if (prev) prev.disabled = tocState.page <= 1;
    var next = $("#toc-next", readerEl);
    if (next) next.disabled = tocState.page >= pages;
    markTocActive();
  }

  /* 正文里的章节标题行（源站多为纯文本段落，没有 Markdown 标题） */
  var CHAP_LINE_RE = /^(?:第\s*[0-9零一二三四五六七八九十百千万两]+\s*[章节回卷]|番外(?:\s*[0-9一二三四五六七八九十]+)?(?:\s*[：:、]|\s|$)|尾声|后记|序章|楔子)/;
  function isChapterLine(text) {
    var s = (text || "").trim();
    if (!s || s.length > 36) return false;
    if (!CHAP_LINE_RE.test(s)) return false;
    return !/[。，；,;]$/.test(s);
  }

  function buildToc() {
    var contentEl = $("#reader-content", readerEl);
    if (!contentEl) return;
    tocHeads = [];
    tocItems = [];
    tocLinks = [];
    tocState = { q: "", page: 1, active: "" };
    var filterEl = $("#toc-filter", readerEl);
    if (filterEl) filterEl.value = "";
    var blocks = $$("h2, h3, p", contentEl);
    var n = 0;
    blocks.forEach(function (el) {
      var text = (el.textContent || "").trim();
      if (!text) return;
      var isHead = el.tagName === "H2" || el.tagName === "H3";
      var isChap = el.tagName === "P" && isChapterLine(text);
      if (!isHead && !isChap) return;
      n += 1;
      var id = "sec-" + n;
      el.id = id;
      if (isChap) el.classList.add("chapter-title");
      tocHeads.push(el);
      tocItems.push({ id: id, text: text, h3: el.tagName === "H3" });
    });
    if (tocHeads.length < 2) {
      document.body.classList.add("no-toc");
      window.__tocSpy = null;
      return;
    }
    document.body.classList.remove("no-toc");
    renderToc();
    tocSpy.last = "";
    window.__tocSpy = tocSpy;
    syncTocUi();
    tocSpy();
  }

  function updateReadStats(contentEl) {
    var meta = $("#reader-meta", readerEl);
    if (!meta) return;
    var n = (contentEl.textContent || "").replace(/\s+/g, "").length;
    if (!n) return;
    var old = $(".read-stats", meta);
    if (old) old.parentNode.removeChild(old);
    var span = document.createElement("span");
    span.className = "read-stats";
    span.textContent = "约 " + n.toLocaleString("zh-Hans-CN") + " 字 · 阅读约 " +
      Math.max(1, Math.round(n / 450)) + " 分钟";
    meta.appendChild(span);
  }

  function showHome() {
    document.body.classList.remove("reading");
    resetTocState();
    if (readerEl) { readerEl.hidden = true; readerEl.innerHTML = ""; }
    if (readerTools) readerTools.hidden = true;
    setHomeHidden(false);
    document.title = "知乎盐选文章收藏";
  }

  function renderReader(path) {
    if (!readerEl) return;
    lastReadKey = path;
    document.body.classList.add("reading");
    resetTocState();
    document.body.classList.add("no-toc");
    setHomeHidden(true);
    readerEl.hidden = false;
    if (readerTools) {
      readerTools.hidden = false;
      if (backBtn) backBtn.setAttribute("href", lastListHash);
    }

    var encoded = encodePath(path);
    var m = rawBase.match(/raw\.githubusercontent\.com\/([^/]+)\/([^/]+)\/([^/]+)\//);
    var owner = m ? m[1] : "", repo = m ? m[2] : "", branch = m ? m[3] : "main";
    var urls = [
      rawBase + encoded,
      "https://cdn.jsdelivr.net/gh/" + owner + "/" + repo + "@" + branch + "/" + encoded
    ];
    var blobUrl = "https://github.com/" + owner + "/" + repo + "/blob/" + branch + "/" + encoded;

    readerEl.innerHTML =
      '<div class="read-layout">' +
      '  <article class="read-page">' +
      '    <header class="read-head">' +
      '      <a class="reader-back" href="' + esc(lastListHash) + '">← 返回文章列表</a>' +
      '      <div class="read-src" id="reader-src"></div>' +
      '      <h1 id="reader-title">正在加载…</h1>' +
      '      <div class="read-meta" id="reader-meta"></div>' +
      '    </header>' +
      '    <div class="read-rule" aria-hidden="true">✦</div>' +
      '    <div class="content" id="reader-content">' +
      '      <div class="read-loading"><span class="spinner"></span>正在从 GitHub 拉取全文…</div>' +
      '    </div>' +
      '    <footer class="reader-foot" id="reader-foot" hidden>' +
      '      <a class="reader-foot-btn" href="' + esc(lastListHash) + '">← 返回文章列表</a>' +
      '      <a class="reader-foot-btn ghost" href="' + esc(blobUrl) + '" target="_blank" rel="noopener">在 GitHub 查看原文 ↗</a>' +
      '    </footer>' +
      '  </article>' +
      '  <aside class="reader-toc" id="reader-toc" aria-label="本文目录">' +
      '    <div class="toc-head"><span>本文目录</span><span class="toc-count" id="toc-count"></span>' +
      '      <button type="button" class="toc-close" id="toc-close" aria-label="关闭目录">✕</button></div>' +
      '    <div class="toc-search"><input type="search" id="toc-filter" placeholder="搜索章节标题…" autocomplete="off" aria-label="搜索章节标题"></div>' +
      '    <nav class="toc-list" id="toc-list"></nav>' +
      '    <div class="toc-foot">' +
      '      <button type="button" class="toc-locate" id="toc-locate" hidden>回到当前章节</button>' +
      '      <div class="toc-pager" id="toc-pager" hidden>' +
      '        <button type="button" class="toc-page-btn" id="toc-prev" aria-label="上一页">‹</button>' +
      '        <span class="toc-page-info" id="toc-page-info">1 / 1</span>' +
      '        <button type="button" class="toc-page-btn" id="toc-next" aria-label="下一页">›</button>' +
      '      </div>' +
      '    </div>' +
      '  </aside>' +
      '</div>' +
      '<div class="toc-backdrop" id="toc-backdrop"></div>';
    window.scrollTo(0, 0);

    var tocClose = $("#toc-close", readerEl);
    if (tocClose) tocClose.addEventListener("click", function () { setTocOpen(false); });
    var tocBackdrop = $("#toc-backdrop", readerEl);
    if (tocBackdrop) tocBackdrop.addEventListener("click", function () { setTocOpen(false); });
    var tocFilter = $("#toc-filter", readerEl);
    if (tocFilter) tocFilter.addEventListener("input", function () {
      tocState.q = tocFilter.value;
      tocState.page = 1;
      renderToc();
    });
    var tocPrev = $("#toc-prev", readerEl);
    if (tocPrev) tocPrev.addEventListener("click", function () {
      if (tocState.page > 1) { tocState.page--; renderToc(); }
    });
    var tocNext = $("#toc-next", readerEl);
    if (tocNext) tocNext.addEventListener("click", function () {
      var pages = Math.max(1, Math.ceil(tocFiltered().length / TOC_PAGE));
      if (tocState.page < pages) { tocState.page++; renderToc(); }
    });
    var tocLocate = $("#toc-locate", readerEl);
    if (tocLocate) tocLocate.addEventListener("click", function () {
      var idx = -1;
      tocItems.forEach(function (it, i) { if (it.id === tocState.active) idx = i; });
      if (idx < 0) return;
      tocState.q = "";
      if (tocFilter) tocFilter.value = "";
      tocState.page = Math.floor(idx / TOC_PAGE) + 1;
      renderToc();
    });
    syncTocUi();

    loadIndex().then(function (data) {
      if (lastReadKey !== path) return;
      var a = (data.articles || []).find(function (x) { return x.p === path; });
      if (a) {
        var srcEl = $("#reader-src", readerEl);
        srcEl.textContent = a.s;
        srcEl.style.setProperty("--sc", SRC_COLORS[a.s] || "var(--accent)");
        $("#reader-title", readerEl).textContent = a.t;
        var metaEl = $("#reader-meta", readerEl);
        if (metaEl) {
          metaEl.insertAdjacentHTML("afterbegin",
            (a.c ? "<span>专栏《" + esc(a.c) + "》</span><span class='sep'>·</span>" : "") +
            (a.u ? '<a href="' + esc(a.u) + '" target="_blank" rel="noopener">阅读原文 ↗</a><span class="sep">·</span>' : "") +
            '<a href="' + esc(blobUrl) + '" target="_blank" rel="noopener">在 GitHub 查看</a>');
        }
        document.title = a.t + " · 知乎盐选文章收藏";
      }
    }).catch(function () {});

    var contentEl = $("#reader-content", readerEl);
    function fail(first) {
      if (lastReadKey !== path || !contentEl) return;
      contentEl.innerHTML = (first ? "全文拉取失败（两条线路均未成功）。" : "") +
        '<div class="read-error">' +
        '<button type="button" id="read-retry">重试</button>' +
        '<a class="btn" href="' + esc(blobUrl) + '" target="_blank" rel="noopener">在 GitHub 查看</a></div>';
      var rb = $("#read-retry", contentEl);
      if (rb) rb.addEventListener("click", function () { loadMd(0); });
    }
    function loadMd(i) {
      if (i >= urls.length) { fail(true); return; }
      if (contentEl) contentEl.innerHTML =
        '<div class="read-loading"><span class="spinner"></span>正在从 GitHub 拉取全文…</div>';
      fetch(urls[i], { mode: "cors" }).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.text();
      }).then(function (text) {
        if (lastReadKey !== path || !contentEl) return;
        text = text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, "");
        text = text.replace(/<(?=[a-zA-Z!/])/g, "&lt;");
        contentEl.innerHTML = window.marked ? window.marked.parse(text) : "<p>" + esc(text) + "</p>";
        $$("a[href^='http']", contentEl).forEach(function (a) {
          if (!a.target) { a.target = "_blank"; a.rel = "noopener"; }
        });
        var foot = $("#reader-foot", readerEl);
        if (foot) foot.hidden = false;
        buildToc();
        updateReadStats(contentEl);
        onScroll();
      }).catch(function () { loadMd(i + 1); });
    }
    loadMd(0);
  }

  function route() {
    var hash = decodeURIComponent(location.hash || "");
    closeDrawer();
    if (hash.indexOf("#/read/") === 0) {
      var path = hash.slice(7);
      if (path) { renderReader(path); return; }
    }
    if (hash === "#browse" || hash.indexOf("#/source/") === 0) lastListHash = hash;
    if (hash.indexOf("#/source/") === 0) {
      var source = hash.slice(9);
      showHome();
      setBrowseSource(source);
      var b = $("#browse");
      if (b) window.setTimeout(function () { b.scrollIntoView({ behavior: "smooth" }); }, 60);
      return;
    }
    showHome();
    if (hash === "#browse" || hash === "#subscribe" || hash === "#search" || hash === "#") {
      setBrowseSource("");
      return;
    }
    setBrowseSource("");
    document.title = "知乎盐选文章收藏";
  }
  window.addEventListener("hashchange", route);
  route();
})();
