# costco-price-watch

追蹤 Costco 台灣(costco.com.tw)商品價格。降價時,自動在此儲存庫開 GitHub Issue。

## 運作方式
- `watchlist.json`:觀察清單(以貨號為鍵)。
- `.github/workflows/check.yml`:每 3 小時執行 `python3 costco_watch.py check`,更新價格並 commit 回儲存庫。
- 降價時開 issue `[貨號] Costco 特價: 商品名`(標籤 `price-drop`)。同貨號已有未關閉的 issue 時改為留言。看完後自行關閉 issue,下次降價才會再開新的。
- `docs/index.html`:管理觀察清單的網頁,直接讀寫 `watchlist.json`。

## 通知對象
預設 `@` 儲存庫擁有者。要加成員:Settings → Secrets and variables → Actions → Variables,新增 `NOTIFY_USERS`,值為以逗號分隔的 GitHub 帳號(如 `alice,bob`)。
這些人會被 `@` 並指派到新開的 issue。私人儲存庫中,對方必須先是 collaborator,否則收不到通知,也無法被指派。

## 新增 / 移除商品(不需要 token)
Actions 分頁 → `manage-items` → Run workflow,選 add 或 remove,填貨號。登入 GitHub 的手機也能操作。

## 用 issue 新增 / 移除(不需要 token)
開一則 issue,標題寫 `add 139856` 或 `remove 139856`(可多個貨號,以空白分隔)。
`issue-command` workflow 會處理、留言結果並關閉 issue。只接受擁有者與 collaborator 開的 issue,其他人開的會被忽略。
網頁介面沒有 token 時,按「新增」或「移除」會自動開好這則 issue。

## 網頁介面
用瀏覽器開啟 `docs/index.html`(本機雙擊即可,或啟用 GitHub Pages 指向 `/docs`;私人儲存庫的 Pages 需要付費方案)。
首次使用在「連線設定」填入 `owner/repo` 與 fine-grained token(僅授權此儲存庫,Contents 與 Actions 讀寫)。Token 只存在該瀏覽器的 localStorage。

## 命令列
```
python3 costco_watch.py add 139856
python3 costco_watch.py list
python3 costco_watch.py remove 139856
python3 costco_watch.py check
```
