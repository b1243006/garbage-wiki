// 垃圾分類小百科：所有頁面共用這一支程式。
// 內容一律從 data/*.json 讀進來再畫出頁面；新增內容改 JSON，不要在這裡寫死物品。
// 每一頁的 <body data-page="..."> 決定要跑最下面 PAGES 裡的哪個函式。
// 每個區塊都帶 data-block="…"，名稱和順序要和 data/meta.json 的 pages 一致（AGENTS.md 第 6 節）。

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const OMIT = "……"; // 引句中間省略的記號

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function param(name) {
  return new URLSearchParams(location.search).get(name);
}
async function getJSON(path) {
  const r = await fetch(path, { cache: "no-cache" }); // 每次都跟伺服器確認，資料更新後不會看到舊的
  if (!r.ok) throw new Error(`讀不到 ${path}`);
  return r.json();
}

async function loadData() {
  const [meta, items, scenes, sources] = await Promise.all(["meta", "items", "scenes", "sources"].map((n) => getJSON(`data/${n}.json`)));
  const d = { meta, items, scenes: [...scenes].sort((a, b) => a.level - b.level), sources };
  d.bin = Object.fromEntries(meta.bins.map((b) => [b.id, b]));
  d.cat = Object.fromEntries(meta.categories.map((c) => [c.id, c]));
  d.item = Object.fromEntries(items.map((i) => [i.id, i]));
  d.source = Object.fromEntries(sources.map((s) => [s.id, s]));
  return d;
}

// ---------- 小元件 ----------
function binTag(d, id, withWhere = false) {
  const b = d.bin[id];
  if (!b) return esc(id);
  const where = withWhere ? `<span class="bin-where">${esc(b.where)}</span>` : "";
  return `<span><a class="bin" style="--c:${b.color}" href="bin.html?id=${esc(b.id)}">${esc(b.name)}</a>${where}</span>`;
}
function binMark(d, id) {
  const b = d.bin[id];
  return `<span class="bin" style="--c:${b.color}">${esc(b.name)}</span>`;
}
function itemBins(it) {
  return [...new Set(it.parts.map((p) => p.bin))];
}
function docLink(d, id) {
  const s = d.source[id];
  return `<a href="sources.html#${esc(id)}" title="${esc(s ? s.title : id)}">${esc(id)}</a>`;
}
function scenesOf(d, itemId) {
  return d.scenes.filter((s) => s.items.includes(itemId));
}
function setTitle(text) {
  document.title = text ? `${text}｜垃圾分類小百科` : "垃圾分類小百科";
}
// 引句是不是逐字出現在摘要裡（和 tools/check.py 的 quote_in 同一套規則）
function quoteIn(summary, quote) {
  let pos = 0;
  for (const seg of quote.split(OMIT)) {
    const k = summary.indexOf(seg, pos);
    if (!seg || k < 0) return false;
    pos = k + seg.length;
  }
  return true;
}
function quoteList(d, part) {
  const li = part.quotes
    .map((q) => {
      const from = part.docs.find((id) => d.source[id] && quoteIn(d.source[id].summary, q));
      return `<li><q>${esc(q)}</q><span class="from">${from ? docLink(d, from) : ""}</span></li>`;
    })
    .join("");
  return `<ul class="quotes">${li}</ul>`;
}
function pager(prev, up, next) {
  const cell = (x, cls, label) =>
    x ? `<a class="${cls}" href="${esc(x.href)}"><span class="small muted">${label}</span><b>${esc(x.text)}</b></a>` : `<span class="${cls} none"></span>`;
  return `${cell(prev, "prev", "← 上一個")}
    <a class="up" href="${esc(up.href)}">${esc(up.text)}</a>
    ${cell(next, "next", "下一個 →")}`;
}
// 只有一個部分的物品直接叫名稱；要拆開丟的才講「某物品的某部分」
function partLabel(it, p) {
  return it.parts.length === 1 ? `「${it.name}」` : `「${it.name}」的「${p.part}」`;
}

// 網址帶 #錨點 時，內容是資料載入後才畫出來的，瀏覽器不會自己捲過去，要這裡處理
function jumpToHash() {
  $$(".target").forEach((e) => e.classList.remove("target"));
  const el = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (!el) return;
  try {
    el.scrollIntoView({ behavior: "instant", block: "start" });
  } catch (e) {
    el.scrollIntoView();
  }
  el.classList.add("target");
}
window.addEventListener("hashchange", jumpToHash);

// ---------- 把 Markdown 排版顯示（只支援 AGENTS.md、CHANGELOG.md 用到的寫法） ----------
function mdInline(text) {
  return esc(text)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[\s（(：])(https?:\/\/[^\s<）)]+)/g, '$1<a href="$2">$2</a>');
}
function renderMarkdown(md) {
  const lines = md.replace(/\r/g, "").split("\n");
  const out = [];
  let i = 0;
  const isItem = (l) => /^\s*(- |\d+\. )/.test(l);
  const isOrdered = (l) => /^\s*\d+\. /.test(l);
  const indent = (l) => l.match(/^\s*/)[0].length;
  const cells = (row) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => mdInline(c.trim()));

  function list(level) {
    const ordered = isOrdered(lines[i]);
    const items = [];
    while (i < lines.length && isItem(lines[i]) && indent(lines[i]) >= level) {
      if (indent(lines[i]) > level && items.length) {
        items[items.length - 1] += list(indent(lines[i])); // 縮排比較深的是上一項的子清單
        continue;
      }
      if (isOrdered(lines[i]) !== ordered) break;
      let text = lines[i].replace(/^\s*(- |\d+\. )/, "");
      const box = text.startsWith("[ ] ");
      if (box) text = text.slice(4);
      items.push((box ? '<span class="box"></span>' : "") + mdInline(text));
      i++;
    }
    const tag = ordered ? "ol" : "ul";
    return `<${tag}>${items.map((x) => `<li>${x}</li>`).join("")}</${tag}>`;
  }

  while (i < lines.length) {
    const l = lines[i];
    if (l.startsWith("```")) {
      const code = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) code.push(lines[i++]);
      i++;
      out.push(`<pre>${esc(code.join("\n"))}</pre>`);
    } else if (/^---\s*$/.test(l)) {
      i++; // 分隔線不畫，章節標題自己有上邊線
    } else if (/^#{1,3}\s/.test(l)) {
      const n = l.match(/^#+/)[0].length + 2; // # → h3，## → h4，### → h5（頁面本身已經有 h1、h2）
      out.push(`<h${n}>${mdInline(l.replace(/^#+\s+/, ""))}</h${n}>`);
      i++;
    } else if (/^>\s?/.test(l)) {
      const q = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) q.push(mdInline(lines[i++].replace(/^>\s?/, "")));
      out.push(`<blockquote>${q.join("<br>")}</blockquote>`);
    } else if (l.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].startsWith("|")) rows.push(lines[i++]);
      const head = cells(rows[0]).map((c) => `<th>${c}</th>`).join("");
      const body = rows.slice(2).map((r) => `<tr>${cells(r).map((c) => `<td>${c}</td>`).join("")}</tr>`).join("");
      out.push(`<div class="scroll"><table class="plain"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`);
    } else if (isItem(l)) {
      out.push(list(indent(l)));
    } else if (!l.trim()) {
      i++;
    } else {
      const p = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,3}\s|>|\||```|---\s*$)/.test(lines[i]) && !isItem(lines[i])) p.push(mdInline(lines[i++]));
      out.push(`<p>${p.join("<br>")}</p>`);
    }
  }
  return out.join("\n");
}
// 讀專案裡的 .md 原始檔。GitHub Pages 會把 .md 轉成網頁，所以線上先讀 GitHub 的原始檔，本機讀同一個資料夾的
async function loadText(d, name) {
  const raw = d.meta.site.repo.replace("https://github.com/", "https://raw.githubusercontent.com/") + "/main/" + name;
  for (const url of location.hostname.endsWith("github.io") ? [raw, name] : [name, raw]) {
    try {
      const r = await fetch(url, { cache: "no-cache" });
      if (r.ok) return await r.text();
    } catch (e) { /* 換下一個網址 */ }
  }
  return null;
}

function frame(d, page) {
  const nav = d.meta.pages
    .filter((p) => p.nav)
    .map((p) => `<a href="${esc(p.file)}"${p.id === page ? ' class="on" aria-current="page"' : ""}>${esc(p.nav)}</a>`)
    .join("");
  $("#site-header").innerHTML = `
    <div class="inner">
      <a class="brand" href="index.html"><b>${esc(d.meta.site.name)}</b><span>${esc(d.meta.site.tagline)}</span></a>
      <nav class="site-nav" aria-label="主選單">${nav}</nav>
    </div>`;
  $("#site-footer").innerHTML = `
    <div class="inner">
      資料整理自環境部、全國法規資料庫與各縣市清潔隊的公開資料，詳見<a href="sources.html">依據資料</a>；
      各縣市細節可能不同，實際以所在地清潔隊公告為準。<br>
      本站內容依 <a href="about.html">AGENTS.md 的規則</a>維護。原始碼：<a href="${esc(d.meta.site.repo)}">GitHub</a>
    </div>
    <a class="totop" href="#top">↑ 回到頂端</a>`;
  document.body.id = "top";
  const top = $(".totop");
  const toggle = () => top.classList.toggle("show", window.scrollY > 500);
  window.addEventListener("scroll", toggle, { passive: true });
  toggle();
}

// ---------- 首頁 ----------
function pageIndex(d) {
  setTitle("");
  const filters = [`<button type="button" data-bin="" class="on">全部</button>`]
    .concat(d.meta.bins.map((b) => `<button type="button" data-bin="${b.id}">${binMark(d, b.id)}</button>`))
    .join("");
  const cats = d.meta.categories.map((c) => `<a href="#cat-${c.id}">${esc(c.name)}</a>`).join("");
  const scenes = d.scenes
    .map(
      (s) => `<a class="scene-card" href="scene.html?id=${esc(s.id)}">
        <span class="lv">第 ${s.level} 關・車停 ${s.seconds} 秒</span>
        <b>${esc(s.name)}</b><span class="small muted">${s.items.length} 樣物品</span></a>`
    )
    .join("");
  const ask = d.bin.local ? esc(d.bin.local.handover) : "";

  $("#app").innerHTML = `
    <section data-block="index-intro">
      <h1>這個要丟哪裡？</h1>
      <p class="lead">一樣東西常常要拆成好幾部分，各自丟到不同地方。輸入名稱或常見叫法，看每個部分丟哪裡、怎麼處理，以及根據哪份資料。</p>
    </section>
    <section data-block="index-search" class="search">
      <input id="q" type="search" placeholder="例如：珍奶、電池、發票、床墊" autocomplete="off" aria-label="搜尋物品">
      <div class="filters" id="filters" aria-label="依去處篩選">${filters}</div>
      <div class="chips" aria-label="跳到分類">${cats}</div>
      <div class="count" id="count" aria-live="polite"></div>
    </section>
    <section data-block="index-list" id="list"></section>
    <section data-block="index-scenes" class="section" id="scenes">
      <h2>依情境練習</h2>
      <p class="muted small tight">每個情境是一組常一起出現的垃圾，也是期末遊戲的關卡。看完可以到<a href="quiz.html">小測驗</a>考考自己。</p>
      <div class="scenes">${scenes}</div>
    </section>`;

  const q = $("#q");
  let bin = d.bin[param("bin")] ? param("bin") : "";
  q.value = param("q") || "";
  const norm = (s) => s.toLowerCase().replace(/\s+/g, "");

  function draw() {
    const key = norm(q.value);
    const hits = d.items.filter((it) => {
      const text = norm([it.name, ...it.aliases, ...it.parts.map((p) => p.part)].join("|"));
      return (!key || text.includes(key)) && (!bin || itemBins(it).includes(bin));
    });
    $("#count").textContent = `共 ${hits.length} 樣`;
    $$("#filters button").forEach((b) => b.classList.toggle("on", b.dataset.bin === bin));
    if (!hits.length) {
      $("#list").innerHTML = `<div class="panel empty">
        <p>找不到「${esc(q.value)}」。這個網站只收錄<a href="sources.html">依據資料</a>有寫到的物品，資料沒寫的不會自己補。</p>
        <p>${ask}</p></div>`;
      return;
    }
    $("#list").innerHTML = d.meta.categories
      .map((c) => {
        const group = hits.filter((it) => it.category === c.id);
        if (!group.length) return "";
        const cards = group
          .map(
            (it) => `<a class="card" href="item.html?id=${esc(it.id)}">
              <b>${esc(it.name)}</b>
              <div class="alias">${esc(it.aliases.join("、")) || "&nbsp;"}</div>
              <div class="tag-row">${itemBins(it).map((x) => binMark(d, x)).join("")}</div></a>`
          )
          .join("");
        return `<section class="cat" id="cat-${c.id}"><h2>${esc(c.name)}<span class="n">${group.length}</span></h2><div class="grid">${cards}</div></section>`;
      })
      .join("");
  }
  // 讀者搜尋或篩選之後才把條件記進網址（方便分享、重新整理）；一載入就改網址會把 #錨點 弄掉
  function remember() {
    const url = new URLSearchParams();
    if (q.value.trim()) url.set("q", q.value.trim());
    if (bin) url.set("bin", bin);
    history.replaceState(null, "", url.toString() ? `?${url}` : location.pathname);
  }
  q.addEventListener("input", () => {
    draw();
    remember();
  });
  $("#filters").addEventListener("click", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    bin = btn.dataset.bin;
    draw();
    remember();
  });
  draw();
  jumpToHash();
}

// ---------- 物品頁 ----------
function pageItem(d) {
  const it = d.item[param("id")];
  const main = $("#app");
  if (!it) {
    setTitle("找不到這樣物品");
    main.innerHTML = `<h1>找不到這樣物品</h1><p class="lead">網址裡的 id 不對，或這樣物品還沒收錄。</p>
      <p><a class="btn" href="index.html">← 回物品列表</a></p>`;
    return;
  }
  setTitle(it.name);
  const rows = it.parts
    .map(
      (p) => `<tr>
        <td class="part">${esc(p.part)}</td>
        <td class="bin-cell">${binTag(d, p.bin, true)}</td>
        <td>${esc(p.how)}</td>
        <td class="docs">${p.docs.map((x) => docLink(d, x)).join("、")}</td></tr>`
    )
    .join("");
  const evidence = it.parts
    .map((p) => `<div class="ev"><h3>${esc(p.part)}<span class="arrow">→</span>${binMark(d, p.bin)}</h3>${quoteList(d, p)}</div>`)
    .join("");
  const docIds = [...new Set(it.parts.flatMap((p) => p.docs))];
  const docs = docIds
    .map((id) => {
      const s = d.source[id];
      return `<li><a href="sources.html#${esc(id)}">${esc(id)}　${esc(s.title)}</a>
        <div class="small muted">${esc(s.org)}・原始資料：<a href="${esc(s.links[0].url)}">${esc(s.links[0].name)}</a></div></li>`;
    })
    .join("");
  const inScenes = scenesOf(d, it.id)
    .map((s) => `<li><a href="scene.html?id=${esc(s.id)}">第 ${s.level} 關　${esc(s.name)}</a></li>`)
    .join("");
  const same = d.items
    .filter((x) => x.category === it.category && x.id !== it.id)
    .map((x) => `<a href="item.html?id=${esc(x.id)}">${esc(x.name)}</a>`)
    .join("、");
  const local = it.local_note ? `<div class="note local"><h3>各地可能不同、要特別注意</h3><p>${esc(it.local_note)}</p></div>` : "";
  const i = d.items.indexOf(it);
  const link = (x) => x && { href: `item.html?id=${x.id}`, text: x.name };

  main.innerHTML = `
    <nav class="crumb" data-block="item-crumb" aria-label="目前位置"><a href="index.html">物品</a> ／ <a href="index.html#cat-${esc(it.category)}">${esc(d.cat[it.category].name)}</a></nav>
    <header data-block="item-title">
      <h1>${esc(it.name)}</h1>
      ${it.aliases.length ? `<p class="lead">也叫：${esc(it.aliases.join("、"))}</p>` : ""}
    </header>
    <section class="section" data-block="item-how">
      <h2>怎麼丟${it.parts.length > 1 ? `（拆成 ${it.parts.length} 個部分）` : ""}</h2>
      <table class="how">
        <thead><tr><th>部分</th><th>丟哪裡</th><th>怎麼處理</th><th>依據</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </section>
    <section class="section notes" data-block="item-notes">
      <div class="note say"><h3>清潔隊大哥說</h3><p>${esc(it.brother)}</p></div>
      <div class="note miss"><h3>別這樣丟</h3><p>${esc(it.mistake)}</p></div>
      ${local}
    </section>
    <section class="section" data-block="item-evidence">
      <h2>資料原文</h2>
      <p class="muted small tight">上面每一個部分的丟法，都對得到下面這幾句從依據資料照抄的原文。</p>
      <div class="panel evidence">${evidence}</div>
      <ul class="plain doclist">${docs}</ul>
    </section>
    <section class="section two" data-block="item-related">
      <div class="panel"><h2>出現在這些情境</h2>
        ${inScenes ? `<ul class="plain">${inScenes}</ul>` : `<p class="muted">沒有放在任何情境裡。</p>`}</div>
      <div class="panel"><h2>同類的其他物品</h2><p class="tight">${same || '<span class="muted">目前沒有。</span>'}</p>
        <p class="small muted">最後更新：${esc(it.updated)}・物品代碼 <code>${esc(it.id)}</code></p></div>
    </section>
    <nav class="pager" data-block="item-pager" aria-label="換頁">${pager(link(d.items[i - 1]), { href: "index.html", text: "回物品列表" }, link(d.items[i + 1]))}</nav>`;
}

// ---------- 去處頁 ----------
function pageBin(d) {
  const main = $("#app");
  const partsOf = (id) => d.items.flatMap((it) => it.parts.filter((p) => p.bin === id).map((p) => ({ it, p })));
  const b = d.bin[param("id")];
  if (!b) {
    setTitle("去處");
    const cards = d.meta.bins
      .map((x) => {
        const n = partsOf(x.id).length;
        return `<a class="bin-card" style="--c:${x.color}" href="bin.html?id=${esc(x.id)}">
          <b>${esc(x.name)}</b><span class="where">${esc(x.where)}</span>
          <p>${esc(x.desc)}</p><span class="small muted">${n} 個部分丟這裡</span></a>`;
      })
      .join("");
    main.innerHTML = `
      <section data-block="bins-intro">
        <h1>丟哪裡：${d.meta.bins.length} 種去處</h1>
        <p class="lead">網站上每一個部分的去處，都是下面 ${d.meta.bins.length} 種之一。點進去可以看這個去處怎麼交、有哪些東西丟這裡。</p>
      </section>
      <section class="section bins" data-block="bins-list">${cards}</section>`;
    return;
  }
  setTitle(b.name);
  const list = partsOf(b.id);
  const rows = list
    .map(
      ({ it, p }) => `<tr>
        <td class="part"><a href="item.html?id=${esc(it.id)}">${esc(it.name)}</a></td>
        <td>${p.part === it.name ? '<span class="muted">整個</span>' : esc(p.part)}</td>
        <td>${esc(p.how)}</td></tr>`
    )
    .join("");
  const i = d.meta.bins.indexOf(b);
  const link = (x) => x && { href: `bin.html?id=${x.id}`, text: x.name };
  main.innerHTML = `
    <nav class="crumb" data-block="bin-crumb" aria-label="目前位置"><a href="bin.html">去處</a> ／ ${esc(b.name)}</nav>
    <header data-block="bin-title">
      <h1><span class="bin big" style="--c:${b.color}">${esc(b.name)}</span></h1>
      <p class="lead">${esc(b.desc)}</p>
    </header>
    <section class="section" data-block="bin-handover">
      <div class="note" style="--c:${b.color}"><h3>怎麼交出去</h3><p>${esc(b.handover)}</p>
        ${b.docs.length ? `<p class="small muted">依據：${b.docs.map((x) => docLink(d, x)).join("、")}</p>` : ""}</div>
    </section>
    <section class="section" data-block="bin-parts">
      <h2>哪些東西丟這裡（${list.length} 個部分）</h2>
      <table class="how three">
        <thead><tr><th>物品</th><th>部分</th><th>怎麼處理</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </section>
    <nav class="pager" data-block="bin-pager" aria-label="換頁">${pager(link(d.meta.bins[i - 1]), { href: "bin.html", text: "全部去處" }, link(d.meta.bins[i + 1]))}</nav>`;
}

// ---------- 情境頁 ----------
function pageScene(d) {
  const main = $("#app");
  const sc = d.scenes.find((s) => s.id === param("id"));
  if (!sc) {
    setTitle("情境");
    const cards = d.scenes
      .map(
        (s) => `<a class="scene-card wide" href="scene.html?id=${esc(s.id)}">
          <span class="lv">第 ${s.level} 關・車停 ${s.seconds} 秒・${s.items.length} 樣物品</span>
          <b>${esc(s.name)}</b><p>${esc(s.desc)}</p></a>`
      )
      .join("");
    main.innerHTML = `
      <section data-block="scenes-intro">
        <h1>依情境練習</h1>
        <p class="lead">每個情境是一組常一起出現的垃圾。關卡越後面，垃圾車停的時間越短。這些情境同時是遊戲「清潔隊大哥的分類挑戰」的關卡，可以先<a href="${esc(d.meta.site.game)}">試玩 3D 雛形</a>。</p>
      </section>
      <section class="section scene-list" data-block="scenes-list">${cards}</section>`;
    return;
  }
  setTitle(sc.name);
  const rows = sc.items
    .map((id) => d.item[id])
    .map(
      (it) => `<tr>
        <td class="part"><a href="item.html?id=${esc(it.id)}">${esc(it.name)}</a></td>
        <td colspan="3">${it.parts
          .map((p) => `<div class="scene-part">${binMark(d, p.bin)}<span>${p.part === it.name ? "" : `${esc(p.part)}：`}${esc(p.how)}</span></div>`)
          .join("")}</td></tr>`
    )
    .join("");
  const i = d.scenes.indexOf(sc);
  const link = (x) => x && { href: `scene.html?id=${x.id}`, text: `第 ${x.level} 關 ${x.name}` };
  main.innerHTML = `
    <nav class="crumb" data-block="scene-crumb" aria-label="目前位置"><a href="scene.html">情境</a> ／ 第 ${sc.level} 關</nav>
    <header data-block="scene-title">
      <h1>${esc(sc.name)}</h1>
      <p class="lead">${esc(sc.desc)}</p>
      <p class="small muted">遊戲裡垃圾車停 ${sc.seconds} 秒・共 ${sc.items.length} 樣物品　<a href="quiz.html?scene=${esc(sc.id)}">用這個情境做小測驗 →</a></p>
    </header>
    <section class="section" data-block="scene-items">
      <table class="how"><thead><tr><th>物品</th><th colspan="3">每個部分丟哪裡</th></tr></thead><tbody>${rows}</tbody></table>
    </section>
    <nav class="pager" data-block="scene-pager" aria-label="換頁">${pager(link(d.scenes[i - 1]), { href: "scene.html", text: "全部情境" }, link(d.scenes[i + 1]))}</nav>`;
}

// ---------- 小測驗 ----------
function pageQuiz(d) {
  setTitle("小測驗");
  const SIZE = 10;
  // 網址帶 ?seed=數字 時出題順序固定，方便檢查頁面；平常是隨機的
  let seed = Number(param("seed")) || 0;
  const rand = () => {
    if (!seed) return Math.random();
    seed = (seed * 1103515245 + 12345) % 2147483648;
    return seed / 2147483648;
  };
  const scope = d.scenes.find((s) => s.id === param("scene"));
  const options = [`<option value="">全部物品</option>`]
    .concat(d.scenes.map((s) => `<option value="${esc(s.id)}"${scope && scope.id === s.id ? " selected" : ""}>第 ${s.level} 關　${esc(s.name)}</option>`))
    .join("");

  $("#app").innerHTML = `
    <section data-block="quiz-intro">
      <h1>小測驗</h1>
      <p class="lead">題目直接從物品資料抽出來，每題問一個部分要丟哪裡。答完會顯示做法和資料原文。</p>
      <div class="quiz-set">
        <label for="quiz-scope">出題範圍</label>
        <select id="quiz-scope">${options}</select>
        <button type="button" class="btn ghost" id="quiz-new">重新出題</button>
      </div>
    </section>
    <section class="section" data-block="quiz-card"><div class="panel quiz" id="quiz"></div></section>
    <section class="section" data-block="quiz-result" id="quiz-result" hidden></section>`;

  let questions = [];
  let answers = [];

  function start() {
    const sc = d.scenes.find((s) => s.id === $("#quiz-scope").value);
    const pool = (sc ? sc.items.map((id) => d.item[id]) : d.items).flatMap((it) => it.parts.map((p) => ({ it, p })));
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    questions = pool.slice(0, SIZE);
    answers = [];
    $("#quiz-result").hidden = true;
    $("#quiz-result").innerHTML = "";
    $("#quiz").hidden = false;
    ask();
  }

  function ask() {
    const n = answers.length;
    const { it, p } = questions[n];
    const buttons = d.meta.bins
      .map((b) => `<button type="button" data-bin="${b.id}">${binMark(d, b.id)}<span class="small muted">${esc(b.where)}</span></button>`)
      .join("");
    $("#quiz").innerHTML = `
      <p class="quiz-step">第 ${n + 1} 題／共 ${questions.length} 題</p>
      <h2 class="quiz-q">${esc(partLabel(it, p))}要丟哪裡？</h2>
      <div class="quiz-options" id="quiz-options">${buttons}</div>
      <div class="quiz-feedback" id="quiz-feedback" aria-live="polite"></div>`;
  }

  function answer(bin) {
    const n = answers.length;
    const { it, p } = questions[n];
    const right = bin === p.bin;
    answers.push(bin);
    $$("#quiz-options button").forEach((b) => {
      b.disabled = true;
      if (b.dataset.bin === p.bin) b.classList.add("right");
      else if (b.dataset.bin === bin) b.classList.add("wrong");
    });
    const last = answers.length === questions.length;
    $("#quiz-feedback").innerHTML = `
      <p class="verdict ${right ? "ok" : "no"}">${right ? "答對了" : "答錯了"}，${esc(partLabel(it, p))}是：${binMark(d, p.bin)}</p>
      <p>${esc(p.how)}。</p>
      ${quoteList(d, p)}
      <p class="say-line">清潔隊大哥說：${esc(it.brother)}</p>
      <p class="quiz-go"><button type="button" class="btn" id="quiz-next">${last ? "看結果" : "下一題"}</button>
        <a href="item.html?id=${esc(it.id)}">看「${esc(it.name)}」完整的丟法</a></p>`;
    $("#quiz-next").focus();
  }

  function result() {
    const score = questions.filter((q, i) => answers[i] === q.p.bin).length;
    const rows = questions
      .map(({ it, p }, i) => {
        const ok = answers[i] === p.bin;
        return `<tr><td>${i + 1}</td>
          <td><a href="item.html?id=${esc(it.id)}">${esc(it.name)}</a>${it.parts.length === 1 ? "" : `<span class="muted">／${esc(p.part)}</span>`}</td>
          <td>${binMark(d, p.bin)}</td>
          <td class="${ok ? "ok" : "no"}">${ok ? "答對" : `答錯（選了${esc(d.bin[answers[i]].name)}）`}</td></tr>`;
      })
      .join("");
    $("#quiz").hidden = true;
    $("#quiz-result").hidden = false;
    $("#quiz-result").innerHTML = `
      <div class="panel">
        <h2>答對 ${score}／${questions.length} 題</h2>
        <table class="plain"><thead><tr><th>題</th><th>物品／部分</th><th>正確去處</th><th>結果</th></tr></thead><tbody>${rows}</tbody></table>
        <p class="quiz-go"><button type="button" class="btn" id="quiz-again">再測一次</button> <a href="index.html">回物品列表</a></p>
      </div>`;
    $("#quiz-result").scrollIntoView({ block: "start" });
  }

  $("#app").addEventListener("click", (e) => {
    const opt = e.target.closest("#quiz-options button");
    if (opt && !opt.disabled) return answer(opt.dataset.bin);
    if (e.target.closest("#quiz-next")) return answers.length === questions.length ? result() : ask();
    if (e.target.closest("#quiz-again") || e.target.closest("#quiz-new")) return start();
  });
  $("#quiz-scope").addEventListener("change", start);
  start();
}

// ---------- 依據資料頁 ----------
function pageSources(d) {
  setTitle("依據資料");
  const citedBy = {};
  d.items.forEach((it) => it.parts.forEach((p) => p.docs.forEach((id) => (citedBy[id] = citedBy[id] || new Set()).add(it.id))));
  const list = d.sources
    .map((s) => {
      const users = [...(citedBy[s.id] || [])].map((id) => `<a href="item.html?id=${id}">${esc(d.item[id].name)}</a>`).join("、");
      const bins = d.meta.bins.filter((b) => b.docs.includes(s.id)).map((b) => `<a href="bin.html?id=${b.id}">${esc(b.name)}</a>`).join("、");
      const links = s.links.map((l) => `<li><a href="${esc(l.url)}">${esc(l.name)}</a></li>`).join("");
      return `<article class="panel source" id="${esc(s.id)}">
        <span class="id">${esc(s.id)}</span>
        <h2>${esc(s.title)}</h2>
        <div class="small muted">${esc(s.org)}・整理日期 ${esc(s.collected)}</div>
        <p>${esc(s.summary)}</p>
        <div class="small"><b>原始資料</b><ul class="links">${links}</ul></div>
        ${users ? `<div class="small"><b>引用這份的物品：</b>${users}</div>` : ""}
        ${bins ? `<div class="small"><b>引用這份的去處：</b>${bins}</div>` : ""}
      </article>`;
    })
    .join("");
  $("#app").innerHTML = `
    <section data-block="sources-intro">
      <h1>依據資料</h1>
      <p class="lead">網站上每一個部分的丟法，都要對應到下面 ${d.sources.length} 份資料裡的原文。這些是公開資料的整理摘要，原始網址列在各篇下面；實際規定以所在地環保局、清潔隊的公告為準。</p>
    </section>
    <section class="section" data-block="sources-list">${list}</section>`;
  jumpToHash();
}

// ---------- 關於頁 ----------
async function pageAbout(d) {
  setTitle("關於這個網站");
  const partCount = d.items.reduce((n, it) => n + it.parts.length, 0);
  const quoteCount = d.items.reduce((n, it) => n + it.parts.reduce((m, p) => m + p.quotes.length, 0), 0);
  const blocks = (list) => list.map((b) => `<span class="blk" title="data-block=&quot;${esc(b.id)}&quot;">${esc(b.name)}</span>`).join('<span class="muted">→</span>');
  const pages = d.meta.pages
    .map(
      (p) => `<tr><td><b>${esc(p.name)}</b><div class="small muted"><code>${esc(p.url)}</code></div></td>
        <td>${p.list_blocks ? `<div class="flow"><span class="muted">沒帶 id 時</span>${blocks(p.list_blocks)}</div>` : ""}<div class="flow">${blocks(p.blocks)}</div></td></tr>`
    )
    .join("");
  $("#app").innerHTML = `
    <section data-block="about-intro">
      <h1>關於這個網站</h1>
      <p class="lead">網站的內容全部放在 <code>data/</code> 的 JSON 裡，頁面只負責把資料畫出來。怎麼新增、怎麼寫、怎麼檢查，都寫在專案規則 <code>AGENTS.md</code> 裡，AI 和人都照同一份規則維護。</p>
    </section>
    <section class="section stats" data-block="about-stats">
      <div class="panel stat"><b>${d.items.length}</b>樣物品<span class="small muted">${partCount} 個部分</span></div>
      <div class="panel stat"><b>${quoteCount}</b>句資料原文<span class="small muted">每個部分至少一句</span></div>
      <div class="panel stat"><b>${d.sources.length}</b>份依據資料<span class="small muted"><a href="sources.html">看全部</a></span></div>
      <div class="panel stat"><b>${d.scenes.length}</b>個情境<span class="small muted"><a href="scene.html">看全部</a></span></div>
    </section>
    <section class="section" data-block="about-rules">
      <h2>規則怎麼對應到網站</h2>
      <p class="muted small tight" id="check-meta">讀取檢查結果中…</p>
      <div class="scroll"><table class="plain" id="check-table"></table></div>
    </section>
    <section class="section" data-block="about-pages">
      <h2>${d.meta.pages.length} 種頁面和固定的區塊順序</h2>
      <p class="muted small tight">每一種頁面只有一個 HTML 空殼，內容由資料產生；區塊的名稱和順序寫在 <code>data/meta.json</code> 的 <code>pages</code>，和 AGENTS.md 第 6 節一致。</p>
      <div class="scroll"><table class="plain"><thead><tr><th>頁面</th><th>區塊順序</th></tr></thead><tbody>${pages}</tbody></table></div>
    </section>
    <section class="section two" data-block="about-flow">
      <div class="panel">
        <h2>新增一樣物品的流程</h2>
        <ol class="steps">
          <li>先搜尋，確定這樣物品還沒收錄</li>
          <li>在依據資料裡找到原文；找不到就停下來，不新增</li>
          <li>照 <code>templates/item.template.json</code> 填好，每個部分附上照抄的引句</li>
          <li>加進 <code>data/items.json</code>，需要的話放進情境</li>
          <li>執行 <code>python tools/check.py --report</code>，全部通過</li>
          <li>在 <code>CHANGELOG.md</code> 記一筆</li>
        </ol>
      </div>
      <div class="panel">
        <h2>專案檔案</h2>
        <ul class="plain small">
          <li><code>AGENTS.md</code>　給 AI 的專案規則</li>
          <li><code>data/</code>　物品、情境、依據資料、去處與頁面清單</li>
          <li><code>assets/</code>　共用的樣式與程式</li>
          <li><code>templates/</code>　新增內容用的範本</li>
          <li><code>tools/</code>　檢查程式和它自己的測試</li>
          <li><code>CHANGELOG.md</code>　每次修改的紀錄</li>
        </ul>
        <p class="small"><a href="${esc(d.meta.site.repo)}">到 GitHub 看原始碼</a></p>
      </div>
    </section>
    <section class="section" data-block="about-log">
      <h2>變更紀錄</h2>
      <p class="muted small tight">每一次新增或修改都記在 <code>CHANGELOG.md</code>，並寫出是照 AGENTS.md 的哪一節做的。新的在最上面。</p>
      <div class="panel md scrollbox" id="log">讀取中…</div>
    </section>
    <section class="section" data-block="about-agents">
      <h2>專案規則 AGENTS.md 全文</h2>
      <p class="muted small tight">AI 動手前要先讀完的就是這一份。也可以<a href="${esc(d.meta.site.repo)}/blob/main/AGENTS.md">到 GitHub 看原始檔</a>。</p>
      <div class="panel md scrollbox tall" id="rules">讀取中…</div>
    </section>`;

  try {
    const c = await getJSON("data/check.json");
    const total = c.rules.reduce((n, r) => n + r.checked, 0);
    $("#check-meta").innerHTML = `下表是檢查程式 <code>tools/check.py</code> 最近一次（${esc(c.date)}）的結果：${c.rules.length} 條規則共檢查 ${total} 次，${
      c.ok ? "全部通過" : "有規則沒通過"
    }。每一條規則都對應到 AGENTS.md 的章節，以及網站上看得到的地方。`;
    // 檢查結果是存下來的；如果之後資料又改了卻沒重跑檢查，這裡要講出來，不能繼續顯示「全部通過」
    if (c.counts.items !== d.items.length || c.counts.parts !== partCount || c.counts.quotes !== quoteCount)
      $("#check-meta").innerHTML += ` <span class="no">資料在這次檢查之後改過，請重新執行 python tools/check.py --report。</span>`;
    $("#check-table").innerHTML =
      `<thead><tr><th>編號</th><th>規則</th><th>AGENTS.md</th><th>在網站上哪裡看得到</th><th>檢查次數</th><th>結果</th></tr></thead><tbody>` +
      c.rules
        .map(
          (r) => `<tr><td><code>${esc(r.id)}</code></td><td>${esc(r.title)}</td><td>第 ${esc(r.section)} 節</td><td>${esc(r.shown)}</td>
            <td class="num">${r.checked}</td><td class="${r.failed ? "no" : "ok"}">${r.failed ? `${r.failed} 筆沒過` : "通過"}</td></tr>`
        )
        .join("") +
      `</tbody>`;
  } catch (e) {
    $("#check-meta").textContent = "讀不到 data/check.json。請在專案資料夾執行 python tools/check.py --report 產生檢查結果。";
  }

  for (const [box, name] of [["#log", "CHANGELOG.md"], ["#rules", "AGENTS.md"]]) {
    const text = await loadText(d, name);
    $(box).innerHTML =
      text === null
        ? `讀不到 ${name}，請直接到 <a href="${esc(d.meta.site.repo)}/blob/main/${name}">GitHub</a> 查看。`
        : renderMarkdown(text);
  }
}

const PAGES = { index: pageIndex, item: pageItem, bin: pageBin, scene: pageScene, quiz: pageQuiz, sources: pageSources, about: pageAbout };

(async function start() {
  const page = document.body.dataset.page;
  try {
    const d = await loadData();
    frame(d, page === "item" ? "index" : page);
    await PAGES[page](d);
  } catch (e) {
    $("#app").innerHTML = `<h1>頁面載入失敗</h1>
      <p class="lead">${esc(e.message)}。如果是直接雙擊打開 HTML，瀏覽器會擋住讀取 JSON，請在專案資料夾執行 <code>python -m http.server 8000</code>，再打開 <code>http://localhost:8000</code>。</p>`;
    console.error(e);
  }
})();
