# 垃圾分類小百科

一樣東西常常要拆成好幾部分丟。這個網站一樣物品一頁，寫清楚每個部分丟哪裡、怎麼處理，並附上公開資料的原文。

- 網站：https://b1243006.github.io/garbage-wiki/
- 專案規則（給 AI 看）：[AGENTS.md](AGENTS.md)
- 變更紀錄：[CHANGELOG.md](CHANGELOG.md)

TAICA「生成式 AI：文字與圖像生成的原理與實務」第九週作業，第十一週補交時改成規則第 2 版。
資料延續第七週的垃圾分類 RAG（18 篇公開資料摘要），同一份 `data/items.json` 也是期末專案「清潔隊大哥的分類挑戰」的題庫。

## 怎麼運作

| 東西 | 放在哪裡 | 說明 |
|---|---|---|
| 內容 | `data/*.json` | 物品、情境、依據資料、去處與頁面清單。新增內容只改這裡 |
| 頁面 | 7 個 HTML 空殼＋`assets/app.js` | 每種頁面一個空殼，內容由資料產生 |
| 規則 | `AGENTS.md` | 資料格式、怎麼寫、頁面規格、常見任務的步驟、驗收方式 |
| 檢查 | `tools/` | `check.py` 檢查 24 條規則；`test_check.py` 測試檢查程式本身；`check_pages.py` 用瀏覽器檢查頁面 |

## 本機預覽

```bash
python -m http.server 8000
# 打開 http://localhost:8000
```

直接雙擊 HTML 的話，瀏覽器會擋住讀取 JSON，所以要用上面的方式開。

## 改完資料後

```bash
python tools/check.py --report     # 一定要跑，顯示 OK 才算完成；結果會寫進 data/check.json
python tools/test_check.py         # 有改 check.py 的時候跑
python tools/check_pages.py        # 有裝 Playwright 的時候跑
```

## 把這套做法搬到別的主題

和「垃圾分類」綁在一起的只有 `data/` 的內容。換成另一個「一筆資料一頁、每句話都要有出處」的主題（例如宿舍報修指南、器材借用規定）時：

1. **留著不動：** 頁面空殼、`app.js` 的讀資料與共用元件、`style.css`、`tools/` 三支程式的架構、`templates/`、`CHANGELOG.md` 的寫法，以及 `AGENTS.md` 的第 2、5、6、7、9、10 節。
2. **換掉：** `meta.json` 的 `bins`（改成新主題的答案類別和判斷用的字詞）與 `categories`、`sources.json`、`items.json`，以及 `AGENTS.md` 第 1、4 節的欄位說明。
3. 先跑 `python tools/test_check.py`，確認檢查程式還在檢查，再開始加內容。
