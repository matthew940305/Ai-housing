# 固定網址 housing.steadyaid.win

這個專案使用專用 Cloudflare Named Tunnel，網址為 https://housing.steadyaid.win/。

## 日常開啟

雙擊 `START_DOMAIN_WINDOWS.cmd`，等待視窗顯示公開網址。電腦須保持開機、連網及避免睡眠。按 Ctrl+C 停止本次租屋助手分享。

`START_PUBLIC_WINDOWS.cmd` 在找到本機固定網域設定後，也會使用相同網址。若要測試隨機臨時網址，可在 PowerShell 執行 `.\START_PUBLIC_WINDOWS.cmd --temporary`。

房源存於 `data/housing.sqlite3`。固定網址可供同學查看、匯入、修改及比較房源。

## 為什麼舊的臨時網址失敗

2026-12-12 的日誌顯示 `quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed`。Cloudflare 建立臨時網址時拒絕了該次請求，連線程式因此退出。新版會直接顯示 HTTP 429 與處理方式。

## 第一次設定或換電腦

目前主機以擁有者既有的 Cloudflare 登入憑證建立租屋助手專用 Tunnel，並新增 `housing.steadyaid.win` 的 DNS。日常啟動使用此 Tunnel 的個別憑證。

- `.runtime/domain-settings.json` 保存網域、Tunnel ID 與憑證檔位置。
- `.runtime/housing-tunnel-credentials.json` 是租屋助手連線憑證，請私下保管。
- `.runtime/domain-tunnel.json` 是啟動時依實際本機連接埠產生的路由。
- `.runtime/tunnel.log` 與 `.runtime/server.log` 記錄連線與網站啟動問題。

以上檔案均排除 Git 及一般搬移 ZIP。若要換電腦，請停止原主機的租屋助手，再私下複製租屋助手的憑證，並修正新主機 `domain-settings.json` 裡的絕對路徑。請在新主機啟動前確認設定。房源另外透過 `data` 資料夾搬移。

擁有者需要重新設定時，先完成 `cloudflared tunnel login`，再執行

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.setup_domain --hostname housing.steadyaid.win
```

重跑會使用本專案保存的 Tunnel 憑證。遇到同名但不同指向的 DNS 時，設定會停止並要求檢查現有記錄。

目前租屋助手的讀寫 API 為共享操作，知道網址的人可以匯入及修改資料。

Cloudflare 官方說明

- https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/dns/
- https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/
