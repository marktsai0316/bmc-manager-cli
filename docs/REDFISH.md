# Redfish Client 設計

Phase 6 電源操作與事件記錄的命令及限制見 [CLI](CLI.md)，本機驗證見[模擬器教學](SIMULATOR.md)。

## 0.6.0-dev.1 連線與驗證

參考 [DMTF DSP0266 1.16.0](https://redfish.dmtf.org/schemas/DSP0266_1.16.0.html)。測試服務回報 1.16.0，尚未進行完整協定相容性認證。

| 命令 | 行為 |
|---|---|
| `-H HOST redfish root` | 取得 HTTPS Service Root |
| `-H HOST diag redfish` | 確認 Service Root 有 RedfishVersion |
| `-H HOST redfish get URI` | 查詢及彙整 Members，最多 32 頁 |
| `-H HOST -u USER redfish post URI --data FILE` | 送出 JSON 物件 |
| `-H HOST -u USER redfish patch URI --data FILE` | 先讀取 ETag，使用 If-Match |
| `-H HOST -u USER redfish put URI --data FILE` | 另要求 Allow 明列 PUT |
| `-H HOST -u USER redfish delete URI` | 先讀取 ETag，確認後刪除 |

- 支援 `--port`、`--ca-file`、`-o json`、`-t` 及 `--retry 0..5`。預設 443、連線 5 秒、單次請求 30 秒、唯讀 429/503 最多重試 2 次。curl 不跟隨重新導向，不使用代理。URI 必須以 `/redfish/v1/` 開頭；伺服器提供的絕對連結必須同來源。回應與合併集合上限 4 MiB。
- 未指定使用者時匿名查詢。指定 `-u` 預設透過 SessionService 登入，亦可明確指定 `--auth basic`。預設隱藏輸入密碼。唯讀命令可用 `--password-stdin` 由非終端管線輸入單行密碼。可用 `-d ALIAS` 讀取主機、連接埠與 CA 路徑，明確指定的 `--ca-file` 優先。設備的憑證 ID 不會自動用於登入，請用 `-u USER`。Session 過期時唯讀最多重新登入一次。若登出失敗，設備端的工作階段可能仍有效。
- 寫入需互動終端，確認前會顯示方法、主機、路徑和資料大小。請先加入 `--dry-run` 預覽。預覽仍可能建立及登出認證工作階段、讀取 ETag，但不送出目標變更。請勿在 URI、資料檔或參數放入秘密。JSON 檔上限 1 MiB。412 不重送，202 按 Location 最多輪詢 10 次。逾時後先查詢狀態，勿直接重送。
- 使用 [curl](https://curl.se/docs/manpage.html) 的 header_json 與 jq。本機已驗證 curl 8.18/8.23 和 jq 1.8.1/1.8.2。尚未實作完整 Message Registry、外部 schema、非同步任務持久化或通用 action/tree 命令。以下為完整設計目標。

規格參考 DMTF [Redfish](https://www.dmtf.org/standards/redfish)（DSP0266）；實作時固定已驗證的規格/schema 版本。每台設備的能力以其實際回應為準。

## 1. 客戶端責任
curl 為 HTTPS transport，jq 處理 JSON。協定層統一 `request(method, relative_uri, body_ref, context)`、auth/login/logout、discover、collect_pages、resolve_action、wait_task；不得直接輸出未遮蔽秘密。CLI 將錯誤轉成統一 exit code。Basic/Session 由 capability 與明確設定決定，偏好 Session；TLS 驗證持續開啟。

## 2. Resource discovery
以 /redfish/v1/ 為 service root。根據 Systems、Managers、Chassis、AccountService、UpdateService、TaskService、SessionService、EventService 等實際 link 尋找集合；依 Members 與 Members@odata.nextLink 走分頁，不假設固定 member ID。多 Systems/Managers 設備要求明確選擇或完整列出；寫入時不預設任選第一台。
URI 正規化、同 origin 檢查、最大深度/頁數、visited set，拒絕任意 scheme、跨主機、userinfo 及循環 reference。schema 及 capabilities cache 按裝置、版本、TTL 管理。不要把所有 OEM link 當作可執行動作。

## 3. Resource/Module mapping
| 模組 | 探索資源 |
|---|---|
| system/inventory | Systems、Processors、Memory、PCIeDevices、EthernetInterfaces、Bios、Storage；Chassis 補充資訊 |
| bmc | Managers、ManagerNetworkProtocol、EthernetInterfaces、Manager reset action |
| power/sensor | Systems PowerState/Reset、Chassis Sensors、PowerSubsystem/ThermalSubsystem 或舊版 Power/Thermal |
| health | Status.Health/HealthRollup/State（未知不當 OK） |
| log | 實際 Managers/Systems/Chassis LogServices、Entries、ClearLog action |
| firmware | UpdateService、FirmwareInventory、實際 HTTP push/simple update/其他宣告介面 |
| network/user | Manager EthernetInterfaces、NetworkProtocol、AccountService Accounts/Roles |
| boot/bios | Systems Boot、Bios、Settings、AttributeRegistry、ResetBios |
| storage | Storage、Controllers、Drives、Volumes |
| media | Manager/System VirtualMedia 及 InsertMedia/EjectMedia |
| task/event | TaskService/TaskMonitor、EventService；事件訂閱需生命週期與安全另行設計 |

如資源鏈結或 Action 不存在或無權限，回 unsupported/permission denied。對 OEM 僅由受信映射擴充。

## 4. 請求與錯誤
- GET、POST、PATCH、DELETE，PUT 僅資源宣告支援。明確 Accept/Content-Type，限制 response 大小，解析 header/body 分開。
- 連線逾時 5s、請求 30s、唯讀暫時性錯誤 2 次遞增等待（2s 起、受 Retry-After 及上限約束）。
- HTTP 2xx 檢查語義、202 解析 TaskMonitor/Location 並追蹤；204 成功無 body。401→4、403→5、404 依 capability/未知 URI 判斷 6 或 11、409/412→11 衝突、429/503 僅唯讀有界重試；curl 網路/TLS/timeout 分別映射 3/10/7。
- 讀取 ETag，必要修改送 If-Match；412 要重讀及由使用者重新確認，不盲覆蓋。
- 不自動跟隨跨 origin redirect。Token/密碼不進 argv/env/log；TLS 規格見 SECURITY。
- 解析 Redfish error、ExtendedInfo / Message Registry，傳回 safe message ID、severity、原因及建議；不記完整敏感 body。

## 5. Session / Task lifecycle
透過 SessionService 找到 Sessions collection；使用 HTTPS POST 帳密。擷取 X-Auth-Token 與 Location，驗證同 origin 後才接納；後續請求使用該 token；正常或取消結束時嘗試 DELETE session。禁止跨裝置重用。過期時唯讀可重新登入一次；寫入不自動重送。不保證設備端在網路中斷時立即登出。
Task 記錄 remote URI、目標、狀態、進度、message ID、開始/更新時間；支援 bounded polling，必要時遵守 Retry-After。Timeout 後表示 unknown，提供明確 status 查詢，不聲稱 task 已取消。只在設備宣告取消能力時才呼叫，仍須確認。

## 6. Generic API
`redfish get/post/patch/put/delete/action` 收相對合法 URI、明確 --data file（JSON）及必要 target。tree 遵守 visited set、深度、頁面/總量上限；schema 不自動從外部 URI 下載。寫入原生 API 不得繞過確認或 audit。Raw 輸出受安全規則限制。具體相容性依 [TESTING.md](TESTING.md)。
