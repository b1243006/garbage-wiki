"""
check.py — 檢查這個專案有沒有照 AGENTS.md 的規則寫。

用法（在專案根目錄）：
    python tools/check.py            只檢查，把結果印出來
    python tools/check.py --report   檢查，並把結果寫進 data/check.json（關於頁會顯示）

只用 Python 內建模組，不需要安裝任何套件。
每一條規則都有編號（R01、R02…），對應 AGENTS.md 第 10-2 節的表格。
有錯誤時會列出「哪一條規則、哪一筆、錯在哪」，並以結束碼 1 結束；全部通過才會印出 OK。
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 編號、AGENTS.md 章節、規則、在網站上哪裡看得到
RULES = [
    ("R01", "3", "資料檔都在，而且是正確的 JSON", "每一頁（讀不到會顯示載入失敗）"),
    ("R02", "4", "每一筆資料的欄位不多不少", "各頁面"),
    ("R03", "4-1", "id 是英文小寫加連字號，而且不重複", "網址 item.html?id=…"),
    ("R04", "4-1", "物品名稱不重複", "首頁的物品卡片"),
    ("R05", "4-1", "別名不和其他物品的名稱或別名相同", "首頁搜尋"),
    ("R06", "4-3", "分類代碼都在 meta.json 裡", "首頁的分類分組"),
    ("R07", "4-2", "去處代碼都在 meta.json 裡", "物品頁「丟哪裡」、去處頁"),
    ("R08", "5-1", "每個部件都有依據，依據都存在", "物品頁「依據」欄"),
    ("R09", "5-2", "引句逐字出現在所引的資料裡，每份依據至少一句", "物品頁「資料原文」"),
    ("R10", "5-3", "引句裡有代表這個去處的字", "物品頁「資料原文」"),
    ("R11", "5-4", "文字裡的數字都在所引的資料裡找得到", "物品頁"),
    ("R12", "5-5", "「怎麼處理」不寫死縣市名稱", "物品頁「各地可能不同」"),
    ("R13", "4-1", "不拆出去處和做法都一樣的部件", "物品頁「怎麼丟」表格"),
    ("R14", "4-1", "名稱、做法、大哥的話、引句都在字數上限內", "物品頁"),
    ("R15", "5-7", "中文用全形標點，不用 emoji", "全站文字"),
    ("R16", "5-6", "大哥的話和丟錯提醒不用資料沒寫的嚇人字眼", "物品頁「清潔隊大哥說」"),
    ("R17", "4", "日期都寫成 YYYY-MM-DD", "物品頁「最後更新」"),
    ("R18", "4-4", "依據資料的編號連續，而且有 https 來源連結", "依據資料頁"),
    ("R19", "4-5", "情境裡的物品都存在、不重複，關卡編號不重複", "情境頁"),
    ("R20", "4-5", "關卡越後面，垃圾車停的秒數越短", "情境頁"),
    ("R21", "4-2", "每個去處都有說明、交付方式和判斷用的字詞", "去處頁"),
    ("R22", "6", "頁面清單裡的空殼和區塊都存在，空殼和範本一致", "每一種頁面"),
    ("R23", "7", "範本的欄位和規則一致", "templates/"),
    ("R24", "4", "AGENTS.md 有寫到每一個代碼、欄位、頁面、區塊和規則編號", "關於頁的 AGENTS.md 全文"),
]
RULE_TITLE = {r[0]: r[2] for r in RULES}

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DOC_ID = re.compile(r"^doc_\d{2}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HALF_PUNCT = re.compile(r"[一-鿿][,;:!?]|[,;:!?][一-鿿]")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕]")
NUMBER = re.compile(r"\d+(?:[-,]\d+)*")

ITEM_KEYS = {"id", "name", "aliases", "category", "parts", "mistake", "brother", "local_note", "updated"}
PART_KEYS = {"part", "bin", "how", "docs", "quotes"}
SCENE_KEYS = {"id", "level", "name", "seconds", "desc", "items"}
SOURCE_KEYS = {"id", "title", "org", "summary", "links", "collected"}
BIN_KEYS = {"id", "name", "where", "color", "desc", "handover", "docs", "words", "not_words"}
PAGE_KEYS = {"id", "file", "nav", "name", "url", "blocks"}  # list_blocks 可有可無

LIMITS = {"name": 12, "how": 40, "brother": 40, "mistake": 40, "quote": 80}
QUOTE_MIN = 6
OMIT = "……"  # 引句中間省略的記號

COUNTIES = ["臺北", "台北", "新北", "桃園", "臺中", "台中", "臺南", "台南", "高雄", "基隆", "新竹", "嘉義",
            "苗栗", "彰化", "南投", "雲林", "屏東", "宜蘭", "花蓮", "臺東", "台東", "澎湖", "金門", "連江"]
SCARY = ["爆炸", "劇毒", "很毒", "有毒", "中毒", "致癌", "會死"]
QUALIFIERS = ["多數", "通常", "很多縣市", "建議", "常有"]


def quote_in(summary, quote):
    """引句是否逐字出現在摘要裡；中間可以用「……」省略，但前後順序要對。"""
    pos = 0
    for seg in quote.split(OMIT):
        if not seg:
            return False
        k = summary.find(seg, pos)
        if k < 0:
            return False
        pos = k + len(seg)
    return True


def shell_shape(html):
    """把空殼裡可以改的三個地方（title、description、data-page）和註解拿掉，剩下的應該每一頁都一樣。"""
    html = re.sub(r"<!--.*?-->\s*", "", html, flags=re.S)
    html = re.sub(r"<title>.*?</title>", "<title></title>", html)
    html = re.sub(r'(<meta name="description" content=")[^"]*"', r'\1"', html)
    html = re.sub(r'data-page="[^"]*"', 'data-page=""', html)
    return html.strip()


class Report:
    def __init__(self):
        self.errors = []   # (規則編號, 位置, 訊息)
        self.notes = []
        self.checked = {r[0]: 0 for r in RULES}
        self.failed = {r[0]: 0 for r in RULES}
        self.counts = {}

    def test(self, rule, ok, where, msg):
        """記錄某一條規則檢查了一次；不通過就留下錯誤訊息。"""
        self.checked[rule] += 1
        if not ok:
            self.failed[rule] += 1
            self.errors.append((rule, where, msg))
        return ok

    def note(self, msg):
        self.notes.append(msg)

    @property
    def ok(self):
        return not self.errors

    def failed_rules(self):
        return sorted({e[0] for e in self.errors})


def read_json(rep, root, name):
    path = root / "data" / name
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        rep.test("R01", True, name, "")
        return obj
    except FileNotFoundError:
        rep.test("R01", False, f"data/{name}", "找不到這個檔案")
    except json.JSONDecodeError as e:
        rep.test("R01", False, f"data/{name}", f"JSON 格式錯誤（第 {e.lineno} 行第 {e.colno} 欄）：{e.msg}")
    return None


def keys_ok(rep, where, obj, allowed, optional=()):
    if not isinstance(obj, dict):
        return rep.test("R02", False, where, "這一筆應該是一個 { } 物件")
    missing = allowed - obj.keys()
    extra = obj.keys() - allowed - set(optional)
    msg = []
    if missing:
        msg.append("缺少欄位 " + "、".join(sorted(missing)))
    if extra:
        msg.append("多了規則裡沒有的欄位 " + "、".join(sorted(extra)) + "（要加欄位先照 AGENTS.md 7-G 修訂規則）")
    return rep.test("R02", not msg, where, "；".join(msg))


def text_ok(rep, where, field, value, required=True):
    """R15：全形標點、不用 emoji。也順便檢查是不是文字、有沒有空著。"""
    if not isinstance(value, str):
        rep.test("R02", False, where, f"{field} 必須是文字")
        return
    if required:
        rep.test("R02", bool(value.strip()), where, f"{field} 不可以是空的")
    rep.test("R15", not HALF_PUNCT.search(value), where, f"{field} 有半形標點，中文旁邊請用全形（，。：！？）")
    rep.test("R15", not EMOJI.search(value), where, f"{field} 不可以有 emoji")


def length_ok(rep, where, field, value, key=None):
    limit = LIMITS[key or field]
    rep.test("R14", len(value) <= limit, where, f"{field} 太長（{len(value)} 字，上限 {limit} 字）")


def run(root=ROOT):
    """檢查 root 這個專案資料夾，回傳 Report。"""
    root = Path(root)
    rep = Report()
    meta = read_json(rep, root, "meta.json")
    sources = read_json(rep, root, "sources.json")
    items = read_json(rep, root, "items.json")
    scenes = read_json(rep, root, "scenes.json")
    if None in (meta, sources, items, scenes):
        return rep

    # ------------------------------------------------ sources.json
    doc_ids, summary = [], {}
    for i, s in enumerate(sources):
        where = f"sources.json 第 {i + 1} 筆（{s.get('id', '?')}）"
        if not keys_ok(rep, where, s, SOURCE_KEYS):
            continue
        sid = s["id"]
        rep.test("R18", bool(DOC_ID.match(str(sid))), where, "id 要是 doc_ 加兩位數字，例如 doc_20")
        rep.test("R18", sid not in doc_ids, where, f"id {sid} 重複了")
        doc_ids.append(sid)
        summary[sid] = s["summary"] if isinstance(s["summary"], str) else ""
        for f in ("title", "org", "summary"):
            text_ok(rep, where, f, s[f])
        links = s["links"] if isinstance(s["links"], list) else []
        rep.test("R18", bool(links), where, "至少要有一個來源連結")
        for link in links:
            url = str(link.get("url", "")) if isinstance(link, dict) else ""
            rep.test("R18", url.startswith("https://"), where, f"連結「{url}」不是 https 網址")
        rep.test("R17", bool(DATE.match(str(s["collected"]))), where, "collected 要寫成 YYYY-MM-DD")
    expected = [f"doc_{n:02d}" for n in range(1, len(doc_ids) + 1)]
    rep.test("R18", doc_ids == expected, "sources.json", "編號要從 doc_01 開始連續往下編，不可以跳號或重排")

    # ------------------------------------------------ meta.json：去處、分類
    bins = {}
    for i, b in enumerate(meta.get("bins", [])):
        where = f"meta.json bins 第 {i + 1} 筆（{b.get('id', '?')}）"
        if not keys_ok(rep, where, b, BIN_KEYS):
            continue
        bins[b["id"]] = b
        rep.test("R21", bool(str(b["desc"]).strip()) and bool(str(b["handover"]).strip()), where, "desc 和 handover 都要寫")
        rep.test("R21", isinstance(b["words"], list) and len(b["words"]) > 0, where, "words 至少要有一個判斷用的字詞")
        rep.test("R21", bool(re.match(r"^#[0-9a-fA-F]{6}$", str(b["color"]))), where, "color 要寫成 #rrggbb")
        for d in b["docs"]:
            rep.test("R21", d in summary, where, f"docs 裡的 {d} 不在 sources.json")
        for f in ("name", "where", "desc", "handover"):
            text_ok(rep, where, f, b[f])
    cats = {c.get("id") for c in meta.get("categories", [])}

    # ------------------------------------------------ items.json
    item_ids, names, alias_owner, cited = set(), {}, {}, set()
    n_parts = n_quotes = n_qualified = 0
    for i, it in enumerate(items):
        where = f"items.json 第 {i + 1} 筆（{it.get('id', '?')}）"
        if not keys_ok(rep, where, it, ITEM_KEYS):
            continue
        iid = it["id"]
        rep.test("R03", isinstance(iid, str) and bool(SLUG.match(iid)), where, "id 要用英文小寫和連字號，例如 bubble-tea")
        rep.test("R03", iid not in item_ids, where, f"id {iid} 重複了")
        item_ids.add(iid)

        text_ok(rep, where, "name", it["name"])
        if isinstance(it["name"], str):
            length_ok(rep, where, "name", it["name"])
            rep.test("R04", it["name"] not in names, where, f"名稱「{it['name']}」和 {names.get(it['name'])} 重複")
            names.setdefault(it["name"], iid)

        aliases = it["aliases"] if isinstance(it["aliases"], list) else None
        rep.test("R02", aliases is not None, where, "aliases 必須是清單（沒有就寫 []）")
        for a in aliases or []:
            rep.test("R05", a not in alias_owner or alias_owner[a] == iid, where, f"別名「{a}」和 {alias_owner.get(a)} 的別名重複")
            alias_owner.setdefault(a, iid)

        rep.test("R06", it["category"] in cats, where, f"category「{it['category']}」不在 meta.json 的分類裡")
        for f in ("mistake", "brother"):
            text_ok(rep, where, f, it[f])
            if isinstance(it[f], str):
                length_ok(rep, where, f, it[f])
        text_ok(rep, where, "local_note", it["local_note"], required=False)
        rep.test("R17", bool(DATE.match(str(it["updated"]))), where, "updated 要寫成 YYYY-MM-DD")

        parts = it["parts"] if isinstance(it["parts"], list) else []
        rep.test("R02", bool(parts), where, "parts 至少要有一個部件")
        seen_part, seen_way, item_docs, item_quotes = set(), set(), set(), []
        for j, p in enumerate(parts):
            pw = f"{where}／部件「{p.get('part', '?') if isinstance(p, dict) else '?'}」"
            if not keys_ok(rep, pw, p, PART_KEYS):
                continue
            n_parts += 1
            text_ok(rep, pw, "part", p["part"])
            text_ok(rep, pw, "how", p["how"])
            if isinstance(p["how"], str):
                length_ok(rep, pw, "how", p["how"])
                hit = [c for c in COUNTIES if c in p["how"]]
                rep.test("R12", not hit, pw, f"how 裡寫了縣市名稱（{'、'.join(hit)}），縣市差異請寫進 local_note")
            rep.test("R07", p["bin"] in bins, pw, f"bin「{p['bin']}」不是規定的代碼（{'、'.join(bins)}）")
            rep.test("R13", p["part"] not in seen_part, pw, "同一樣物品裡有兩個同名的部件")
            rep.test("R13", (p["bin"], p["how"]) not in seen_way, pw, "和前面的部件去處、做法都一樣，不用拆開")
            seen_part.add(p["part"])
            seen_way.add((p["bin"], p["how"]))

            docs = p["docs"] if isinstance(p["docs"], list) else []
            quotes = p["quotes"] if isinstance(p["quotes"], list) else []
            rep.test("R08", bool(docs), pw, "沒有依據；每個部件的 docs 至少要有一份")
            for d in docs:
                rep.test("R08", d in summary, pw, f"依據 {d} 不在 sources.json 裡")
                cited.add(d)
            item_docs.update(d for d in docs if d in summary)

            rep.test("R09", bool(quotes), pw, "沒有引句；每個部件的 quotes 至少要有一句")
            for q in quotes:
                n_quotes += 1
                text = q if isinstance(q, str) else ""
                rep.test("R09", any(quote_in(summary.get(d, ""), text) for d in docs), pw,
                         f"引句「{text[:24]}…」在所引的資料裡找不到（要逐字照抄，中間省略用「……」）")
                rep.test("R09", len(text.replace(OMIT, "")) >= QUOTE_MIN, pw, f"引句「{text}」太短，至少要引 {QUOTE_MIN} 個字")
                length_ok(rep, pw, "引句", text, key="quote")
                if any(w in text for w in QUALIFIERS):
                    n_qualified += 1
            for d in docs:
                if d in summary:
                    rep.test("R09", any(quote_in(summary[d], q) for q in quotes if isinstance(q, str)), pw,
                             f"引用了 {d}，卻沒有任何一句引句出自它")
            item_quotes.extend(q for q in quotes if isinstance(q, str))

            b = bins.get(p["bin"])
            if b and quotes:
                joined = "／".join(q for q in quotes if isinstance(q, str))
                want = "".join(f"「{w}」" for w in b["words"]) + ("其中任何一個" if len(b["words"]) > 1 else "")
                rep.test("R10", any(w in joined for w in b["words"]), pw, f"去處是「{b['name']}」，但引句裡沒有出現{want}")
                bad = [w for w in b["not_words"] if w in joined]
                rep.test("R10", not bad, pw, f"去處是「{b['name']}」，引句卻寫著「{'、'.join(bad)}」")

        # R11：數字要在所引的資料裡
        pool = "\n".join(summary[d] for d in item_docs)
        texts = [str(it["mistake"]), str(it["brother"]), str(it["local_note"])] + [str(p.get("how", "")) for p in parts if isinstance(p, dict)]
        for num in sorted({m for t in texts for m in NUMBER.findall(t)}):
            rep.test("R11", num in pool, where, f"文字裡的數字「{num}」在所引的資料（{'、'.join(sorted(item_docs))}）裡找不到")

        # R16：嚇人字眼
        for f in ("mistake", "brother"):
            bad = [w for w in SCARY if w in str(it[f]) and not any(w in q for q in item_quotes)]
            rep.test("R16", not bad, where, f"{f} 用了資料沒寫的字眼：{'、'.join(bad)}")

    for it in items:
        if not isinstance(it, dict):
            continue
        for a in it.get("aliases") or []:
            rep.test("R05", not (a in names and names[a] != it.get("id")), f"items.json（{it.get('id')}）",
                     f"別名「{a}」剛好是另一樣物品 {names.get(a)} 的名稱")

    # ------------------------------------------------ scenes.json
    scene_ids, levels, in_scene = set(), {}, set()
    for i, sc in enumerate(scenes):
        where = f"scenes.json 第 {i + 1} 筆（{sc.get('id', '?')}）"
        if not keys_ok(rep, where, sc, SCENE_KEYS):
            continue
        rep.test("R03", isinstance(sc["id"], str) and bool(SLUG.match(sc["id"])), where, "id 要用英文小寫和連字號")
        rep.test("R03", sc["id"] not in scene_ids, where, "id 重複了")
        scene_ids.add(sc["id"])
        rep.test("R19", sc["level"] not in levels, where, f"level {sc['level']} 重複了")
        ok_sec = isinstance(sc["seconds"], int) and sc["seconds"] > 0
        rep.test("R19", ok_sec, where, "seconds 要是正整數")
        if isinstance(sc["level"], int) and ok_sec:
            levels[sc["level"]] = sc["seconds"]
        text_ok(rep, where, "name", sc["name"])
        text_ok(rep, where, "desc", sc["desc"])
        seen = set()
        rep.test("R19", bool(sc["items"]), where, "items 至少要有一樣物品")
        for x in sc["items"]:
            rep.test("R19", x in item_ids, where, f"物品 {x} 不在 items.json 裡")
            rep.test("R19", x not in seen, where, f"物品 {x} 重複出現")
            seen.add(x)
            in_scene.add(x)
    ordered = sorted(levels)
    rep.test("R19", ordered == list(range(1, len(ordered) + 1)), "scenes.json", "level 要從 1 開始連續編號")
    for a, b in zip(ordered, ordered[1:]):
        rep.test("R20", levels[b] < levels[a], "scenes.json", f"第 {b} 關的秒數（{levels[b]}）要比第 {a} 關（{levels[a]}）短")

    # ------------------------------------------------ 頁面清單
    app_js = (root / "assets" / "app.js").read_text(encoding="utf-8") if (root / "assets" / "app.js").exists() else ""
    pages = meta.get("pages", [])
    rep.test("R22", bool(pages), "meta.json", "pages 不可以是空的")
    tpl_path = root / "templates" / "page.template.html"
    tpl_shape = shell_shape(tpl_path.read_text(encoding="utf-8")) if tpl_path.exists() else None
    for i, pg in enumerate(pages):
        where = f"meta.json pages 第 {i + 1} 筆（{pg.get('id', '?')}）"
        if not keys_ok(rep, where, pg, PAGE_KEYS, optional=("list_blocks",)):
            continue
        shell = root / pg["file"]
        rep.test("R22", shell.exists(), where, f"找不到空殼 {pg['file']}")
        if shell.exists():
            html = shell.read_text(encoding="utf-8")
            rep.test("R22", f'data-page="{pg["id"]}"' in html, where, f"{pg['file']} 的 <body> 要寫 data-page=\"{pg['id']}\"")
            if tpl_shape is not None:
                rep.test("R22", shell_shape(html) == tpl_shape, where,
                         f"{pg['file']} 和 templates/page.template.html 不一樣；空殼只能改 title、description、data-page")
        rep.test("R22", bool(re.search(rf"\b{re.escape(pg['id'])}\s*:", app_js)), where, f"app.js 的 PAGES 裡沒有 {pg['id']}")
        for blk in list(pg["blocks"]) + list(pg.get("list_blocks", [])):
            ok = isinstance(blk, dict) and set(blk) == {"id", "name"}
            rep.test("R22", ok, where, "blocks 的每一格要寫成 {\"id\": …, \"name\": …}")
            if ok:
                rep.test("R22", f'data-block="{blk["id"]}"' in app_js, where, f"app.js 裡找不到區塊 data-block=\"{blk['id']}\"")

    # ------------------------------------------------ 範本
    tdir = root / "templates"
    for fname, keys, sub in (("item.template.json", ITEM_KEYS, PART_KEYS), ("scene.template.json", SCENE_KEYS, None),
                             ("source.template.json", SOURCE_KEYS, None)):
        where = f"templates/{fname}"
        try:
            t = json.loads((tdir / fname).read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            rep.test("R23", False, where, "找不到範本，或範本不是正確的 JSON")
            continue
        rep.test("R23", set(t) == keys, where, "範本的欄位和規則不一樣，請同步更新")
        if sub:
            part = (t.get("parts") or [{}])[0]
            rep.test("R23", set(part) == sub, where, "範本裡部件的欄位和規則不一樣，請同步更新")
    page_tpl = tdir / "page.template.html"
    rep.test("R23", page_tpl.exists() and "data-page=" in page_tpl.read_text(encoding="utf-8"),
             "templates/page.template.html", "找不到頁面空殼範本，或裡面沒有 data-page")

    # ------------------------------------------------ AGENTS.md 和資料同步
    agents = (root / "AGENTS.md").read_text(encoding="utf-8") if (root / "AGENTS.md").exists() else ""
    rep.test("R24", bool(agents), "AGENTS.md", "找不到 AGENTS.md")
    if agents:
        need = [(f"`{b}`", f"去處代碼 {b}") for b in bins]
        need += [(f"`{c}`", f"分類代碼 {c}") for c in sorted(c for c in cats if c)]
        need += [(f"`{k}`", f"欄位 {k}") for k in sorted(ITEM_KEYS | PART_KEYS | SCENE_KEYS | SOURCE_KEYS)]
        need += [(pg["file"], f"頁面 {pg['file']}") for pg in pages if isinstance(pg, dict) and "file" in pg]
        need += [(blk["id"], f"區塊 {blk['id']}") for pg in pages if isinstance(pg, dict)
                 for blk in list(pg.get("blocks", [])) + list(pg.get("list_blocks", [])) if isinstance(blk, dict) and "id" in blk]
        need += [(r[0], f"規則編號 {r[0]}") for r in RULES]
        for token, label in need:
            rep.test("R24", token in agents, "AGENTS.md", f"沒有寫到{label}")

    # ------------------------------------------------ 只提醒、不算錯
    lonely = sorted(item_ids - in_scene)
    if lonely:
        rep.note("還沒放進任何情境的物品：" + "、".join(lonely))
    unused = sorted(set(doc_ids) - cited - {d for b in bins.values() for d in b["docs"]})
    if unused:
        rep.note("還沒被任何物品或去處引用的依據：" + "、".join(unused))
    if n_qualified:
        rep.note(f"有 {n_qualified} 句引句帶著「多數、通常、很多縣市、建議、常有」這類限定詞，改寫時不可以寫成絕對（5-4），這一項要人看。")

    rep.counts = {"items": len(items), "parts": n_parts, "quotes": n_quotes, "sources": len(sources),
                  "scenes": len(scenes), "bins": len(bins), "pages": len(pages)}
    return rep


def write_report(rep, root=ROOT):
    out = {
        "date": date.today().isoformat(),
        "ok": rep.ok,
        "counts": rep.counts,
        "rules": [{"id": r[0], "section": r[1], "title": r[2], "shown": r[3],
                   "checked": rep.checked[r[0]], "failed": rep.failed[r[0]]} for r in RULES],
        "notes": rep.notes,
    }
    (Path(root) / "data" / "check.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv):
    rep = run(ROOT)
    for rule, where, msg in rep.errors:
        print(f"[{rule} {RULE_TITLE[rule]}]\n    {where}：{msg}")
    for n in rep.notes:
        print(f"[提醒] {n}")
    if "--report" in argv:
        write_report(rep, ROOT)
        print("已把結果寫進 data/check.json")
    if not rep.ok:
        print(f"\n沒有通過：{len(rep.errors)} 個錯誤，違反的規則是 {'、'.join(rep.failed_rules())}。請照上面的訊息修正後再跑一次。")
        return 1
    c = rep.counts
    total = sum(rep.checked.values())
    print(f"OK：{c['items']} 樣物品（{c['parts']} 個部件、{c['quotes']} 句引句）、{c['sources']} 份依據、"
          f"{c['scenes']} 個情境、{c['pages']} 種頁面；{len(RULES)} 條規則共檢查 {total} 次，全部通過。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
