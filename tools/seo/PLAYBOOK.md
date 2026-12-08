# 搜尋頁面排程：每次執行的固定程序

雲端排程（每週一、三、五）照這份文件**逐字執行**，每次發佈一批 3 頁「拜拜指南」搜尋頁面。
內容檔格式、代號、檢查器的完整說明在 `README.md` 的「搜尋頁面（guide）」——開工前先把那一節整節讀完。

**任何一步出現這份文件沒寫到的狀況：停下來，不 commit、不 push，在報告裡寫清楚卡在哪。不要自己發明繞道。**

## 絕對不可以

- 不可修改：`tools/check_guides.py`、`tools/guides.py`、`tools/build_html.py`、`tools/site_common.py`、`tools/subset_font.py`、`tools/content/rules/words.json`、`tools/source/**`（事實快照、字型）、`tools/tests/**`、既有的 `tools/content/guide/*.json`、這份 PLAYBOOK、README。檢查不過就改**這次新寫的內容檔**，改不過就標失敗。
- 不可發佈檢查沒過的頁面；不可為了通過檢查刪掉或改寫其他頁。
- 不可 push 到 `main` 以外的分支、不可開 PR、不可 `--force`。
- 不可抄其他網站的文字（查證只看事實與做法，用自己的話寫）。
- 不可自己手打日期、農曆日期或籤詩原文（一律用代號，見下方「寫作規則」）。
- 不可提到任何真實宮廟的名稱、不可暗示與任何宮廟有關。

## 0. 準備

```sh
export PYTHONIOENCODING=utf-8
PY=python3; command -v $PY >/dev/null || PY=python
$PY -m pip install -q pillow fonttools brotli lunar_python pytest \
  || $PY -m pip install -q --user pillow fonttools brotli lunar_python pytest \
  || $PY -m pip install -q --break-system-packages pillow fonttools brotli lunar_python pytest
TODAY=$(TZ=Asia/Taipei date +%F)     # 所有日期都用台灣時間
DOW=$(TZ=Asia/Taipei date +%u)       # 1＝星期一
git status --porcelain               # 必須是空的；不是空的 → 停，報告
git pull --rebase                    # 失敗 → git rebase --abort，停，報告
$PY tools/check_guides.py            # 開工前的基準：必須「通過」；不通過 → 停，報告（不是這次造成的，不要去修）
$PY tools/seo/seo_queue.py verify        # 必須「通過」；不通過 → 停，報告
```

`lunar_python` 一定要裝成功（檢查器靠它核對日期）；裝不起來 → 停，報告。

## 1. 選題

```sh
$PY tools/seo/seo_queue.py next --today $TODAY
```

- 輸出的 `pick` 就是這次要做的題目（最多 3 筆，已依規則排好：可做的 `queued` 裡，`publish_by` 早的先，再看 `priority`）。**照順序做，不要自己換題。**
- 輸出的 `expired` 是已經過了節日、來不及發的題目：每一筆跑 `$PY tools/seo/seo_queue.py mark <slug> expired --reason "超過 expires 未發佈" --today $TODAY`。
- `pick` 少於 3 筆就只做那幾筆；`pick` 是空的 → 跳到第 4 步（只處理 expired 與週報），報告「佇列沒有可發的題目」。

題目欄位：`slug`（檔名與網址，照用）、`type`、`title_hint`（標題方向，可以改寫，但 40 字內、不可和現有頁重複）、`angle`（這頁要回答的問題、和其他頁的分界——**一定要照做**）、`scene`（主按鈕場景，照用）、`facts`（必須用到的節日 id、神明 id、籤號、已核對過的日期）、`related_hint`（延伸閱讀候選）、`event_date`／`publish_by`。

## 2. 每一頁的做法（一頁做完再做下一頁）

### 2-1. 讀資料

1. `README.md`「搜尋頁面（guide）」整節（第一頁之前讀一次即可）。
2. 一個同類型的現有內容檔當**格式**參考（`tools/content/guide/` 裡；看結構，不抄文字）。type 是 festival／birthday 看 `songshen-2027.json`；howto 看 `zhijiao.json`；qian、deity 看 `qiuqian.json`。
3. `facts` 裡每個 id 在快照的資料：`tools/source/facts/festivals.json`（`note`）、`deities.json`（`aliases`、`domain`、`customs`、`birthday_lunar` 的 `note`）、`qian_60jiazi.json`（`poem`、`ganzhi`、`variants`）。快照裡寫「各地不同」「不混列」的地方，頁面也要照樣寫明。
4. `angle` 提到的相關現有頁（例如「和送神頁不同」）：打開那個內容檔看它寫了什麼，**這頁不要重寫同樣的內容**。

### 2-2. 查證（WebSearch）

- 搜 2–4 次，查這頁要寫的習俗、供品、做法、由來是否是台灣民間普遍的說法。優先看政府文化資料、百科、多家媒體一致的說法。
- 只取事實，用自己的話寫；不要照搬任何一段句子或段落結構。
- 各來源說法不一致的地方，寫成「各地各廟不同」「有一說…，也有…」，不要挑一個當定論。
- 查到的國曆日期**不要用**（網路上常有錯）；日期一律用 `facts.dates`。

### 2-3. 寫內容檔 `tools/content/guide/<slug>.json`

照 README 的格式，要點：

| 欄位 | 這次的寫法 |
|---|---|
| `slug`、`type` | 照題目 |
| `title` | 依 `title_hint`，最多 40 字，不能和任何現有頁標題相同 |
| `description` | 40–160 字，帶到日期時用代號 |
| `published`、`updated` | 都填 `$TODAY` |
| `intro` | 80–180 字（上限 200），第一句就回答搜尋的問題 |
| `cta` | `{"scene": 題目的 scene, "text": 最多 12 字}` |
| `dates` | 把 `facts.dates` **原樣**複製進來（key 可以照用）；不需要日期的頁不要寫 `dates` |
| `sections` | 4–5 節，內文合計 800–1300 字（下限 600，全文建議 900–1800） |
| `faq` | 3–5 題，問題要是真的有人會問的 |
| `related` | 只放 `tools/content/guide/` 裡**已經存在**的 slug（`related_hint` 裡還沒發佈的不要放），最多 3 個；沒有合適的就省略 |

**寫作規則（檢查器會擋，違反就會失敗）**

- **日期**：內文、表格、問答裡不可以出現自己寫的國曆月日（`1 月 23 日`、`1/23`、`2027-01-23`）或農曆月日（`正月初五`、`十二月十六`、`三月廿三`）。國曆用 `{{date:<key>}}`／`{{date:<key>:md}}`／`{{date:<key>:mdw}}`；農曆用 `{{festival:<id>:lunar}}` 或 `{{date:<key>:lunar}}`。只寫日不寫月（「初二、十六」「初五」）可以。年份單獨寫（「2027 年」）可以。
- **節日、神明名稱**優先用 `{{festival:<id>}}`、`{{deity:<id>}}`；別名（媽祖、天公、關公等）可以直接寫。
- **籤詩**：籤詩原文只能用區塊 `{"qian": n}` 呈現。內文、問答裡**不可以出現籤詩任何連續 5 個字以上的片段**；解說時用 4 字以內的詞（例如「風雲散」「通大道」）或白話轉述。
- **禁用字**（任何寫法都不行，連否定句也不行）：捐款、樂捐、香油錢、奉獻、功德、捐獻、捐贈、布施、隨喜。注意 `deities.json` 某些 `domain` 有「消災解厄」——這是宣稱效果的字眼，**不可照抄**。
- **宣稱效果**：靈驗、很靈、最靈、保證、包準、改運、轉運、治病、治癒、有求必應、一定會、百分之百、消災解厄、心想事成、比較靈、比較順、比較準——只有前面 4 字內緊接「不、沒、無、非、別、勿、未」才放行（例如「不保證結果」）。最好的做法是根本不寫這類句子。
- **文案紅線**（README「文案紅線」）：不保證結果、不寫付費會讓擲筊求籤比較順；提到蓬萊仙闕時要誠實寫「開在 LINE 裡的線上服務、廟公由 AI 扮演、沒有實體廟宇、和任何宮廟無關」，線上儀式**不能取代**到廟裡或家裡的拜拜；收費說法照 `tools/guides.py` 的 `SCENES[...]["note"]`（上香、擲筊、求籤、參拜曆、選主神不用錢；光明燈點燈付費）。全頁提到產品最多一節，其餘是對讀者有用的內容。
- **健康、求子、考試、姻緣、財運**類：不承諾結果；健康相關一定寫「身體不適請就醫」，求子相關提醒同時尋求醫療專業。
- **真實宮廟**：不寫任何真實廟名（包括當例子）；遶境、法會日期寫「以各廟公告為準」。
- **連結**：站內連結寫 `[文字](features.html#qian)`、`[文字](guide/<已存在的 slug>.html)`；不放外部連結。
- **近重複**：檢查器會比對每一頁（5 字 shingle，Jaccard > 0.20 或包含率 > 0.35 就擋）。同類型（尤其六十甲子籤、主神）不要套固定模板：小標、開場句、結尾段每頁自己寫，共用說法（「各地各廟不同」這類短句）可以，但整句整段重複不行。

**type 別的重點**

- `festival`／`birthday`：第一節用表格或一句話給日期（代號）；講準備（供品、金紙、時段）、由來、常見疑問；說法分歧處寫明。
- `howto`：步驟用 `ol`、清單用 `ul`；一頁只回答 `angle` 那個問題，不要寫成什麼都講的總整理。
- `qian`：第一節放 `{"qian": n}` 區塊；接著逐句白話（不引原句）、整支籤的意思、問事業／感情／家庭／出外／健康等各一兩句參考（健康一律加「身體不適請就醫」）；典故若各家說法不同就寫「各廟解籤附的典故不同」，不要編典故；收尾提醒籤詩是參考、可以再擲筊確認（連到 `guide/qiuqian.html`）。`scene` 是 `qian`。
- `deity`：別名、形象、管什麼（照 `domain`，但改寫成不宣稱效果的說法）、常見拜法與供品、聖誕日期（用 `facts` 裡的節日 id，例如 `{{festival:mazu_birthday:lunar}}`，不寫國曆）；有聖誕頁或其他相關頁時只一句帶過並連過去。

### 2-4. 產生、檢查、修正（最多 3 輪修正）

```sh
$PY tools/build_html.py && $PY tools/subset_font.py && $PY tools/check_guides.py
```

- 退出碼 0 且最後一行是「通過」→ 這頁完成，執行 `$PY tools/seo/seo_queue.py mark <slug> published --today $TODAY`，做下一頁。
- 有「錯誤 <slug>.json：…」→ 照訊息改**這個內容檔**，重跑上面三支。最多修 3 輪。
- 「警告」（全文字數、未來日期）不擋發佈，但字數警告順手修掉。
- `subset_font.py` 印出「字型裡沒有…會退回系統標楷體」是提醒，不是錯誤。
- 錯誤出現在**別的**內容檔、或 `index.html`／sitemap 以外的產出 → 不是這次造成的：刪掉這次所有新內容檔，`git checkout -- docs/`，停，報告。
- 修 3 輪仍不通過 → 放棄這頁：
  ```sh
  rm tools/content/guide/<slug>.json
  $PY tools/seo/seo_queue.py mark <slug> failed --reason "<第一個錯誤訊息，80 字內>" --today $TODAY
  $PY tools/build_html.py && $PY tools/subset_font.py    # 把它從 docs/ 拿掉
  ```
  接著做下一頁（不從佇列補題）。

## 3. 全部做完後的總檢查

```sh
$PY tools/build_html.py && $PY tools/subset_font.py
$PY tools/check_guides.py          # 必須通過
$PY -m pytest tools/tests -q       # 必須全過（pytest 裝不起來就用 $PY -m unittest discover -s tools/tests）
$PY tools/seo/seo_queue.py verify      # 必須通過（發佈的頁都已 mark published）
git status --porcelain
```

任何一個不過 → 不 commit，停，報告。

**檔案變動白名單**——`git status --porcelain` 列出的每一個路徑都必須符合下列其一，否則停、不 commit、報告是哪個檔：

| 路徑 | 允許的變動 |
|---|---|
| `tools/content/guide/<這次 mark published 的 slug>.json` | 新增（`??`），不可是修改既有檔 |
| `docs/guide/*.html`（含 `index.html`） | 新增或修改（新頁會改到其他頁的「延伸閱讀」，屬正常） |
| `docs/sitemap.xml`、`docs/site.css`、`docs/fonts/kai-*.woff2` | 修改 |
| `tools/seo/queue.json`、`tools/seo/log.jsonl` | 修改 |
| `tools/seo/weekly/<今天>.md` | 新增（只有週一） |

可以用這段自動檢查（有輸出＝有白名單外的變動）：

```sh
git status --porcelain --untracked-files=all | awk '{print $2}' | grep -vE \
 '^(tools/content/guide/[a-z0-9-]+\.json|docs/guide/[a-z0-9-]+\.html|docs/sitemap\.xml|docs/site\.css|docs/fonts/kai-[a-z]+\.woff2|tools/seo/queue\.json|tools/seo/log\.jsonl|tools/seo/weekly/[0-9-]+\.md)$'
git status --porcelain tools/content/guide | grep -v '^??'     # 有輸出＝改到既有內容檔 → 停
```

## 4. 週報（只有星期一，`$DOW` = 1）

```sh
SINCE=$(TZ=Asia/Taipei date -d "$TODAY -7 days" +%F)
$PY tools/seo/seo_queue.py summary --since $SINCE
```

寫 `tools/seo/weekly/$TODAY.md`（已存在就不重寫），20 行內，內容：

```markdown
# 搜尋頁面週報 YYYY-MM-DD

- 期間：<SINCE> ～ <TODAY>
- 發佈 N 頁：slug（標題）、…
- 失敗 N 頁：slug——原因、…（沒有就寫「無」）
- 過期 N 頁：…（沒有就寫「無」）
- 佇列剩餘：N 筆（festival a、birthday b、howto c、qian d、deity e）
- 接下來兩次排程預計：slug、slug、…（用 `seo_queue.py next --n 6`）
- 需要人處理：…（失敗的題目要不要改題重排、佇列快用完等；沒有就寫「無」）
```

## 5. Commit 與 push

只有在第 3 步全部通過、白名單檢查沒有輸出時才做。沒有任何變動（沒發佈、沒標狀態、不是週一）→ 不 commit，直接報告。

```sh
git config user.email >/dev/null || { git config user.name "temple-seo-routine"; git config user.email "temple-seo-routine@users.noreply.github.com"; }
git add tools/content/guide docs tools/seo
git commit -m "搜尋頁面（排程）：新增 <slug>、<slug>、<slug>"   # 有失敗／過期就在第二行寫「失敗：slug（原因）」
git pull --rebase
git push origin HEAD:main
```

- `git pull --rebase` 有衝突 → `git rebase --abort`，不 push，報告「rebase 衝突，未 push」，commit 留在本機。
- push 被拒（權限、保護分支）→ 報告「無法 push」與錯誤訊息。**不要**改推其他分支、不要開 PR、不要 `--force`。

## 6. 最後報告（最多 6 行）

```
發佈：slug（標題）、slug（標題）、slug（標題）
失敗／過期：slug——原因（沒有就寫「無」）
檢查：check_guides 通過・pytest N passed・queue verify 通過
commit：<短 hash>
push：成功／rebase 衝突未 push／無法 push（原因）
佇列剩餘：N 筆；下次預計：slug、slug、slug
```

## 補發

手動執行時，指令裡有「補發」兩個字：照這份文件**完整做一批**（最多 3 頁），不管今天星期幾，不多做。週報照第 4 步的規則：只有當天是星期一、而且 `tools/seo/weekly/$TODAY.md` 還不存在時才寫。
