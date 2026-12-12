# 興租顧 AI｜中興租屋資訊助手

把分散的租屋文章整理成房源資料，經人工確認後保存，依預算與生活需求篩選、收藏及比較。

**[開啟線上版](https://housing.steadyaid.win/)** · [操作說明](USER_GUIDE.md) · [前端串接](FRONTEND_QUICKSTART.md)

> 租屋文章 → 使用 AI Prompt 產生 JSON → 預覽與修改 → 確認存入資料庫 → 篩選比較

### 主要功能

- **匯入房源** 貼上或上傳 AI JSON，先檢查、修改，再確認儲存。
- **條件篩選** 月租、房型、租補、寵物、開伙，以及陽台、網路、飲水機、獨立洗衣機等設備。
- **收藏與比較** 收藏感興趣的房源，勾選 2–4 筆並排比較。
- **資料保存與交接** 保留原始 AI 資料及人工修改，提供 HTTP API、Python 呼叫與 JSON 匯出。

AI 整理步驟使用隊友提供的 Prompt，產生 JSON 後貼入網站即可。

### 本機啟動

需要 **Python 3.10 以上**。下載並解壓專案後，Windows 雙擊 **`START_WINDOWS.cmd`**，首次會自動建立環境及安裝套件。

macOS 可在專案資料夾執行

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m scripts.serve
```

開啟 http://127.0.0.1:8000/，API 文件位於 `/docs`。若連接埠被占用，以啟動視窗顯示的網址為準。

### 技術與資料

**Python · FastAPI · SQLite · HTML / CSS / JavaScript**

房源保存在 `data/housing.sqlite3`，首次啟動會建立空資料庫。範例 JSON 位於 `examples/`。收藏保存在目前瀏覽器。

線上版由自有電腦提供服務，主機需保持開機、連網。目前採共用讀寫，知道網址的人可匯入及修改房源。已設定固定網域的主機可雙擊 `START_DOMAIN_WINDOWS.cmd`。

### 開發與交接

Windows 測試指令

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

- [前端快速串接](FRONTEND_QUICKSTART.md) 與 [完整 API 契約](FRONTEND_HANDOFF.md)
- [固定網域設定](DOMAIN_SETUP.md) 與 [筆電搬移步驟](LAPTOP_SETUP.md)
- [開發紀錄](DEVELOPMENT_LOG.md)
