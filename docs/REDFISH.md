# Redfish Client 設計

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
