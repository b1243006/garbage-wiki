"""
test_check.py — 檢查程式自己的測試。

用法（在專案根目錄）：
    python tools/test_check.py

做法：把專案複製到暫存資料夾，每次故意改壞一個地方，確認 check.py 會用對的規則編號把它擋下來。
這樣才知道「檢查通過」是因為資料沒問題，而不是因為檢查程式沒在檢查。
新增或修改規則（AGENTS.md 7-G）時，要在這裡替它加一個測試。
只用 Python 內建模組。
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COPY = ["data", "templates", "assets", "AGENTS.md"] + [p.name for p in ROOT.glob("*.html")]


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name in COPY:
            src = ROOT / name
            (shutil.copytree if src.is_dir() else shutil.copy)(src, self.tmp / name)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 小工具 ----
    def edit(self, name, fn):
        """讀 data/<name>.json，交給 fn 改，再寫回去。"""
        path = self.tmp / "data" / f"{name}.json"
        obj = json.loads(path.read_text(encoding="utf-8"))
        fn(obj)
        path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    def item(self, items, iid):
        return next(it for it in items if it["id"] == iid)

    def broken(self, rule):
        """改壞之後，應該剛好被這一條規則擋下來。"""
        rep = check.run(self.tmp)
        self.assertIn(rule, rep.failed_rules(), f"應該被 {rule} 擋下來，實際是 {rep.failed_rules()}")
        return rep

    # ---- 沒改壞的時候 ----
    def test_00_現在的資料全部通過(self):
        rep = check.run(self.tmp)
        self.assertEqual(rep.errors, [])
        self.assertTrue(all(n > 0 for n in rep.checked.values()), "每一條規則都至少要檢查到一次")

    def test_00_引句比對(self):
        text = "環境部列出的不可回收塑膠還包括：保鮮膜、塑膠膜、吸管、膠帶。"
        self.assertTrue(check.quote_in(text, "不可回收塑膠還包括：保鮮膜"))
        self.assertTrue(check.quote_in(text, "不可回收塑膠還包括：……膠帶"))
        self.assertFalse(check.quote_in(text, "膠帶……保鮮膜"), "省略之後前後順序不能顛倒")
        self.assertFalse(check.quote_in(text, "不可回收的塑膠還包括"), "多一個字就不算照抄")

    # ---- 一條規則一個（或兩個）壞例子 ----
    def test_R01_資料檔不是正確的_JSON(self):
        (self.tmp / "data" / "items.json").write_text("[{", encoding="utf-8")
        self.broken("R01")

    def test_R02_多了規則沒有的欄位(self):
        self.edit("items", lambda d: d[0].update(color="red"))
        self.broken("R02")

    def test_R02_少了欄位(self):
        self.edit("items", lambda d: d[0].pop("brother"))
        self.broken("R02")

    def test_R03_id_格式不對(self):
        self.edit("items", lambda d: d[0].update(id="Bubble_Tea"))
        self.broken("R03")

    def test_R03_id_重複(self):
        self.edit("items", lambda d: d[1].update(id=d[0]["id"]))
        self.broken("R03")

    def test_R04_名稱重複(self):
        self.edit("items", lambda d: d[1].update(name=d[0]["name"]))
        self.broken("R04")

    def test_R05_別名是別樣物品的名稱(self):
        self.edit("items", lambda d: d[0]["aliases"].append(d[1]["name"]))
        self.broken("R05")

    def test_R06_分類不存在(self):
        self.edit("items", lambda d: d[0].update(category="food"))
        self.broken("R06")

    def test_R07_去處代碼不存在(self):
        self.edit("items", lambda d: d[0]["parts"][0].update(bin="burn"))
        self.broken("R07")

    def test_R08_沒有依據(self):
        self.edit("items", lambda d: d[0]["parts"][0].update(docs=[]))
        self.broken("R08")

    def test_R08_依據不存在(self):
        self.edit("items", lambda d: d[0]["parts"][0]["docs"].append("doc_99"))
        self.broken("R08")

    def test_R09_引句被改了一個字(self):
        def f(d):
            p = self.item(d, "straw")["parts"][0]
            p["quotes"][0] = p["quotes"][0].replace("拔掉", "拿掉")
        self.edit("items", f)
        self.broken("R09")

    def test_R09_引用了資料卻沒有引句出自它(self):
        self.edit("items", lambda d: self.item(d, "pet-bottle")["parts"][0]["docs"].append("doc_18"))
        self.broken("R09")

    def test_R10_資料說依當地規定卻歸到一般垃圾(self):
        # 第 1 版真的犯過的錯：陶瓷碗盤被歸在 trash
        self.edit("items", lambda d: self.item(d, "ceramic-bowl")["parts"][0].update(bin="trash"))
        self.broken("R10")

    def test_R10_資料說不可回收卻歸到資源回收(self):
        self.edit("items", lambda d: self.item(d, "cling-film")["parts"][0].update(bin="recycle"))
        self.broken("R10")

    def test_R11_數字和資料不一樣(self):
        self.edit("items", lambda d: self.item(d, "shampoo-bottle").update(brother="標 1 到 7 號、小於 20 公升的塑膠容器都收。"))
        self.broken("R11")

    def test_R12_做法裡寫了縣市(self):
        self.edit("items", lambda d: self.item(d, "eggshell")["parts"][0].update(how="倒進廚餘桶（宜蘭的規定）"))
        self.broken("R12")

    def test_R13_拆出一樣的部件(self):
        def f(d):
            parts = self.item(d, "pet-bottle")["parts"]
            parts.append(dict(parts[0], part="瓶身"))
        self.edit("items", f)
        self.broken("R13")

    def test_R14_做法太長(self):
        self.edit("items", lambda d: d[0]["parts"][0].update(how="倒" * 41))
        self.broken("R14")

    def test_R15_半形標點(self):
        self.edit("items", lambda d: d[0].update(mistake="整杯沒拆就交出去,吸管還在。"))
        self.broken("R15")

    def test_R15_emoji(self):
        self.edit("items", lambda d: d[0].update(brother=d[0]["brother"] + "\U0001F44D"))
        self.broken("R15")

    def test_R16_資料沒寫的嚇人字眼(self):
        self.edit("items", lambda d: self.item(d, "gas-canister").update(brother="瓦斯罐丟壓縮車會爆炸啦！"))
        self.broken("R16")

    def test_R17_日期格式不對(self):
        self.edit("items", lambda d: d[0].update(updated="2026/11/29"))
        self.broken("R17")

    def test_R18_來源不是_https(self):
        self.edit("sources", lambda d: d[0]["links"][0].update(url="http://example.com"))
        self.broken("R18")

    def test_R18_依據編號跳號(self):
        self.edit("sources", lambda d: d[-1].update(id="doc_21"))
        self.broken("R18")

    def test_R19_情境裡有不存在的物品(self):
        self.edit("scenes", lambda d: d[0]["items"].append("umbrella"))
        self.broken("R19")

    def test_R20_後面的關卡秒數沒有比較短(self):
        self.edit("scenes", lambda d: d[-1].update(seconds=90))
        self.broken("R20")

    def test_R21_去處少了判斷用的字詞(self):
        self.edit("meta", lambda d: d["bins"][0].update(words=[]))
        self.broken("R21")

    def test_R22_頁面清單裡的空殼不見了(self):
        (self.tmp / "quiz.html").unlink()
        self.broken("R22")

    def test_R22_頁面清單寫了程式裡沒有的區塊(self):
        self.edit("meta", lambda d: d["pages"][1]["blocks"].append({"id": "item-compare", "name": "相似物品比較"}))
        self.broken("R22")

    def test_R22_空殼被加了範本沒有的東西(self):
        path = self.tmp / "quiz.html"
        path.write_text(path.read_text(encoding="utf-8").replace("<main", "<div>寫死在頁面裡的內容</div>\n  <main"), encoding="utf-8")
        self.broken("R22")

    def test_R23_範本沒有跟著規則更新(self):
        path = self.tmp / "templates" / "item.template.json"
        t = json.loads(path.read_text(encoding="utf-8"))
        t["parts"][0].pop("quotes")
        path.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
        self.broken("R23")

    def test_R24_規則文件沒寫到新的去處代碼(self):
        def f(d):
            d["bins"].append(dict(d["bins"][0], id="burn", name="可燃垃圾"))
        self.edit("meta", f)
        self.broken("R24")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    unittest.main(verbosity=1)
