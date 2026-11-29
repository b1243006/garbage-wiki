"""
check_pages.py — 用瀏覽器實際打開每一種頁面，檢查畫面有沒有照 AGENTS.md 第 6 節的頁面規格。

用法（在專案根目錄）：
    python tools/check_pages.py

需要 Playwright（pip install playwright && playwright install chromium）。
沒有 Playwright 的環境可以不跑這支，改照 AGENTS.md 第 10-1 節用眼睛檢查；
tools/check.py 不需要任何套件，一定要跑。

檢查內容（桌機 1200px、手機 360px 各一次）：
  P1 每一頁的區塊（data-block）名稱和順序，和 data/meta.json 的 pages 一樣
  P2 整頁沒有橫向捲動
  P3 沒有程式錯誤，也沒有停在「載入中」或「頁面載入失敗」
  P4 小測驗可以從第一題作答到看結果
  P5 頁面上每一個站內連結，都指得到存在的頁面、物品、去處、情境或依據資料
  P6 網址帶 #錨點 時，畫面會捲到那個位置（首頁的分類、情境入口，依據資料頁的某一份資料）
會打開：首頁、每一樣物品、每一個去處、每一個情境、小測驗、依據資料、關於頁。
"""
import functools
import http.server
import json
import sys
import threading
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDTHS = {"桌機": 1200, "手機": 360}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # 不把每一個請求印出來
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    httpd.handle_error = lambda *args: None  # 瀏覽器換頁時中斷的請求不用印出來
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def link_checker():
    """回傳一個函式：給它站內連結的 href，告訴你這個連結指不指得到東西。"""
    data = ROOT / "data"
    load = lambda name: json.loads((data / name).read_text(encoding="utf-8"))
    meta = load("meta.json")
    ids = {
        "item.html": ("id", {x["id"] for x in load("items.json")}),
        "bin.html": ("id", {x["id"] for x in meta["bins"]}),
        "scene.html": ("id", {x["id"] for x in load("scenes.json")}),
        "quiz.html": ("scene", {x["id"] for x in load("scenes.json")}),
    }
    files = {p["file"] for p in meta["pages"]}
    anchors = {"sources.html": {x["id"] for x in load("sources.json")},
               "index.html": {"scenes", "top"} | {f"cat-{c['id']}" for c in meta["categories"]}}

    def ok(href):
        url = urllib.parse.urlsplit(href)
        if url.scheme or href.startswith("#"):
            return True  # 站外連結和同頁的錨點不在這裡檢查
        if url.path not in files:
            return False
        if url.path in ids:
            key, known = ids[url.path]
            value = urllib.parse.parse_qs(url.query).get(key)
            if value and value[0] not in known:
                return False
        if url.fragment and url.path in anchors and url.fragment not in anchors[url.path]:
            return False
        return True

    return ok


def targets():
    """回傳 [(頁面 id, 網址, 應該出現的區塊順序)]"""
    data = ROOT / "data"
    meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
    items = json.loads((data / "items.json").read_text(encoding="utf-8"))
    scenes = json.loads((data / "scenes.json").read_text(encoding="utf-8"))
    page = {p["id"]: p for p in meta["pages"]}
    ids = lambda key, pid: [b["id"] for b in page[pid][key]]
    out = [("index", "index.html", ids("blocks", "index"))]
    out += [("item", f"item.html?id={it['id']}", ids("blocks", "item")) for it in items]
    out += [("bin", "bin.html", ids("list_blocks", "bin"))]
    out += [("bin", f"bin.html?id={b['id']}", ids("blocks", "bin")) for b in meta["bins"]]
    out += [("scene", "scene.html", ids("list_blocks", "scene"))]
    out += [("scene", f"scene.html?id={s['id']}", ids("blocks", "scene")) for s in scenes]
    out += [("quiz", "quiz.html?seed=1", ids("blocks", "quiz"))]
    out += [("sources", "sources.html", ids("blocks", "sources"))]
    out += [("about", "about.html", ids("blocks", "about"))]
    return out


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("這台電腦沒有 Playwright，略過頁面檢查。請改照 AGENTS.md 第 10-1 節人工檢查。")
        return 0

    httpd = serve()
    base = f"http://127.0.0.1:{httpd.server_address[1]}/"
    problems, opened, links = [], 0, set()
    link_ok = link_checker()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for label, width in WIDTHS.items():
            ctx = browser.new_context(viewport={"width": width, "height": 800})
            # 字型讀不到不影響版面檢查，直接略過，離線時也能跑
            ctx.route("**/*", lambda route: route.abort() if "fonts.g" in route.request.url or "githubusercontent" in route.request.url else route.continue_())
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            for pid, url, want in targets():
                errors.clear()
                pg.goto(base + url, wait_until="load")
                pg.wait_for_function("document.querySelector('[data-block]') || document.querySelector('#app h1')")
                opened += 1
                where = f"{label} {url}"
                got = pg.eval_on_selector_all("[data-block]", "els => els.map(e => e.dataset.block)")
                if got != want:
                    problems.append(f"P1 {where}：區塊是 {got}，規格是 {want}")
                over = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                if over > 0:
                    problems.append(f"P2 {where}：整頁可以橫向捲動，超出 {over}px")
                text = pg.inner_text("#app")
                if errors or "頁面載入失敗" in text or text.strip() == "載入中…":
                    problems.append(f"P3 {where}：{errors or text[:40]}")
                for href in pg.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))"):
                    links.add(href)
                    if not link_ok(href):
                        problems.append(f"P5 {where}：連結 {href} 指不到東西")
                if pid == "quiz":
                    n = 0
                    while pg.locator("#quiz-options button:not([disabled])").count() and n < 20:
                        pg.locator("#quiz-options button").nth(n % 6).click()
                        pg.locator("#quiz-next").click()
                        n += 1
                    result = pg.locator("#quiz-result")
                    if n == 0 or not result.is_visible() or "答對" not in result.inner_text():
                        problems.append(f"P4 {where}：小測驗沒有辦法作答到看結果（作答了 {n} 題）")
                    over = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                    if over > 0:
                        problems.append(f"P2 {where}（結果畫面）：整頁可以橫向捲動，超出 {over}px")
            # P6：內容是載入後才畫的，要確認帶錨點的網址真的捲得到
            for url, anchor in (("index.html#cat-kitchen", "cat-kitchen"), ("index.html#scenes", "scenes"), ("sources.html#doc_19", "doc_19")):
                pg.goto("about:blank")  # 先離開，讓下一行是真的重新載入
                pg.goto(base + url, wait_until="load")
                pg.wait_for_function("document.querySelector('[data-block]')")
                pg.wait_for_timeout(300)
                top = pg.evaluate("id => { const e = document.getElementById(id); return e ? e.getBoundingClientRect().top : null; }", anchor)
                height = pg.evaluate("window.innerHeight")
                if top is None or not (-5 <= top < height) or pg.evaluate("window.scrollY") == 0:
                    problems.append(f"P6 {label} {url}：沒有捲到 #{anchor}（它離畫面頂端 {top}px）")
                opened += 1
            ctx.close()
        browser.close()
    httpd.shutdown()

    for line in problems:
        print("[沒過]", line)
    if problems:
        print(f"\n頁面檢查沒有通過：{len(problems)} 個問題。")
        return 1
    inner = sum(1 for h in links if not urllib.parse.urlsplit(h).scheme)
    print(f"OK：{'、'.join(WIDTHS)}兩種寬度共打開 {opened} 個頁面，區塊順序、橫向捲動、程式錯誤、小測驗作答、錨點都通過；"
          f"{inner} 個不同的站內連結都指得到東西。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
