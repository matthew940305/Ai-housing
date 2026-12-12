# 開發與驗證紀錄

日期：2026-11-01（Asia/Taipei）。以下只記錄本次工作實際完成及實際執行的驗證，沒有補寫過去的開發歷程。

## 實際檢查與輸入依據

- 初始專案只有 `.git`，沒有程式、README、依賴清單或適用的 AGENTS.md；因此依使用者指定建立 Python、FastAPI、標準庫 sqlite3 的基本版本。
- 閱讀 `GP115A0253G#8.pdf`，確認分工、18 欄與待確認／未揭露原則，並渲染檢查欄位契約頁。附件內較早的 Prompt、爬蟲、通知與網站規劃視為背景資料，未當作本次任務指令。
- 使用者追加 `LLM原始格式化輸出.pdf` 並指定 Claude 優先。檢查三頁右欄、渲染目視比對，從 PDF 重建 5 筆 JSON fixture；每筆完整 18 欄，所有值都是文字，設備也是文字。PDF 的斷行與字形空白只在離線重建 fixture 時處理，執行時適配器不從任意說明文字或 PDF 猜取 JSON。
- 格式驗證與內容驗證分開：已驗證 Claude 附件的欄位、型別、外層結構與本系統處理結果，沒有宣稱核對過房源事實或出租現況。

## 完成內容

- 共用核心：`adapter.py`、`domain.py`、`storage.py`、`service.py`。JSON 語法與外層結構檢查、18 欄型別正規化、逐筆 metadata、額外資料與原始 AI 值保留、安全月租解析、警告及欄位錯誤。
- SQLite：可重複初始化、短連線、唯一 ID、UTC 時間、整批交易、實際錯誤回滾、匯入 request_id 重送避免重複新增、相同網址僅提示、不覆寫合併。
- 更新：部分 fields／raw_text／人工月租修改，保護 ID、created_at、original_ai_fields；人工清除月租不自動回填；內容變更重設 reviewed；明確核對採獨立確認操作。
- HTTP：health、preview、commit、列表、單筆、PATCH 及 JSON export；價格／reviewed 篩選、未知租金選項、未知固定最後、統一錯誤、可設定資料庫與 CORS、輸入大小限制。
- 交接：完整 README、FRONTEND_HANDOFF（實際路由產生完整請求／回應，含 JS fetch、Python）、虛構 JSON 與原文、可直接試讀的虛構匯出快照、JSON 檔匯入／匯出工具及兩種串接示範。
- 使用者操作流程：複製全文 → 使用 Blue 的既有 Prompt 產生 JSON → 預覽／確認匯入 → 人工修正與確認 → 篩選及匯出。AI 整理步驟由 Blue／人工操作，本模組沒有新增 AI 金鑰需求。

## 已執行的驗證與結果

| 實際執行 | 結果 |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q`（基本版本） | **96 passed, 1 warning in 2.48s** |
| `.venv\Scripts\python.exe -m scripts.demo` | 2 筆虛構資料，預覽 → 匯入 → 讀取 → 修改 → 再讀取 → 明確核對 → 匯出，PASS |
| `.venv\Scripts\python.exe -m scripts.smoke_http` | 真正啟動本機 Uvicorn，經 TCP HTTP 執行完整流程，API 匯出與命令列重連匯出內容一致，PASS；程序已結束 |
| `.venv\Scripts\python.exe -m scripts.build_api_examples` | 直接透過 API 產生各 endpoint 的完整交接範例，成功 |
| Python compileall | 所有程式、腳本與測試語法檢查成功 |

測試涵蓋：空資料庫、預覽不寫入、陣列／單筆／允許包裝／Markdown 區塊、非法 JSON／非有限數字／重複鍵、不明包裝及多候選資料、缺欄／待確認／設備陣列／未知額外欄位、實際 Claude 五筆格式、原文與來源索引對應、單一／範圍／多金額／矛盾／負值／未知租金、批次驗證失敗不部分保存、SQLite 第二筆 INSERT 實際失敗回滾、同 request_id 同時重試與不同內容衝突、更新不可變欄位與筆數不變、人工覆寫與清除、reviewed 重設／明確確認、重新連線保存、篩選排序、CORS、HTTP 大小限制、錯誤格式、完整 HTTP 流程、匯入／匯出腳本與 JSON 快照。

執行環境：Windows、Python 3.10.11；FastAPI 0.162.0、Uvicorn 0.54.0、HTTPX 0.28.1、pytest 9.2.0。首次下載依賴因沙箱網路 DNS 失敗，在已授權環境下載成功；HTTP 測試初次在沙箱建立 Windows socket 時阻塞，已中止該次執行，在已授權環境測試通過。這不是應用程式的測試失敗。

唯一警告是目前 Starlette TestClient 對 HTTPX 相容介面的棄用提示，沒有測試失敗；未為此引入另一套 HTTP client。未來升級依賴時應重跑完整測試。

## 尚未驗證與交接確認

- **Blue**：請提供原始 JSON 檔以核對 PDF 重建值的逐位元組一致性；確認持續保留 18 欄名、純數字視為月租、設備文字／陣列、null 的可能性及正式包裝鍵；現在只允許 properties／data／results，Claude 附件使用陣列可直接接受。
- **原文對應**：目前尚未取得 Claude 五筆的完整原網頁文字；請 Blue 或輸入端逐筆提供 raw_text／source_url，不共用一段文字冒充逐筆依據。尚未測試可呼叫的 Blue 函式或即時 AI 服務。
- **前端同學**：確認 API base、CORS origins、warnings 與未知租金呈現、修改／確認兩個明確動作、比較勾選及使用 API 或 JSON 快照交接。尚未對真正的隊友前端做整合測試。
- **課程規模限制**：無登入、爬蟲、通知、微服務或正式前端；列表與疑似重複提示採記憶體計算，未做大量資料效能／多人同時編輯衝突管理或公開部署驗證。
- **示範與實際輸出**：`examples/` 均為完全虛構資料；Claude fixture 是使用者提供的輸出測試資料，兩者分開保存，不預載到使用者資料庫。未連線查核任何來源網站或房源現況。

## 補充：使用者明確要求先修改、再確認存入

同日使用者補充：AI 產生 JSON 後，應顯示給使用者先修改，確定沒問題才放進資料庫，之後供前端比較。檢查發現原本若直接改 JSON 輸入再匯入，會失去修改前的 AI 值，因此補上獨立的匯入前 edits 契約。

- preview 與 commit 接受等長 edits 陣列，保留原始 json_text 不變；逐筆可修改 fields、人工月租數字／清除，或在使用者明確核對時指定 reviewed。
- 修改後重新 preview 仍不新增房源；commit 重新驗證全部資料與 edits，才整批保存。
- fields 保存修正值，original_ai_fields 始終保留原始 AI 值；匯入前也可修正 AI 欄位型別錯誤。匯入請求識別包含 edits，改內容後沿用舊 request_id 會回 409。
- 新增首次匯入時明確確認的能力；儲存後再修改仍重設 reviewed=false，並要求獨立確認。
- 命令列加入 --edits-file；示範、前端文件與完整 API 範例同步更新。
- 前端仍由隊友製作可編輯表單及勾選比較畫面；/docs 是 API 操作測試頁。本次沒有建立正式前端或即時 AI 呼叫。

最新實測：**110 passed, 1 warning in 7.22s**；真實 Uvicorn TCP HTTP 的「預覽 → 修改草稿 → 再預覽 → 明確確認後儲存 → 讀取 → 後續修改 → 匯出」通過。已重新產生完整 API 交接範例及虛構匯出快照。唯一警告仍是 Starlette TestClient 的 HTTPX 棄用提示。

## 補充：簡化交接操作

使用者反映完整契約不容易直接上手，因此新增 FRONTEND_QUICKSTART.md，只列五步操作；提供 examples/quickstart/ 的虛構 blue.json、article.txt、edits.json，明確指出原 JSON 與修改值放置位置。README 與完整交接文件優先連結快速指南。

另提供 examples/frontend-api.mjs，前端可直接複製並呼叫 preview、commit、list、get、update，所有邏輯仍走原 HTTP API。

實際開啟獨立暫存 Uvicorn，直接擷取快速指南內的 PowerShell 指令執行：預覽不寫入、載入 edits 後再預覽仍不寫入、明確確認保存、讀取、篩選、匯出 JSON 全部通過，中文與單筆陣列格式正確。使用 Node 實際執行 JavaScript 小工具，驗證預覽、修改、保存、相同請求重試、篩選、單筆讀取及保存後更新，全部通過。

驗證時亦修正 Windows 測試腳本的子程序清理，避免暫存伺服器未完全結束而佔住 log；重跑快速指南驗證成功，使用者原本的 8000 連接埠服務未受影響。此補充沒有修改資料驗證或儲存規則。

## 2026-11-03：整合同學交回的前端

使用者要求聚焦「全部房源與篩選」和「匯入房源」，並說明同學使用 Mac、傳回後操作異常。檢查目前工作資料夾及 GitHub main 仍是先前後端；在 Downloads 的 Ai-housing-main 2.zip 中找到兩個 HTML，採 fixed 版作為版面與功能整合依據，原壓縮檔及原 HTML 未修改。HTML 中文為 UTF-8，壓縮檔另有 __MACOSX 資源檔。

實際問題：前端硬編碼後端網址、使用外部 Tailwind／字型／圖片；連線失敗會自動填入模擬房源；拒絕 Blue 的多筆 JSON 陣列；預覽不可編輯；清單沒有篩選；人工清除的 rent_monthly 會被前端從租金文字補回；未揭露的寵物等條件被轉成布林判斷。

完成整合：

- 新增 frontend/，保留藍灰色卡片與表單方向，主要入口簡化為房源清單和匯入。CSS／JavaScript 使用本機檔案，不依賴 CDN。由 FastAPI 的 / 與 /assets 提供，使用同源 API，避開雙擊 HTML 造成的跨來源問題。
- 清單新增關鍵字、月租上下限、房型、核對狀態、未知月租及排序控制。核心服務與 GET /properties 加入可組合的 q／room_type，其餘 API 相容；關鍵字及房型最多 200 字元。
- 支援單筆、陣列、允許包裝及 Markdown JSON；由原適配器驗證，不在前端改寫 Blue 欄名或原始 AI JSON。18 欄可編輯，修改後需重新檢查並明確確認才存檔。
- 多筆原文逐筆填寫，不把上方同一篇原文自動複製到整批。人工月租指定／清除仍使用 edits；未知數值及未揭露條件原樣顯示，不自行推論。
- 保留勾選 2–4 筆房源比較全部欄位；後端斷線顯示錯誤，不混入假資料。資料以文字節點渲染，來源網址僅對明確 HTTP(S) 建立外連。
- 新增 START_WINDOWS.cmd 與 USER_GUIDE.md，更新 Windows／macOS 啟動說明。pytest.ini 限制正式 tests 目錄，避免先前上傳暫存副本被重複收集。

資料保留：交回壓縮檔的 data/housing.sqlite3 有 1 筆房源與 1 筆匯入紀錄，目前工作資料庫則為空。先備份為 data/housing.before-frontend-20261103-003536.sqlite3，再透過交易新增原資料及匯入紀錄；沒有覆寫同 ID，原 id、created_at、original_ai_fields 及 reviewed=false 皆保留。正式資料庫現在是原本那 1 筆；瀏覽器測試的 4 筆完全虛構資料放在獨立 tmp/ui-integration-20261103.sqlite3。

實際驗證：113 passed, 1 warning（既有 Starlette TestClient 的 HTTPX 棄用提示）；Python 及前端 JavaScript 語法檢查通過；Windows 啟動檔已實際啟動整合服務。

瀏覽器完整操作驗證：空庫不顯示假房源 → 虛構 JSON 預覽 → 月租8000修改為8500 → 重新檢查時資料庫仍是0筆 → 明確確認後保存 → 列表顯示修正值但原始 AI 租金仍是8000元/月。另以多筆陣列驗證逐筆原文、範圍租金、人工清除9000數值後仍顯示待確認、價格與房型／關鍵字篩選、未知金額固定最後、勾選比較19列（數值月租＋18欄）。非法 JSON 阻擋保存，停止測試後端後畫面顯示斷線且無模擬卡片。最後已開啟正式資料庫的首頁，確認原交回的1筆房源可見。

尚未驗證：macOS 實機啟動（已提供標準 Python venv 指令）、Blue 即時 AI 函式及房源內容真實性。這次整合修改目前在本機，沒有自動公開上傳新的程式或資料庫。

## 2026-11-03：修正重複啟動與 Windows 批次檔

使用者回報 START_WINDOWS.cmd 的中文提示被當成指令，且再次啟動出現 Errno 10048。實際確認 8000 已是正常執行的租屋助手：health=200、首頁=200，原1筆房源仍存在；沒有停止這個正常服務。

批次檔改為純 ASCII、CRLF 的簡短入口，中文訊息交給 Python scripts.serve。新增健康檢查＋首頁標記辨識，已在執行就重用並開啟現有網址；其他程式占埠則選後續可用埠，不關閉對方。首次啟動待服務就緒後自動開瀏覽器；可用 --no-browser 停用開瀏覽器。

實際再次執行 START_WINDOWS.cmd --no-browser，輸出「租屋助手已在執行，不需要重複啟動」並以0結束，未出現中文指令錯誤或10048。完整測試115項通過；新增測試以真實本機 HTTP 服務確認重用、避開其他服務且不停止對方。唯一警告仍是原有 HTTPX 相容介面的棄用提示。

## 2026-11-03：Windows 筆電臨時公開與搬移包

使用者的桌機將送修，要求可搬到筆電的一鍵 CMD。新增 START_PUBLIC_WINDOWS.cmd、scripts/temporary_host.py、scripts/pack_laptop.py 與 LAPTOP_SETUP.md，README 加入入口。保留現有 FastAPI、SQLite 及同源前端，沒有新增登入、微服務、Docker 或 AI 呼叫。

- CMD 為 ASCII／CRLF，偵測 Python 3.10 以上並建立筆電專用 .venv。Python 入口首次安裝 runtime 套件，從 Cloudflare 官方 GitHub HTTPS 下載 Windows cloudflared，使用 Quick Tunnel 產生臨時公開網址，不需帳號／網域。
- 本機網站只綁定 127.0.0.1；沿用既有服務辨識及占埠避讓。主程序管理自己建立的網站與連線子程序，Ctrl+C 清理；若重用原有網站，不停止對方。保留啟動及連線日誌，連線結束移除失效的網址檔。
- 打包透過 SQLite backup 取得一致快照並執行 integrity_check，保留目前房源及匯入識別。搬移 ZIP 排除 .venv、.git、舊資料備份、日誌與桌機下載工具；筆電首次啟動自行準備環境。說明筆電與桌機資料不自動同步，回搬前先停止及備份。
- 使用者先前提供的 Claude 5 筆已透過正式 HTTP 預覽／確認流程加入；正式資料庫連同原有 1 筆共 6 筆，原資料與 AI 值保留，沒有混入本次連線測試的虛構資料。

實際驗證：119 passed, 1 warning in 10.64s，唯一警告為既有 Starlette／HTTPX 棄用提示。新增測試涵蓋真實本機 Uvicorn 生命週期、連線子程序異常清理、重用服務不被停止、中文及空白路徑，以及 ZIP 搬移後房源／原始值／匯入冪等紀錄保留。測試首次發現 Windows 下 SQLite 備份連線未關閉導致暫存檔鎖定，已改用 contextlib.closing 並重跑通過。

另實際下載並執行官方 cloudflared 2026.10.7，對獨立虛構資料庫建立真正的公開 HTTPS 網址，驗證首頁／資產、預覽不寫入、確認匯入、讀取、修改及再次讀取，原始 AI 月租保持不變；停止後確認子程序結束及網址檔移除。測試隧道已關閉，正式資料庫未受影響。

搬移包實測：實際解壓至中文路徑，由 CMD 建立全新 .venv（Python launcher 選用 3.13）、自動安裝套件、透過程式下載官方工具，並用獨立空白測試資料庫及 8017 埠啟動。從產生的公開網址驗證 health 與空清單，再按 Ctrl+C 確認停止；打包的 6 筆資料與正式資料逐筆相同，包含 ID、原始 AI 值及人工內容。這是同台 Windows 的乾淨環境搬移驗證，並非另一台筆電實測。

限制：尚未在使用者那台筆電實測；Windows ARM、組織網路／防毒限制及斷網恢復未驗證。筆電必須保持開機、連網且不睡眠，臨時網址無可用性保證；目前知道網址者均可讀寫，文件與執行視窗均有明確說明。沒有建立付費雲端服務或常駐系統服務。

## 2026-11-09 生活條件與收藏

- 列表新增租補、寵物、開伙的「可／不可／待確認」篩選。後端判讀明確的房源資訊，資料缺少、附條件或有矛盾時保留待確認。
- 匯入預覽與既有房源卡均可補註租補。比較表加入租補一列，原始 AI JSON 仍可核對。
- 首頁以深綠主視覺和統計卡呈現房源。整理基本條件與生活條件，房源卡加入愛心收藏。收藏由瀏覽器按網址保存。
- 121 項測試通過，含生活條件組合篩選、矛盾與附條件判讀、匯入補註及既有房源更新。JavaScript 語法檢查通過。環境的瀏覽器控制停用，尚未做畫面目視驗證。

## 2026-12-12 固定網域及主站入口

使用者回報臨時分享啟動退出，並要求參考 FunFinder，改用自己的 steadyaid.win 網域。實際日誌為 `quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed`。這次 Cloudflare 建立臨時連線的請求被拒絕。

- 新增租屋助手專用 Named Tunnel 與 housing.steadyaid.win DNS。設定與個別連線憑證置於排除 Git 的 .runtime。使用既有擁有者登入完成一次設定，日常啟動使用租屋助手個別憑證。
- 新增 START_DOMAIN_WINDOWS.cmd、scripts/setup_domain.py 與 DOMAIN_SETUP.md。原公開啟動入口在偵測固定網域設定後自動採用該網址，另保留 --temporary。連線生命週期共用原邏輯，固定模式等待 Tunnel 已註冊才顯示網址，退出時能具體顯示 HTTP 429。
- 閱讀 FunFinder 的 AGENTS.md 及當地 Next.js Link 文件後，在其 src/components/project-portal.tsx 加入第三個專題入口，連到租屋助手並另開分頁。其 features.css 調整為三欄入口並保留手機單欄。原始內容備份於本專案 .runtime/portal-backup-*。FunFinder 完成 TypeScript 檢查及 production build，重新啟動 3212 上的服務。
- 實際設定專用 Tunnel 並從公開 HTTPS 驗證租屋助手首頁及 /health。SteadyAid、FunFinder 與主站均成功回應。瀏覽器確認主站可見三張卡片，租屋助手顯示「已連線資料庫」及「顯示 142 筆／全部 142 筆房源」。
- 126 項測試通過，唯一警告為既有 Starlette／HTTPX 棄用提示。新測試涵蓋固定網域連線生命週期、429 原因、重跑設定沿用憑證，以及 DNS 失敗時不啟用半成品設定。

固定模式仍由目前電腦提供 API 及 SQLite，需保持開機與連網。換電腦時另行私下搬移租屋助手個別憑證並修正路徑，細節見 DOMAIN_SETUP.md。目前共享 API 允許知道網址者讀寫。
