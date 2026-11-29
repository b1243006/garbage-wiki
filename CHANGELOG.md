# CHANGELOG

每次改內容或規則都記一筆，新的寫在最上面。
格式：`- 做了什麼（影響的 id 或檔案；依據的 doc；照 AGENTS.md 的哪一節）`

## 2026-11-29　上線後再檢查一次的修正

- 修正：首頁的網址帶 `#cat-…` 或 `#scenes` 時不會捲到定位（物品頁最上面的分類連結就是這種網址）。原因是首頁一載入就改寫網址，把錨點弄掉了；改成讀者搜尋或篩選之後才改寫。規定補在 `AGENTS.md` 6-1，`tools/check_pages.py` 新增 P6 檢查錨點
- 關於頁新增「變更紀錄」區塊 `about-log`，AGENTS.md 全文改成排版後顯示（照 7-F「在既有頁面加一個區塊」）。第一次跑檢查時漏了 `AGENTS.md` 6-2，被 R24 擋下來，補上後通過
- R22 多檢查一件事：每個空殼和 `templates/page.template.html` 只能差 title、description、data-page；`tools/test_check.py` 加一個測試（照 7-G，規則修訂紀錄 2.1）
- 七個空殼和範本加上網站圖示，以及瀏覽器沒開 JavaScript 時的說明
- 依據資料頁：沒有物品引用的資料，不再顯示空的「引用這份的物品」

## 2026-11-29　人工對照原文後的修正（照 10-1 第四格）

程式檢查全部通過之後，再把每一樣物品的文字和引句逐條對一次，改了這些程式查不出來的地方：

- 12 樣物品的 `brother`：「丟垃圾車」改回「丟一般垃圾」（引句寫的是一般垃圾）
- `fruit-peel`、`vegetable-scraps` 的 `brother`：補回「很多縣市」（原本寫成「算生廚餘」「算堆肥廚餘」，把限定詞省掉了）
- `drink-paper-cup`：杯蓋和紙套的 `how` 拿掉引句沒寫的「拆下來」「拿下來」
- `tape`：「從紙箱等回收物上去除」改成「紙類回收前先去除」（引句只寫到紙類）
- `tissue-roll`：`mistake` 和 `brother` 不再提用過的衛生紙（這一頁的引句沒有那一句）
- `plastic-rope`：引句補到「塑膠繩、尼龍繩」，`brother` 才提得到尼龍繩
- `mirror`：「玻璃瓶」改成資料的用字「玻璃容器」；`bones` 的 `how` 改成動詞開頭
- 移除 7 個別名：`pencil-case` 的「鉛筆盒」、`blade` 的「尖銳物」等，資料指的範圍比別名小
- 情境 `moving-out` 的說明、去處 `trash` 的交付方式改成和 doc_10、doc_19 一樣的用字

## 2026-11-29　照規則第 2 版新增的第一樣物品

- 新增包裝紙（`wrapping-paper`；依據 doc_03；照 7-A）
  1. 搜尋名稱和別名，沒有重複
  2. doc_03 有寫：「可以回收的紙類包括……包裝紙」
  3. 先貼 3 句引句 → 引句寫「可以回收」，所以去處是 `recycle` → 再寫做法、別這樣丟、大哥的話
  4. 放在紙類最後一筆
  5. 加進情境 `new-year-cleaning`
  6. `python tools/check.py --report`：24 條規則全部通過

## 2026-11-29　規則第 2 版

### 修訂規則（照 7-G）

- 部件新增 `quotes` 欄位：每個部件都要附上從依據資料逐字照抄的引句。原因：第 1 版只檢查「有沒有寫 `docs`」，查不出「那份資料是不是真的這樣寫」。同一次改齊：`AGENTS.md` 4-1、5-2，`tools/check.py`（R09、R10），`tools/test_check.py`，`assets/app.js`（物品頁「資料原文」、小測驗），`templates/item.template.json`；既有物品全部補上引句
- 新增去處代碼 `local`（依當地規定）：資料只寫「依所在地清潔隊規定」或「各縣市不同」時用。既有五個代碼沒有改名（`AGENTS.md` 4-2、5-3；`data/meta.json`；R10、R21）
- `meta.json` 的 `bins` 新增 `desc`、`handover`、`docs`、`words`、`not_words`；新增 `pages` 頁面清單（`AGENTS.md` 4-6、第 6 節；R21、R22）
- `tools/check.py` 改成 24 條有編號的規則（R01～R24），加上 `--report`；新增 `tools/test_check.py`（34 個測試，每條規則至少一個故意改壞的例子）和 `tools/check_pages.py`
- 新增範本 `templates/page.template.html`

### 對照原文修正第 1 版的 34 樣物品（照 7-B）

- 去處改了 3 樣：
  - `ceramic-bowl`：`trash` → `local`。doc_09 寫的是「要依所在地清潔隊規定排出」，沒有寫丟一般垃圾
  - `eggshell`：`food` → `local`。doc_12 寫「蛋殼的歸類各縣市不同」；原本還把縣市寫死在 `how` 裡（違反 5-5），改寫到 `local_note`
  - `large-appliance`：`bulky` → `special`。doc_15 寫的是請家電販賣業者回收或通知清潔隊安排回收，沒有說是巨大垃圾
- `ceramic-bowl` 的名稱從「破掉的陶瓷碗」改成「陶瓷碗盤」（doc_09 的寫法；打破的東西另外有「碎玻璃」「刀片」兩頁）
- 34 樣的 `how`、`mistake`、`brother` 全部改成對得到引句的說法。例如：
  - `bubble-tea`「珍奶要拆四件」→ doc_01 的「四」是四個步驟，不是四個部件
  - `paper-lunchbox`「以為有油就不能回收」→ doc_02 沒有提到油
  - `fluorescent-tube`「燈管有水銀」→ doc_11 寫的是「多數燈管含有水銀」
  - `pet-bottle`「拆下的瓶蓋依當地清潔隊規定」→ doc_05 沒有寫
  - `power-bank`「交給資源回收車或回收點」→ doc_10 對鋰電池只寫儘速排出和排出前的處理
- `snack-bag` 和 `cardboard-box` 的膠帶：原本只引 doc_06 就寫丟一般垃圾，改成同時引 doc_06 和 doc_19（5-3）
- 移除或改寫 39 個資料沒有列的別名。例如 `used-tissue` 的「面紙」「擦手紙」；`dry-battery` 的「鈕扣電池」改成獨立一頁

### 新增依據資料（照 7-D）

- `doc_19` 五種垃圾的定義與交付方式（全國法規資料庫〈一般廢棄物回收清除處理辦法〉第 2、5、14 條）。原因：doc_06 只寫某些塑膠「不可回收」，沒有寫丟哪裡，缺一份說明「不能回收的算哪一種垃圾」的官方依據。使用者同意由 AI 查政府機關的公開資料；條文在全國法規資料庫和環境部主管法規共用系統兩處核對過

### 新增物品 28 樣（照 7-A）

- 紙類（doc_03）：`newspaper`、`magazine-book`、`copy-paper`、`paper-bag`、`envelope`、`calendar`（資源回收）；`label-sticker`、`carbon-paper`（一般垃圾）
- 塑膠（doc_05；doc_06＋doc_19）：`oil-bottle`、`yakult-bottle`（資源回收）；`cling-film`、`tape`、`ballpoint-pen`、`plastic-toy`、`plastic-rope`、`pencil-case`、`laminating-film`（一般垃圾）
- 玻璃與陶瓷（doc_09）：`glass-cup`（資源回收）；`mirror`、`broken-glass`、`blade`（依當地規定）
- 電池（doc_10、doc_18）：`button-battery`（特殊回收）
- 廚餘（doc_12）：`tea-leaves`、`seashell`、`vegetable-scraps`、`fruit-pit`（廚餘）；`bones`（依當地規定）
- 電器（doc_15）：`small-appliance`（資源回收）

### 新增情境 3 個（照 7-C）

- `finals-week` 第 5 關 35 秒、`hotpot-night` 第 6 關 30 秒、`moving-out` 第 7 關 25 秒
- `after-typhoon` 加入 `broken-glass`

### 新增頁面 2 種（照 7-F）

- `bin.html` 去處頁：每個去處的定義、怎麼交出去、哪些部件丟這裡
- `quiz.html` 小測驗：從 `items.json` 的部件隨機出 10 題，可以指定情境；作答後顯示做法、引句和大哥的話
- 既有頁面跟著調整：物品頁新增「資料原文」和「上一個／回列表／下一個」；情境頁沒帶 id 時顯示全部情境；首頁新增分類捷徑，找不到物品時說明原因；關於頁新增規則與檢查結果的對照、頁面清單

### 照規則停下來、沒有新增的

- 第 11 節的交辦範例「新增舊雨傘」：搜尋 19 份依據資料的摘要，沒有任何一份寫到雨傘，照 5-8 不新增，等使用者提供來源
- 家用大型瓦斯鋼瓶：doc_08 寫「不是清潔隊回收項目，要交給瓦斯行或合格檢驗場處理」，不屬於六種去處的任何一種，所以不另開一頁，只寫在 `gas-canister` 的 `local_note`
- 沾到油汙的隔熱紙套、紙袋的提繩、拆下來的瓶蓋：資料沒有寫丟哪裡，所以沒有列成部件

### 檢查結果

- `python tools/check.py --report`：24 條規則全部通過
- `python tools/test_check.py`：34 個測試全部通過
- `python tools/check_pages.py`：桌機 1200px、手機 360px 兩種寬度，全部頁面的區塊順序、橫向捲動、程式錯誤、小測驗作答、站內連結都通過

## 2026-11-10

- 照 AGENTS.md 6-A 新增鐵罐（`steel-can`；依據 doc_08），放進情境 `weekday`
- 建立網站：首頁、物品頁、情境頁、依據資料頁、關於頁，共用 `assets/style.css` 和 `assets/app.js`
- 建立資料：33 樣物品、18 份依據資料（doc_01～doc_18，沿用第七週編號）、4 個情境（＝遊戲四關）
- 建立 `AGENTS.md`、`CLAUDE.md`、`templates/`、`tools/check.py`
