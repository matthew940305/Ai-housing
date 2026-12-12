# 搬到 Windows 筆電：臨時公開網址

## 你只要做這幾步

1. 把 `exports/ai-housing-laptop.zip` 複製到筆電。
2. 按右鍵「全部解壓縮」，放在例如 `文件\ai-housing`。不要在 ZIP 裡直接執行。
3. 筆電需要 **Python 3.10 以上（建議 64 位元版）**。若沒有，從 https://www.python.org/downloads/windows/ 安裝，勾選 **Add python.exe to PATH**。這個搬移包適用 Windows Intel／AMD 筆電；ARM 筆電尚未驗證。
4. 進入解壓後的 `ai-housing`，雙擊 **`START_PUBLIC_WINDOWS.cmd`**。
5. 首次會建立這台筆電的 Python 環境、安裝套件，並準備 Cloudflare 連線工具；請保持連網並等候。
6. 視窗出現「把這個網址傳給同學」後，複製下方 `https://……trycloudflare.com` 網址。它也會自動開啟瀏覽器，並暫存在 `.runtime/public-url.txt`。

同學直接開網址，就能使用房源清單、篩選、比較、匯入、預覽與修改後確認保存。不用安裝 Python，不用填你的 IP，也不需要登入 Cloudflare 或設定路由器。

**使用期間筆電必須開機、連網，且不要進入睡眠。** Windows「設定 → 系統 → 電源與電池」可調整接電時的睡眠時間；闔蓋也可能使服務停止。

停止時在主視窗按 **Ctrl+C**。程式會停止這次建立的公開連線及網站；若網站原本已獨立執行，只停止公開分享，不關掉原網站。請優先使用 Ctrl+C，而非直接強制關閉視窗。

如果接著出現 `Terminate batch job (Y/N)?`，輸入 **Y** 再按 Enter 即可。

再次雙擊會取得新網址，請重新傳給同學。短暫連不上可稍候刷新；持續失敗時看視窗或下方日誌。這是課程測試用的臨時網址，沒有持續可用保證。

## 房源會放在哪裡？

- `data/housing.sqlite3` 是房源資料庫。搬移 ZIP 包含打包當下的完整一致快照，保留 ID、原始 AI 值、人工修改及匯入紀錄。
- 筆電後續新增及修改會存入**筆電這份資料庫**，停止分享不會清空。桌機與筆電不會自動同步。
- 回搬時先停止兩邊網站，再備份兩邊 `data`，最後把筆電的 `data/housing.sqlite3` 複製回桌機。不要在兩邊分別新增後直接覆蓋，否則會遺失另一邊的新增資料。
- 不要把 `.venv` 從桌機搬過去；它必須由筆電重新建立。此 ZIP 已排除 `.venv`、Git 紀錄、暫存日誌與歷史資料庫備份。
- ZIP 含房源資料，請私下傳送，**不要把搬移 ZIP 或資料庫上傳公開 GitHub**。
- 如果自行設定過 `HOUSING_DB_PATH`，啟動器會沿用該變數；一般使用請不要設定，才會使用這裡的 `data/housing.sqlite3`。

目前沒有登入／權限管理，**知道公開網址的人可以讀取、匯入及修改房源**。請只把網址分享給專題同學。

## 發生問題時

| 狀況 | 處理方式 |
|---|---|
| 顯示找不到 Python | 安裝 Python、勾選 PATH，再重新雙擊 |
| 從別台電腦搬來的環境啟動失敗 | 只刪除專案中的 `.venv` 資料夾，再啟動；保留 `data` |
| 網址沒有產生／工具下載失敗 | 確認可連外網及 GitHub，查看 `.runtime/tunnel.log`，稍後重試；學校網路可能擋連線 |
| 本機網站啟動失敗 | 查看 `.runtime/server.log` |
| 8000 被占用 | 自動重用已啟動的租屋助手，或改用下一個可用埠，不需要自己停止其他程式 |
| 同學突然連不上 | 確認筆電未睡眠及主視窗仍執行；重啟後傳送新網址 |
| 只想自己離線看既有房源 | 雙擊 `START_WINDOWS.cmd`；首次安裝套件仍需要連網 |

不需要管理員權限，不會自動修改 Windows 防火牆，也不會安裝常駐服務。若 Windows 防毒或組織政策攔截下載的程式，依實際訊息處理，不要關閉整體防毒保護。

## 之後重新製作搬移包

在原專案資料夾執行：

```powershell
.\.venv\Scripts\python.exe -m scripts.pack_laptop
```

產生 `exports/ai-housing-laptop.zip`，包含當時的程式、文件、測試及目前資料庫。Python 環境及 Cloudflare 工具會由筆電首次執行時建立／下載，不打包桌機的執行環境。使用 SQLite backup 建立快照，可在網站執行時打包；打包後新增的房源不會自動補進 ZIP。

## 技術說明與來源

主入口使用 `scripts.temporary_host`：網站只綁定 `127.0.0.1`，透過 Cloudflare Quick Tunnel 對外分享；前端及 API 共用同一網址。連線使用 HTTP/2。工具存放 `.tools`，日誌存放 `.runtime`，均排除 Git。以明確空設定檔避免筆電現有 Cloudflare 設定影響臨時分享。首次下載透過官方 GitHub HTTPS，未另外實作供應商簽章驗證。

官方文件（2026-11-03 查閱）：

- https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ （臨時網址、不需帳號／網域、停止後失效及使用限制）
- https://developers.cloudflare.com/tunnel/downloads/ （Windows 官方下載來源）
