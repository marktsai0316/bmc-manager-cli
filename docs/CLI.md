# bmcmgr 命令參考

## Phase 8.4 Virtual Media

| 命令 | 用途 |
|---|---|
| `media list` | 列出光碟機、媒體類型與掛載狀態 |
| `media status` | 另顯示檔名、寫入保護、連線方式與健康 |
| `media insert --url https://media.example.test/os.iso [--dry-run]` | 模擬掛載唯讀 ISO |
| `media eject [--dry-run]` | 模擬卸載 |
| `health media` | 查詢光碟機健康，亦納入 `health` |

使用 `-d ALIAS` 指定設備，支援 `-o table` 和 `-o json`。查詢要求單一提供 VirtualMedia 的管理控制器。寫入限 `127.0.0.1` 的本機模擬器 CD1。URL 只接受 HTTPS、一般主機名和簡單 ASCII 路徑，不接受帳密、查詢字串、片段或百分比編碼。不要將機密放進命令列。

預覽只讀取資源，不接受登入選項。已掛載時不能覆寫，空機不能卸載（結束碼 6）。寫入須在終端確認動作與主機，使用 If-Match 檢查版本，完成後回讀。稽核輸出至 stderr，省略 URL。斷線或逾時先查 `media status`。詳見[模擬測試](SIMULATOR.md)。

## Phase 8.3 Firmware 模擬更新

`firmware update --target bmc --file simulator/firmware/bmc.bin --wait` 適用於本機 Redfish 1.16.0 模擬器。BIOS 目標使用 `--target bios` 與 `simulator/firmware/bios.bin`。必須在 `--dry-run` 和 `--wait` 中擇一。預檢不會建立工作。

`--wait` 會核對模擬器標記、廠商、型號、檔案 SHA256、版本、UpdateService、TaskService 和執行中工作。每次只允許一個韌體更新。使用互動終端依序確認目標元件與主機，管理員模式需加入 `-u tester` 或其他 Administrator 帳號。不可使用 `--yes` 或 `--password-stdin`。模擬器專屬介面只接收目標、版本與指紋，`Uploaded` 固定為 false。程式不呼叫實機更新介面。

使用 `--interval` 和 `--wait-timeout` 控制輪詢，預設分別為 2 秒與 300 秒。確認提示、工作進度、稽核及關聯識別碼送至 stderr。`-o json` 的最終結果位於 `results[0].data`。中斷追蹤不會停止更新工作，韌體工作不接受取消。

| Status | 意義及處理 |
| --- | --- |
| `preview` | 只完成預檢，未建立工作 |
| `Verified` | 工作 Completed，回讀的 `ObservedVersion` 與 `NewVersion` 相符，回傳 0 |
| `Failed` | 工作失敗，查看 `Message`，回傳 11 |
| `Mismatch` | 工作完成但回讀版本不符，回傳 11 |
| `Unknown` | 無法確認結果。斷線回傳 3，等待逾時回傳 7，無法驗證回應時可回傳 11 |

若無法取得 `TaskId`，先查 `task list`。已知 ID 時可用 `task wait ID` 繼續追蹤，再查 `firmware inventory` 核對版本。`firmware status` 的 `ActiveTask` 為進行中工作 ID，閒置時為 null。

## Phase 8.2 Task

使用 `bmcmgr -d ALIAS task 子命令`。工作 ID 必須是 TaskService 集合成員 URI 的末段，限 1–64 個英數字、點、底線或連字號，開頭須為英數字。

| 子命令 | 行為 |
| --- | --- |
| `list` | 列出工作名稱、狀態、進度、訊息與模擬器宣告的取消能力 |
| `status ID` | 讀取一次。成功查到失敗的工作仍回傳 0，實際狀態見 `TaskState` |
| `wait ID` | 追蹤至結束，只有 `Completed` 代表成功。失敗、已取消或無法辨識的狀態回傳 11 |
| `cancel ID --dry-run` | 檢查可取消狀態、DELETE 能力與 ETag，不送出 DELETE |
| `cancel ID` | 互動確認後使用 If-Match，送出一次取消請求並查詢結果 |

`--interval` 是輪詢間隔（預設 2 秒），`--wait-timeout` 是開始輪詢後的等待上限（1–86400 秒，預設 300 秒）。`-t` 仍是單次 HTTP 請求的逾時秒數。輪詢期間不重試暫時性 HTTP 錯誤。進度送到 stderr，`-o json` 在 stdout 只輸出一份最終結果。`PercentComplete` 為 null 時進度顯示問號。

Ctrl+C 只中止本機等待，回傳 12。連線中斷或逾時可能無法得知工作結果，`wait` 和 `cancel` 均以錯誤碼 3（連線失敗）或 7（逾時）及 `TaskState=Unknown` 表示。請先查詢狀態，不要重送取消請求。取消僅支援 `127.0.0.1` 的 Redfish 1.16.0 模擬器，稽核摘要送至 stderr。

## Phase 8.1 Firmware

使用 `bmcmgr -d ALIAS firmware 子命令`。預設輸出表格，加 `-o json` 取得結構化資料。

| 子命令 | 用途 |
| --- | --- |
| `inventory` | 從 UpdateService 的 FirmwareInventory 查詢元件、廠商、版本、可更新標記與健康狀態 |
| `bmc`、`bios` | 依元件 ID 比對 BMC 或 BIOS，不分大小寫。缺少或有多筆符合時回傳 6 |
| `status` | 查詢服務啟用狀態、健康、映像大小上限與模擬器預檢能力 |
| `update --target bmc --file FILE --dry-run` | 本機預檢。目標也可使用 `bios` |

預檢僅允許 `127.0.0.1` 的 Redfish 1.16.0 模擬器，不接受登入參數，僅發送 GET。單獨預檢請指定 `--dry-run`。8.3 模擬器顯示 `PreflightOnly=false`，表示也提供模擬更新。`Updateable` 不代表 CLI 能執行更新。

只接受與內建 SHA256 相符的本機一般檔案，大小必須在 1 至 1,048,576 位元組之間，也須符合服務上限。檔案旁的校驗檔不作為信任依據。預檢以單一系統的廠商及型號核對測試檔，檢查服務與元件健康、目標能力，並用兩段數字比較版本。相同版本、降版或無法判讀的版本均拒絕。

成功時 `Status=preview` 且 `Uploaded=false`。稽核摘要輸出至 stderr。檔案不存在、校驗或目標錯誤回傳 2，不相容或能力不足回傳 6，異常回應回傳 11。真實簽章、廠商相容性與更新結果不在本版驗證範圍。

## Phase 7.5 User

使用 `bmcmgr -d ALIAS user list` 查詢帳號。表格或 `-o json` 只列出 `Id`、`UserName`、`RoleId`、`Enabled`。變更命令的格式為 `bmcmgr -d ALIAS -u ADMIN user 動作 目標帳號 [角色]`。

| 命令 | 功能 |
| --- | --- |
| `user list` | 查詢 AccountService 的帳號 |
| `user add NAME ROLE` | 新增已啟用的帳號，互動設定密碼 |
| `user disable NAME`、`user enable NAME` | 停用或重新啟用 |
| `user role NAME ROLE` | 指定角色 |
| `user password NAME` | 互動變更密碼 |
| `user delete NAME` | 刪除指定帳號 |

帳號名稱區分大小寫，首字為英文字母，其餘可含英數字、底線或連字號，最多 32 字元。角色限定 `Administrator`、`Operator`、`ReadOnly`。模擬器最多 64 個帳號。新增或修改密碼需輸入兩次相同的 12–128 字元可列印 ASCII 測試密碼，不能全為空白。變更不接受命令列密碼、`--password-stdin` 或 `--data`。

所有變更含預覽僅限 `127.0.0.1` 的 Redfish 1.16.0 模擬器。`--dry-run` 可匿名檢查語法、目標、角色及操作能力，不詢問新密碼、不修改帳號，也不保證登入後有操作權限。實際變更必須在 `--admin-prompt` 模式下以管理員身分登入，依序核對目標帳號和主機。不能刪除、停用或降級目前登入者，或移除最後一名啟用中的管理員。

稽核摘要輸出至 stderr。參數或密碼核對失敗回傳 2，未登入或認證失敗回傳 4，權限不足回傳 5，缺少互動終端回傳 9，版本衝突回傳 11，取消回傳 12。變更使用 If-Match，結果不明時先查詢狀態，程式不自動重送。

## Phase 7.4 Storage

以 `bmcmgr -d ALIAS` 加上下表命令執行，預設輸出表格，可加 `-o json`。容量欄位 `CapacityBytes` 的單位是位元組。`StorageId` 用於對照所屬的 Redfish Storage 資源。

| 命令 | 查詢內容 |
| --- | --- |
| `storage list` | 各儲存資源的控制器、硬碟、磁碟區數量與健康狀態 |
| `storage controller` | 控制器型號、序號、韌體與支援的裝置協定 |
| `storage drive` | 實體硬碟的媒體、協定、容量、型號、序號、韌體與健康狀態 |
| `storage drive Drive1` | 依硬碟 ID 精確比對，找不到或不唯一時回傳 6 |
| `storage volume` | 邏輯磁碟區的名稱、容量、RAID 等級、成員及狀態 |
| `storage raid` | 篩選有 RAID 等級的磁碟區，列出成員與降級狀態 |
| `health storage` | 彙整儲存資源、控制器、硬碟與磁碟區的健康狀態 |

`health` 也會納入 `Storage`。缺少狀態資料時以 `Unknown` 表示，已知的 `Critical` 和 `Warning` 優先。只提供讀取功能，不支援建立、刪除或初始化 RAID。直接連接的 NVMe 以 `MediaType=SSD` 和 `Protocol=NVMe` 表示。

## Phase 7.3 Boot

使用 `bmcmgr -d ALIAS boot 子命令`，可加 `-o json`。本版支援單一 System。

| 子命令 | 用途 |
| --- | --- |
| `status` | 查看指定目標 `Target`、模式 `Mode` 與模擬器上次開機目標 `LastBoot` |
| `order` | 按優先順序列出 `BootOptionReference`，從 1 開始編號 |
| `options` | 以相同參照碼查詢名稱和啟用狀態 |
| `override TARGET [MODE]` | 指定下次或每次開機目標，省略模式時使用 `once` |
| `override none` | 取消指定，回到 `Disabled`，不接受額外模式參數 |

`MODE` 可用 `once` 或 `continuous`。`TARGET` 可用 `pxe`（網路）、`hdd`（硬碟）、`usb`、`cd`（光碟）或 `bios`（BIOS Setup）。例如 `boot override usb continuous --dry-run`。`bios` 是進入設定畫面的模擬動作，不列在裝置清單中。`order` 僅供查詢。

寫入與預覽限 `127.0.0.1` 的 Redfish 1.16.0 模擬器。先檢查 PATCH 能力、ETag 及允許的模式與目標。`--dry-run` 只查詢，不送出 PATCH。實際變更依序確認 `override` 和主機位址，稽核摘要送至 stderr。權限不足回傳 5，版本衝突回傳 11，取消回傳 12。若斷線或逾時，請先用 `boot status` 確認結果，程式不會重送寫入。

## Phase 7.2 BIOS

使用 `bmcmgr -d ALIAS bios 子命令`。預設為表格，加上 `-o json` 可讀取結構化結果。此版要求單一 System。

| 子命令 | 用途 |
| --- | --- |
| `info` | 顯示系統 ID、BIOS 版本與屬性登錄表 ID |
| `attributes` | 顯示目前生效的全部屬性 |
| `get NAME` | 查詢單一屬性的生效值 |
| `registry` | 顯示名稱、唯讀狀態、預設值與允許值 |
| `pending` | 顯示等待下次開機套用的變更，空物件代表沒有差異 |
| `set NAME VALUE` | 暫存單一屬性，改回目前值可撤銷該項變更 |
| `reset-default` | 以所有可寫屬性的預設值覆蓋待套用設定 |

模擬器屬性名稱與值區分大小寫。每列第一個值是預設值。

| 屬性 | 值 |
| --- | --- |
| `BootMode` | `UEFI`、`Legacy` |
| `HyperThreading`、`VirtualizationTechnology`、`TurboMode` | `Enabled`、`Disabled` |
| `SecureBoot` | `Disabled`、`Enabled` |
| `PowerProfile` | `Balanced`、`Performance`、`PowerSaving` |
| `MemoryFrequency` | `4800`（唯讀） |

這些欄位是模擬資料，不代表特定廠牌支援的組合。寫入僅限 `127.0.0.1` 的 Redfish 1.16.0 模擬器。兩個寫入命令都支援 `--dry-run`。實際操作需確認動作與主機，使用 PATCH 和 If-Match，稽核摘要送至 stderr。`accepted` 代表已接受設定，請在重新開機前後用 `pending` 和 `get` 驗證。權限不足回傳 5、版本衝突回傳 11、取消回傳 12。斷線或逾時應先查詢待套用設定，程式不會自動重送。

## Phase 7.1 網路查詢與模擬設定

使用 `bmcmgr -d ALIAS network 子命令`，預設輸出表格，加入 `-o json` 取得結構化資料。此版要求單一 Manager。

| 子命令 | 回傳內容 |
| --- | --- |
| `info` | 各介面摘要及 NTP |
| `interface`、`mac` | 介面狀態與速率、MAC 位址 |
| `ipv4`、`ipv6` | 各介面的位址清單 |
| `dns`、`hostname` | DNS 伺服器、主機名稱與 FQDN |
| `vlan`、`dhcp` | VLAN 設定、DHCPv4 與 DHCPv6 狀態 |
| `ntp` | NTP 開關與伺服器清單 |

`network set` 限 `127.0.0.1`、模擬器標記與 Redfish 1.16.0。每次設定一項，介面設定限單一 `eth0`。IPv4、IPv6、MAC、DNS 與 NTP 伺服器位址僅供查詢。

| 參數 | 可用值 |
| --- | --- |
| `set hostname NAME` | 1–63 個英數字或連字號，首尾須為英數字 |
| `set dhcp on` 或 `set dhcp off` | 切換 DHCPv4 |
| `set vlan ID` 或 `set vlan off` | 1–4094 的十進位整數或關閉 |
| `set ntp on` 或 `set ntp off` | 啟用或停用 NTP |

加 `--dry-run` 檢查資源、PATCH 能力和 ETag，回傳 `Target`、`Change` 與 `Status`。實際寫入需互動確認兩次，使用 If-Match，稽核摘要輸出至 stderr。權限不足回傳 5，版本衝突回傳 11，取消回傳 12。斷線或逾時請先查詢最新狀態，程式不會自動重送 PATCH。

上半部列出 0.8.0-dev.4 可用命令。各階段進度見[路線圖](ROADMAP.md)。

## 0.6.0-dev.1 電源、健康、日誌及診斷

範例使用 `bmcmgr -d ALIAS` 指定設備。可改用 `-H HOST --port PORT --ca-file FILE`。Windows 開發版入口為 `.\bmcmgr.cmd`。

| 命令 | 行為 |
|---|---|
| power status、consumption、supply | 系統電源狀態，或 Power 類型的功耗與電源感測器讀值 |
| power on、off、graceful-shutdown | 分別對應 On、ForceOff、GracefulShutdown。off 是強制斷電，可能遺失資料 |
| power restart、cycle、reset | 分別對應 GracefulRestart、PowerCycle、ForceRestart |
| health | 彙整 System、BMC、CPU、Memory、Sensor、Temperature、Fan、Power、Storage，缺少健康資料時保留 Unknown |
| health system、bmc、sensor、power | 指定類別的健康狀態 |
| log list、critical、export | 查詢或匯出 JSON，支援 `--severity OK\|Warning\|Critical` 和 `--since YYYY-MM-DD`（依事件記錄的日期，含當日） |
| log clear | 清除唯一的 Manager LogService 的全部事件。與篩選條件不能併用 |
| diag、diag network、diag tls | 對指定目標進行 HTTPS Service Root 查詢，同時檢查連線、憑證及 Redfish 版本。未指定目標的 diag 顯示依賴 |
| health watch、power watch、sensor watch、log watch | 每輪輸出完整快照，預設等待 5 秒。可加 `--interval 2 --count 3`，Ctrl+C 結束。JSON 模式每行一份結果 |

電源操作及清除事件要求唯一目標與已宣告的動作。先用 `--dry-run` 檢查目標與能力。實際操作須先輸入動作，再輸入主機。禁止用 `--yes` 跳過。登入可能建立臨時 Session。只對回環模擬器允許匿名操作。已接受請求不代表設備完成變更，逾時或連線異常請先查詢狀態。多 Manager、多 LogService 或未宣告可用 ResetType 時不會猜測寫入目標。

## 0.5.0-dev.1 硬體查詢

用 `-d ALIAS` 或 `-H HOST --port PORT --ca-file FILE` 指定設備。支援 `-o json`，預設表格。多個系統會全部列出，零件以 Parent 表示所屬系統。缺值以 JSON null 或表格中的短橫線表示。

| 命令 | 子命令 |
|---|---|
| system | info、cpu、memory、pcie、inventory |
| bmc | info、version、time、status |
| inventory | list、refresh、export（直接輸出 JSON） |
| sensor | list、temperature、voltage、current、fan、power、threshold |

`device add`、`device edit` 可用 `--ca-file FILE` 保存 CA 路徑。查詢時明確指定的 CA 優先。修改主機或埠會清除原路徑，請同時提供新的 CA。庫存快取只用於匿名別名查詢。指定使用者或直接指定主機時即時讀取。詳細流程見 [模擬器教學](SIMULATOR.md)。

## 0.4.0-dev.1 設備管理

支援 `device list`、`device info ALIAS`、`device add ALIAS -H HOST [--port PORT]`、`device edit ALIAS [--alias NEW] [-H HOST] [--port PORT]`、`device remove ALIAS`。新增與修改可指定 `-c ID` 驗證並關聯現有憑證。使用 `device edit ALIAS --clear-credential` 解除關聯。變更需互動確認或明確指定 `--yes`，可先用 `--dry-run`。

`device export [FILE]` 與 `device import FILE` 使用版本化 JSON 或副檔名 .csv。匯出檔不覆寫，匯入衝突整批回滾。使用 `device ping ALIAS` 檢查 Redfish HTTPS，或用 `-d ALIAS` 取代 Redfish 的主機及連接埠。憑證關聯僅作參照，不自動傳送帳密。設備清單不推測即時狀態。

## 0.3.0-dev.1 Redfish（歷史版本）

使用 `-H HOST` 搭配 `redfish root`、`diag redfish` 或 `redfish get|post|patch|put|delete URI`。參閱 [Redfish 命令](REDFISH.md) 和 [PowerShell 模擬器教學](SIMULATOR.md)。

## 0.2.0-dev.2 Portable Vault

`vault status`、`vault init`、`vault backup [NAME]`、`vault restore [NAME]` 直接操作 [Portable Vault](VAULT.md)。指定 `--portable credential` 可存取其中的項目。未建置 helper 回傳 6，密碼錯誤、權限不足或資料無法驗證回傳 9。未提供跨程序解鎖、改密碼或無人值守操作。

## 0.2.0-dev.1 本機憑證命令

`credential provider list` 表示平台對應的後端。`status` 檢查後端環境（Windows 檢查既有目錄權限，不建立儲存區），不保證可解密個別項目。`list` 只顯示 provider、ID 和數量。`test ID` 只驗證本機讀取，不輸出帳密。ID 格式為 `[a-z0-9][a-z0-9_-]{0,63}`。

`credential add|edit|delete ID` 需互動終端及重新輸入相符的 ID。先加 `--dry-run` 可檢查 ID 是否可用且不寫入。新增及修改僅接受非空單行帳密。變更摘要送至 stderr，不建立永久稽核檔。參數不符回傳 2、缺少必要的 Vault 輔助程式時回傳 6、憑證或後端不可用回傳 9、取消回傳 12。請避免在多個程序同時異動相同 ID。

---

**以下為設計契約，包含尚未實作的命令。**

## 1. 語法與解析
```text
bmcmgr [global options] <module> [subcommand] [module options]
```
允許全域選項置於 module 前或後；解析器須知道子命令專屬選項、拒絕未知/重複衝突的參數；`--` 結束選項解析。不得執行字串為 shell code。help 可獨立及按子命令顯示；長參數大小寫固定，命令英文。

| 短 | 長 | 意義 |
|---|---|---|
| -H | --host | BMC IP/hostname，IPv6 用合法格式 |
| -u | --user | 登入帳號（非密碼） |
| -d | --device | 裝置 Alias |
| -g | --group | 群組 |
| -c | --credential | Credential ID |
| -P | --protocol | redfish/ipmi/ssh |
| -o | --output | table/json/csv/yaml/xml/raw |
| -t | --timeout | 單一請求秒數（正整數） |
| -j | --parallel | Worker 數 1–64 |
| -v | --verbose | 已遮蔽詳細診斷 |
| -q | --quiet | 僅必要輸出 |
| -h | --help | Help |
| | --version | Version |
| | --rack | Rack 名稱 |
| | --all | 全部已註冊裝置 |
| | --port | 連線埠 1–65535 |
| | --retry | 唯讀重試次數，預設 2 |
| | --ca-file | 使用者明確指定的信任 CA 檔 |
| | --debug | 已遮蔽除錯，不啟用 xtrace |
| | --insecure | 僅限安全政策允許的無認證診斷 |
| | --dry-run | 檢查目標和預覽，不送變更 |
| | --yes | 跳過政策允許的確認；非全面授權 |
| | --password-stdin | 直接從標準輸入讀取短期密碼 |

Target selector (-H/-d/-g/--rack/--all) 互斥。明確 selector > shell context > 設定預設；遠端命令無目標即錯。Credential 明確 -c > device ref > 互動 prompt，指定 -u 時只允許相符 credential 或明確 prompt，避免錯送其他帳號。通用 Raw 命令需要恰一個目標（唯讀批次支援可另設計）。本機 commands 不需 BMC 目標。預設 Redfish，不因失敗自動降級 IPMI 或 SSH。

## 2. Command Catalog
範例中的 alias、URI、payload、hostname 均是假設值，變更需遵循安全策略。未指定的必填欄位在 help/互動提示取得，非互動缺少必填參數直接錯誤。

| Module | 子命令 |
|---|---|
| discover | 無子命令；--ssdp, --redfish, --ipmi, --range, --subnet, --interface, --timeout, --save |
| device | list, add, remove, info, edit, ping, import, export, select |
| credential | list, add, edit, delete, test, status, provider list |
| vault | init, unlock, lock, status, backup, restore, change-password |
| redfish | root, get, post, patch, put, delete, action, tree, schema, capabilities |
| system | info, cpu, memory, bios, board, chassis, pcie, gpu, storage, network, inventory |
| bmc | info, version, status, uptime, time, reset, capabilities |
| inventory | list, refresh, export（另支援 system inventory） |
| power | status, on, off, graceful-shutdown, restart, cycle, reset, consumption, limit, supply, watch |
| sensor | list, temperature, voltage, current, fan, power, threshold, watch |
| log | list, sel, bmc, bios, critical, export, clear, watch |
| firmware | inventory, bmc, bios, update, status |
| network | info, interface, ipv4, ipv6, mac, dns, vlan, dhcp, hostname, ntp, set |
| bios | info, attributes, registry, pending, get, set, reset-default |
| storage | list, controller, drive, volume, raid |
| boot | status, order, options, override |
| media | list, status, insert, eject |
| user | list, add, delete, enable, disable, password, role |
| group | list, add, remove, info, add-device, remove-device, status, select |
| rack | list, add, remove, info, add-device, remove-device, status, health, power |
| health | 無子命令、system, bmc, storage, sensor, power, watch |
| task | list, status, wait, cancel（設備支援時） |
| report | inventory, health, audit, export |
| vendor | list, detect, info |
| plugin | list, enable, disable |
| ipmi | info, chassis, sensor, sel（首批功能按驗證結果） |
| ssh | connect, exec（明確指定，預設不執行任意遠端命令） |
| diag | 無子命令、network, redfish, ipmi, ssh, tls, dependencies |
| config | list, get, set, reset |
| shell | 進入交互模式 |
| run | 指定 .bmc 命令檔 |

## 3. 典型操作契約
```bash
bmcmgr device add server01 --host 192.168.1.101 --credential cred-001
bmcmgr device export devices.json
bmcmgr device import devices.json
bmcmgr -d server01 system info
bmcmgr -d server01 health -o json
bmcmgr -d server01 sensor watch --interval 2
bmcmgr -d server01 log list --severity critical --since 2026-12-01
bmcmgr -d server01 redfish get /redfish/v1/Systems
bmcmgr -d server01 redfish patch /redfish/v1/Systems/1 --data changes.json --dry-run
bmcmgr -d server01 power on --dry-run
bmcmgr -d server01 boot override pxe --dry-run
bmcmgr -d server01 bios get BootMode
bmcmgr -d server01 bios set BootMode UEFI --dry-run
bmcmgr -d server01 media insert --url https://media.example.test/os.iso --dry-run
bmcmgr -d server01 firmware update --target bmc --file simulator/firmware/bmc.bin --dry-run
bmcmgr --group production health --parallel 16
bmcmgr --rack rack01 inventory -o csv
bmcmgr --all health
```
寫入命令清楚區別 graceful/forced：power off 預定對應支援的 ForceOff，graceful-shutdown 對應 GracefulShutdown；restart 預定 GracefulRestart，reset 對應 ForceRestart，cycle 對應 PowerCycle，若設備不支援不以其他 ResetType 代替。別名/映射須在實作前驗證 ActionInfo。

Log export、device export、report export 用檔案參數或明確 `--file`，`-o/--output` 一律表示格式；禁止輸出秘密。Network set、user 密碼變更與不可逆操作要求版本與能力檢查。Watch 有正數 `--interval`、Ctrl+C 清理，不無限累積 log。

## 4. 輸出契約
預設 table。JSON 成功/失敗皆使用固定 envelope（Raw、安全例外及機器模式的特殊契約另行版本化），示例：
```json
{
  "schema_version": 1,
  "command": "health",
  "results": [
    {"device_id": "server01", "host": "192.168.1.101",
     "status": "ok", "data": {"health": "OK"}, "error": null}
  ],
  "summary": {"total": 1, "success": 1, "failed": 0}
}
```
資料缺失使用 null 或 Unsupported，不能以 0 或 OK 代替。CSV 使用穩定表頭、正確 quoting、試算表注入防護；JSON stdout 無 banner 或進度；stderr 診斷及 progress。YAML/XML 僅於相關 serializer 可用時；Raw 為單目標回覆，不含敏感 token/header 或登入回覆，可能須拒絕。所有輸出欄位遵循安全規格。

| Code | 意義 |
|---:|---|
| 0 | 成功 |
| 1 | 一般錯誤 |
| 2 | 參數錯誤 |
| 3 | 網路連線失敗 |
| 4 | Authentication 失敗 |
| 5 | 權限不足 |
| 6 | 功能不支援 |
| 7 | Timeout；寫入可能 unknown |
| 8 | 部分目標失敗（至少一個成功且一個失敗） |
| 9 | Credential/Vault 錯誤 |
| 10 | TLS 驗證失敗 |
| 11 | BMC API 錯誤 |
| 12 | 使用者取消 |

全部目標失敗時回共同錯誤碼；若原因不同回 1，results 仍保留每個裝置錯誤。SIGINT 取消時回 12，不宣稱設備端 task 已撤銷。參數驗證先於網路呼叫。

## 5. Interactive / Script Mode
```text
bmcmgr> connect server01
server01> system info
server01> sensor list
server01> disconnect
bmcmgr> group select production
production> health
production> exit
```
互動模式重用 context/session，支援 tab completion、history、help、alias、prompt 自定與 Vault Auto Lock。History 不記秘密；非 TTY 時不自動進 shell。Script mode `bmcmgr run maintenance.bmc`：UTF-8，每行專用 DSL 命令，註解與有限 quoting，禁止 shell substitution、eval、source，預設遇錯停止。變更仍遵循確認政策；script/互動呼叫使用同一命令 router。
