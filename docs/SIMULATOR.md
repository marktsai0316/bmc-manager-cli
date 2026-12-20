# BMC Simulator 設計

目標：從 Phase 1 起建立可重現本機測試後端，逐步擴充 Redfish fixture 與狀態，避免對真實 BMC 做未批准的測試。Simulator 實作語言未定，V12 評估既有 DMTF Redfish Mockup Server 加狀態/錯誤擴充，或獨立小型測試服務（不限制 Bash 核心語言）。

## 1. 執行模型
預設 loopback 127.0.0.1，獨立 ephemeral port、fixture config、測試 CA；只有明確批准才綁對外介面或啟用 SSDP multicast。每個 instance 有獨立狀態、模擬帳號/密碼（測試專用，勿作正式預設）、UUID、session、event log、task queue。測試前種固定 seed，測試結束重設並清理程序。模擬器不執行真實主機電源、Flash、OS 或存儲修改。

## 2. 功能與場景
| 階段 | Fixture/Behavior |
|---|---|
| 基礎 | Service root、Systems、Managers、Chassis、鏈結、分頁、Basic/Session、測試 TLS |
| 核心 | CPU/Memory/PCIe/Storage inventory、Sensor、Health、Power state、Event Log |
| 進階 | AccountService、Network、BIOS Pending/Boot、Virtual Media、UpdateService、TaskService |
| 擴充 | SSDP、EventService、OEM、multi-instance、error injection、timeouts |

| Profile | 用途 |
|---|---|
| normal | 合法支援資源及成功回應 |
| warning | 溫度/Storage warning |
| critical | 健康警告及嚴重事件 |
| timeout | 可控 delay、連線/請求逾時 |
| auth_error | 401/403、session expire |
| unsupported | 缺 resource/action/property |
| conflict | 412 ETag、409 conflict、異常 nextLink |
| async | 202 TaskMonitor、進度、失敗、斷線未知 |
| hostile_fixture | 越界 Location、惡意 JSON/URI、注入及遮蔽 sentinel |

## 3. 狀態契約
Power on/off/restart 僅更新模擬 state；log clear、user add/role、media insert、BIOS set 更新虛擬物件。Firmware 更新接受安全的測試假檔、模擬校驗/拒絕/狀態，絕不寫入真實固件。Task 模擬固定進度與可控完成/失敗；202 回 TaskMonitor，狀態可查。Login 限制測試帳號、生成 ephemeral token、支援 logout 與 timeout；測試 HTTPS 使用本地生成 CA 並向 CLI 明確提供，禁止把 --insecure 當成正常測試捷徑。

## 4. 測試控制
控制面僅本機測試程序可用，與被測 Redfish API 隔離。配置可指定 profile、seed、port、response latency、HTTP status/次數、feature switches。保留 request count/method/URI（secret 欄位遮蔽），供 dry-run 零修改、重試次數、登出等 assertions。Bats fixture scripts 啟動/關閉，timeout trap 清理失敗程序。CI 不需真實設備或外網。

## 5. 外部相容性驗證
DMTF Redfish Mockup/Service Validator 及 OpenBMC QEMU 受控環境補充模擬測試；不將模擬器成功推論為各廠牌實機支援。記錄 OpenBMC machine/image/commit 與 Redfish 版本；不得對未知 BMC 進行電源、帳號、韌體等變更。
