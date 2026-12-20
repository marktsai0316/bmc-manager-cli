# BMC Manager CLI｜Windows PowerShell 使用手冊

**0.8.0-dev.4 · Phase 8.4 開發版**　適用於 Windows x64。操作範例使用本機 Redfish 模擬器。實體 BMC 的相容性尚未驗收。本版沒有 IPMI、SSH、批次管理、SSDP 或 IP 網段探索命令。

第一次使用請依序完成第 1、2 節。已有 `demo01` 卻遇到 TLS 錯誤，可直接看第 3 節。各節的 PowerShell 範例都從含 `bmcmgr.cmd` 的目錄執行。表格中的大寫參數是要替換的值，方括號表示選填，請勿照打括號。

| 工作 | 章節 |
| --- | --- |
| 安裝與連線 | [1 安裝](#install) · [2 第一次探索](#start) · [3 更新憑證](#tls) |
| 日常操作 | [4 共用參數](#options) · [5 設備管理](#devices) · [6 硬體與清冊](#hardware) · [7 監控和日誌](#monitor) |
| 設定與控制 | [8 電源](#power) · [9 網路](#network) · [10 BIOS](#bios) · [11 開機](#boot) |
| 進階操作 | [12 Redfish](#redfish) · [13 登入資料與 Vault](#vault) · [14 輸出與排錯](#errors) |

<a id="install"></a>
## 1. 安裝與驗收

### 方法 A　從原始碼執行

1. 安裝 Git for Windows，保留預設安裝路徑，讓啟動器能找到 Bash 5 和 OpenSSL。安裝 Python 3（專案測試包使用 3.12），啟用 PATH。需要 jq 和支援 `header_json` 的 curl。若電腦已有這些工具，直接做下方檢查。
2. 可用 Windows 的 `winget` 逐項安裝缺少的工具。若沒有 `winget`，可使用 [Git for Windows](https://gitforwindows.org/)、[Python Windows 安裝程式](https://www.python.org/downloads/windows/) 和 [jq 專案發行檔](https://github.com/jqlang/jq/releases)。也可將可信任的 Windows x64 jq 執行檔命名為 `jq.exe`，放在專案的 `helpers\windows`。
3. 安裝後重開 PowerShell。已有原始碼請直接進入目錄，不必重新下載。

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id jqlang.jq -e
```

新下載時在預計存放專案的上層目錄執行下列指令。遠端分支與本機開發版可能不同，請核對版本。

```powershell
git clone https://github.com/marktsai0316/bmc-manager-cli.git
Set-Location .\bmc-manager-cli
```

已有專案時，在兩個 PowerShell 視窗各執行一次。請輸入含有 `bmcmgr.cmd` 的目錄完整路徑。

```powershell
Set-Location -LiteralPath (Read-Host '輸入專案目錄').Trim('"')
python --version
python -c "import sqlite3; print(sqlite3.sqlite_version)"
```

### 方法 B　解壓 Windows 測試包

使用同次建置且來源可信的 ZIP 和 SHA-256 檔。在存放檔案的目錄中執行。目的目錄請選空白的新目錄。測試包尚未簽章，雜湊比對只能確認檔案與提供的摘要相符。

```powershell
$Base = 'bmcmgr-windows-x64-0.8.0-dev.4'
$Expected = ((Get-Content "$Base.sha256" -Raw).Trim() -split '\s+')[0]
if ((Get-FileHash "$Base.zip" -Algorithm SHA256).Hash -ne $Expected) {
    throw 'SHA-256 不符，停止解壓'
}
Expand-Archive -LiteralPath "$Base.zip" -DestinationPath ".\$Base"
Set-Location ".\$Base"
Get-ChildItem -Recurse -Filter bmcmgr.cmd
```

切換到上一步列出的 `bmcmgr.cmd` 所在目錄。請保留完整目錄結構。測試包內含 Bash、Python、SQLite、OpenSSL、jq 和 Vault helper，另需系統 curl 和 Windows PowerShell。自行建置請見 [Windows 打包](PACKAGING.md)。

### 檢查安裝

```powershell
Test-Path .\bmcmgr.cmd
.\bmcmgr.cmd --version
.\bmcmgr.cmd --help
.\bmcmgr.cmd diag dependencies
.\bmcmgr.cmd config list
```

第一行應為 `True`。確認版本，檢查 `bash`、`curl`、`jq`、`dirname` 是否為 `available`。`sqlite3` 命令列工具缺少時，另確認 Python 的 sqlite3 模組可載入。`ipmitool` 與 `ssh` 不影響本手冊的 Redfish 流程。依賴清單不會測試 Python、OpenSSL、Vault 或遠端設備。若出現 `Bash runtime missing`，請確認測試包完整，或檢查 `C:\Program Files\Git\usr\bin\bash.exe` 及使用者目錄下的 `AppData\Local\Programs\Git\usr\bin\bash.exe`。

<a id="start"></a>
## 2. 第一次探索與查詢

### 視窗 A　啟動模擬器

```powershell
$Python = if (Test-Path .\runtime\python\python.exe) { '.\runtime\python\python.exe' } else { 'python' }
& $Python .\simulator\redfish.py --count 3 --port 8443
```

保持視窗開啟。三台設備都使用 `127.0.0.1`，連接埠依序為 8443、8444、8445。`--count` 可設 1–32，預設 1。若埠被占用，改用另一組連續埠或省略 `--port` 自動分配。複製畫面中 `discover --simulator` 後面引號內的完整路徑。

### 視窗 B　讀取清單，先查詢再儲存

```powershell
$Manifest = (Read-Host '貼上視窗 A 的 instances.json 完整路徑').Trim('"')
$file = Get-Item -LiteralPath $Manifest -ErrorAction Stop
$Instances = @((Get-Content -LiteralPath $file.FullName -Raw -Encoding UTF8 | ConvertFrom-Json))
$Instances | Format-Table host,port,ca
.\bmcmgr.cmd discover --simulator "$($file.FullName)"
```

`instances.json` 是這次啟動的清單。每筆的 `host` 是主機，`port` 是 HTTPS 埠，`ca` 是該設備的 `ca.pem` 檔案路徑。只使用自己啟動的模擬器清單。多組同時執行時，最新檔案未必是目標。

| 狀態 | 意義與下一步 |
| --- | --- |
| `online` | 已取得 Redfish 版本，可以儲存 |
| `offline` / `timeout` | 連線失敗或逾時，檢查服務及連接埠 |
| `untrusted` | TLS 驗證失敗，核對同一筆的埠和 CA |
| `unknown` | 其他錯誤，用第 3 節直接查詢以取得診斷 |

`discover` 只處理清單中最多 32 筆本機端點，按埠去重。省略 `--save` 時不寫入設備資料庫。確認上表結果後執行下段。若出現舊、新 CA 對照，請先核對別名和路徑，確定後輸入 `yes`，直接按 Enter 會取消整批。

```powershell
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '未完成儲存，請查看錯誤訊息' }
$Nodes = @($Saved.results[0].data.candidates)
$Nodes | Format-Table alias,host,port,status,action
$Device = $Nodes[0].alias
if (-not $Device) { throw '沒有已儲存的設備' }
.\bmcmgr.cmd device info $Device
.\bmcmgr.cmd device ping $Device
.\bmcmgr.cmd -d $Device system info
```

只有 `online` 的設備會儲存。`added` 代表新增並分配首個可用的 `bmc01`、`bmc02` 等別名，`updated` 代表相同主機與埠的 CA 路徑已更新，`unchanged` 代表沿用資料。手動登錄的設備會保留別名，更新 CA 須互動確認。CA 改變會清除舊清冊快取。`--save` 不接受 `--yes` 或 `--dry-run`。

成功時 `system info` 會列出型號、序號、BIOS、電源、CPU、記憶體與健康狀態。後文的 `$Device` 都指目前選定的別名。另開視窗時，先執行 `.\bmcmgr.cmd device list`，再依實際結果設定，例如 `$Device = 'demo01'`。

完成所有練習後才在視窗 A 輸入 `q` 並按 Enter，或按 Ctrl+C。正常停止會清除暫存清單及憑證，設備記錄仍保留。

<a id="tls"></a>
## 3. 保留 demo01 並修復 TLS

若模擬器重啟後沿用相同埠，先用第 2 節重新選取本次清單並執行 `--save`。若只想修復一台，可在視窗 B 使用下列流程。`--ca-file` 指向簽發伺服器憑證的 CA 公開憑證檔。請勿填入 `instances.json`、私鑰或另一台設備的 CA。

```powershell
$Device = 'demo01'
.\bmcmgr.cmd device info $Device
$Manifest = (Read-Host '貼上目前 instances.json 的路徑').Trim('"')
$Instances = @(Get-Content -LiteralPath $Manifest -Raw -Encoding UTF8 | ConvertFrom-Json)
$BmcPort = [int](Read-Host '輸入目標模擬器目前的連接埠，例如 8443')
$Match = @($Instances | Where-Object { $_.host -eq '127.0.0.1' -and $_.port -eq $BmcPort })
if ($Match.Count -ne 1) { throw '找不到唯一相符的本機設備' }
$CA = $Match[0].ca
if (-not (Test-Path -LiteralPath $CA -PathType Leaf)) { throw 'CA 檔案不存在' }
.\bmcmgr.cmd -H 127.0.0.1 --port $BmcPort --ca-file "$CA" system info
```

確認直接查詢成功，並且 `device info` 的主機為 `127.0.0.1`。若埠相同，可用 `.\bmcmgr.cmd -d $Device --ca-file "$CA" system info` 暫時指定 CA。要永久更新該筆記錄，請先預覽，再執行並依提示輸入 `edit`。

```powershell
.\bmcmgr.cmd device edit $Device --port $BmcPort --ca-file "$CA" --dry-run
.\bmcmgr.cmd device edit $Device --port $BmcPort --ca-file "$CA"
.\bmcmgr.cmd device info $Device
.\bmcmgr.cmd -d $Device system info
```

資料庫只保存路徑。手動編輯主機、埠或 CA 會重設模擬器標記，改主機或埠時須同時提供新 CA。若新端點已被其他別名使用，先查 `device list`，避免重複登錄。

<a id="options"></a>
## 4. 共用參數、設定與診斷

| 參數 | 使用方式 |
| --- | --- |
| `-h`、`--help`、`--version` | 查看用法或版本。例 `.\bmcmgr.cmd boot --help` |
| `-d`、`--device ALIAS` | 以別名載入主機、埠與 CA。不可另加 `-H` 或 `--port` |
| `-H`、`--host HOST`、`--port N` | 直接指定主機與 1–65535 的埠，預設 HTTPS 443。主機不含協定或路徑 |
| `--ca-file FILE` | 本次查詢優先使用此 CA。省略時使用設備記錄或系統信任設定 |
| `-u`、`--user USER`、`--auth session` 或 `--auth basic` | 指定登入名稱與驗證方式，詳見第 12 節 |
| `-o`、`--output table` 或 `--output json` | 預設表格。一般輸出不支援 CSV，設備匯出另有 CSV 功能 |
| `-t`、`--timeout SEC` | 單次請求逾時秒數，正整數，預設 30 |
| `--retry N` | Redfish 唯讀請求遇 429 或 503 時的重試次數，0–5，預設 2。探索固定為 0 |
| `--portable` | 改用專案內設備資料和可攜式登入資料。每次呼叫都要加，解壓 ZIP 不會自動啟用 |
| `--dry-run` | 僅支援變更命令。仍可能連線、驗證身分、讀取資源和版本 |
| `--` | 停止選項解析，後續字串視為位置參數 |

### 設定值

```powershell
.\bmcmgr.cmd config list
.\bmcmgr.cmd config get mode
.\bmcmgr.cmd config get output
.\bmcmgr.cmd config get timeout
.\bmcmgr.cmd config get retry
.\bmcmgr.cmd --portable config list
```

| 項目 | 一般模式 | `--portable` |
| --- | --- | --- |
| 設定檔 | `%LOCALAPPDATA%\bmcmgr\config.json` | `.\configs\config.json` |
| 設備資料庫 | `%LOCALAPPDATA%\bmcmgr\data\devices.sqlite3` | `.\data\devices.sqlite3` |

設定檔可省略。若自行建立，使用 UTF-8 JSON，例如 `{"output":"table","timeout":30,"retry":2}`。`mode` 由啟動參數決定。此版僅 `config list/get` 載入設定檔，請在實際查詢明列重要參數。尚無 `config set/reset`。

### 診斷順序

```powershell
.\bmcmgr.cmd diag
.\bmcmgr.cmd diag dependencies
.\bmcmgr.cmd -d $Device diag
.\bmcmgr.cmd -d $Device diag network
.\bmcmgr.cmd -d $Device diag tls
.\bmcmgr.cmd -d $Device diag redfish
.\bmcmgr.cmd -d $Device -t 15 --retry 0 redfish root
```

未指定設備的 `diag` 列出依賴。指定設備的 `diag`、`diag network` 和 `diag tls` 都會讀取 HTTPS 服務根目錄，同時涉及連線、憑證和 Redfish 回應。`diag redfish` 驗證服務版本。`redfish root` 可進一步查看服務提供的資源連結。

<a id="devices"></a>
## 5. 設備管理

`device` 後面的別名是位置參數。`device list` 只列本機記錄，`device info` 用來核對主機、埠、`ca_file`、`simulator` 與 `credential_id`，`device ping` 會實際查詢 Redfish HTTPS。

```powershell
.\bmcmgr.cmd device list
.\bmcmgr.cmd device info $Device
.\bmcmgr.cmd device ping $Device
```

以下是獨立範例。新增前請先從第 3 節取得 `$BmcPort` 與 `$CA`，並確定該端點尚未登錄。若已用 `discover --save`，直接使用現有別名。別名長 1–64 字元，以英數開頭，其餘可用英數、底線和連字號。

```powershell
.\bmcmgr.cmd device add lab01 -H 127.0.0.1 --port $BmcPort --ca-file "$CA" --dry-run
.\bmcmgr.cmd device edit lab01 --alias rack01 --dry-run
.\bmcmgr.cmd device edit lab01 -H 127.0.0.1 --port $BmcPort --ca-file "$CA" --dry-run
.\bmcmgr.cmd device edit lab01 -c labuser --dry-run
.\bmcmgr.cmd device edit lab01 --clear-credential --dry-run
.\bmcmgr.cmd device remove lab01 --dry-run
```

- `add` 新增、`edit` 修改、`remove` 刪除本機記錄。移除前先匯出備份，移除記錄不會關閉模擬器。改名後請改用新別名。
- `-c ID` 或 `--credential ID` 可在新增或修改時驗證並關聯現有登入項目。`--clear-credential` 解除關聯，兩者互斥。關聯不會自動登入。
- 確定要執行某一行時，移除該行的 `--dry-run`，輸入提示中的 `add`、`edit`、`remove` 或 `import`。只有這四種設備資料變更可用 `--yes` 略過確認。

### 匯出與匯入

```powershell
.\bmcmgr.cmd device export
.\bmcmgr.cmd device export .\devices.json
.\bmcmgr.cmd device export .\devices.csv
.\bmcmgr.cmd device import .\devices.json --dry-run
```

不指定檔名時輸出 JSON。匯出到檔案不覆寫同名檔。JSON 以 `schema_version` 1 和 `devices` 陣列包裝。CSV 首列依序為 `alias,host,port,protocol,credential_id`。使用實際匯出的檔案當範本，協定填 `redfish`。登入密碼、CA 路徑與硬體快取不隨設備清單移轉。匯入前檢查別名和端點，直接匯回原資料庫通常會重複，衝突時整批回滾。匯入後重新核對 CA 與登入項目。

<a id="hardware"></a>
## 6. 系統、BMC 與硬體清冊

以下表格的命令接在 `.\bmcmgr.cmd -d $Device` 後面。缺值可能顯示 `-` 或 JSON `null`。具有多個 System 時，用 `Parent` 判斷零件歸屬。

| 命令 | 查詢內容 |
| --- | --- |
| `system info` | 主機型號、序號、BIOS、電源與硬體摘要 |
| `system cpu` | 處理器型號、核心等處理器資料 |
| `system memory` | 記憶體模組、容量與狀態 |
| `system pcie` | PCIe 裝置清單 |
| `system inventory` | 綜合硬體清冊，等同 `inventory list` |
| `bmc info` | 管理控制器識別與機型 |
| `bmc version` | BMC 韌體版本，與 CLI 的 `--version` 不同 |
| `bmc status` | 管理控制器運作與健康狀態 |
| `bmc time` | BMC 時間與時區資訊 |

```powershell
.\bmcmgr.cmd -d $Device system cpu
.\bmcmgr.cmd -d $Device bmc version
.\bmcmgr.cmd -d $Device inventory refresh
.\bmcmgr.cmd -d $Device inventory list
.\bmcmgr.cmd -d $Device inventory export | Set-Content -Encoding UTF8 ".\$Device-inventory.json"
```

`refresh` 強制重讀，`list` 可沿用有效快取，`export` 直接輸出清冊 JSON。只有未指定使用者的別名查詢會使用設備快取。直接指定主機或使用 `-u` 會即時查詢。匯出前想要最新結果就先執行 `refresh`。`Set-Content` 會覆寫同名檔案。

<a id="monitor"></a>
## 7. 感測器、健康、監控與事件記錄

### 感測器與健康摘要

| 接在 `.\bmcmgr.cmd -d $Device` 後 | 用途 |
| --- | --- |
| `sensor list` | 所有可讀感測器與數值 |
| `sensor temperature`、`sensor fan` | 溫度、風扇轉速 |
| `sensor power`、`sensor voltage`、`sensor current` | 功率、電壓、電流，依輸出的單位解讀 |
| `sensor threshold` | 查看告警門檻，僅供讀取 |
| `health`、`health overall` | 系統、BMC、CPU、記憶體、感測器等整體摘要 |
| `health system`、`health bmc` | 主機與管理控制器的健康狀態 |
| `health sensor`、`health power` | 感測器與電源健康狀態 |

先用 `health` 找出異常類別，再查看對應讀值和事件。`Unknown` 代表資料不足，不能判定為正常。

```powershell
.\bmcmgr.cmd -d $Device health
.\bmcmgr.cmd -d $Device sensor temperature
.\bmcmgr.cmd -d $Device sensor threshold
.\bmcmgr.cmd -d $Device log critical
```

### 持續觀察

```powershell
.\bmcmgr.cmd -d $Device sensor watch --interval 2 --count 3
.\bmcmgr.cmd -d $Device health watch --interval 5 --count 3
.\bmcmgr.cmd -d $Device power watch --interval 5 --count 3
.\bmcmgr.cmd -d $Device log watch --severity Critical --interval 10 --count 2
```

每輪輸出完整快照。`--interval` 是每輪後的等待秒數（1–9999，預設 5），`--count` 是總輪數（1–99999），省略後持續到 Ctrl+C 或發生錯誤。`power watch` 監看開關機狀態。`log watch` 可能重複顯示同一事件。加 `-o json` 時每行一份 JSON。監控不接受 `--password-stdin`。

### 事件篩選、匯出與清除

```powershell
.\bmcmgr.cmd -d $Device log list
.\bmcmgr.cmd -d $Device log list --severity Warning --since 2026-01-01
.\bmcmgr.cmd -d $Device log critical
.\bmcmgr.cmd -d $Device log export | Set-Content -Encoding UTF8 ".\$Device-events.json"
.\bmcmgr.cmd -d $Device log clear --dry-run
```

`--severity` 指定單一等級 `OK`、`Warning` 或 `Critical`。`--since YYYY-MM-DD` 包含指定日期。`critical` 僅查嚴重事件。`export` 輸出原始 JSON，可搭配篩選。

**清除會刪除整個事件服務中的記錄。** 先確認匯出檔可讀。`clear` 不接受篩選，必須能唯一識別 Manager 和 LogService。實際確認流程見下一節。

<a id="power"></a>
## 8. 電源操作與變更確認

```powershell
.\bmcmgr.cmd -d $Device power status
.\bmcmgr.cmd -d $Device power consumption
.\bmcmgr.cmd -d $Device power supply
.\bmcmgr.cmd -d $Device power restart --dry-run
```

`status` 查詢開關機狀態。此版 `consumption` 與 `supply` 都讀取 Power 類型感測器。如需持續查看開關機狀態，使用 `power watch`。

| 命令 | Redfish 動作 | 效果 |
| --- | --- | --- |
| `power on` | On | 開機 |
| `power graceful-shutdown` | GracefulShutdown | 要求正常關機 |
| `power restart` | GracefulRestart | 要求正常重啟 |
| `power off` | ForceOff | 強制斷電，可能遺失未儲存資料 |
| `power cycle` | PowerCycle | 斷電後重新上電，會中斷服務 |
| `power reset` | ForceRestart | 強制重啟，可能遺失資料 |

**第 8–11 節與 `log clear` 的實際變更流程**

1. 執行 `device info` 核對別名、主機和埠。本手冊僅以本機模擬器演練。電源和清除事件可能影響實體設備，只有已辨識的回環模擬器可匿名操作。
2. 在選定命令後加 `--dry-run`，核對目標、動作及預覽結果。若設備未宣告該能力或無法選出唯一目標，先停止操作。
3. 確定要變更時，僅移除該行的 `--dry-run`。依畫面輸入動作和主機，例如 `restart`、`127.0.0.1`。不可用 `--yes` 跳過。
4. 收到 `accepted` 表示請求已被接受。用 `power status`、`log list` 或對應查詢驗證結果。逾時、斷線或版本衝突時，先讀取狀態再決定後續操作。

<a id="network"></a>
## 9. BMC 網路

以下網路查詢要求單一 Manager。`network set`、第 10 節的 BIOS 變更與第 11 節的開機變更限本機 `127.0.0.1` 的 Redfish 1.16.0 模擬器。預覽會檢查相關資源、PATCH 能力及 ETag。

| 子命令 | 顯示內容 |
| --- | --- |
| `network info` | 網路介面與 NTP 摘要 |
| `network interface`、`network mac` | 介面狀態、速度和 MAC 位址 |
| `network ipv4`、`network ipv6` | IPv4、IPv6 位址 |
| `network dns`、`network hostname` | DNS 伺服器、主機名稱和完整網域名稱 |
| `network vlan`、`network dhcp` | VLAN 與 DHCPv4、DHCPv6 狀態 |
| `network ntp` | 校時服務狀態與伺服器 |

```powershell
.\bmcmgr.cmd -d $Device network info
.\bmcmgr.cmd -d $Device network set hostname lab-bmc --dry-run
.\bmcmgr.cmd -d $Device network set dhcp on --dry-run
.\bmcmgr.cmd -d $Device network set vlan 120 --dry-run
.\bmcmgr.cmd -d $Device network set ntp on --dry-run
```

一次設定一項，介面設定限單一 `eth0`。主機名稱長 1–63 字元，限英數和連字號，首尾須為英數。`dhcp` 控制 DHCPv4，`ntp` 控制校時，均可用 `on` 或 `off`。VLAN 使用 1–4094 或 `off`。IPv4、IPv6、MAC、DNS 和 NTP 伺服器位址只供讀取。變更後使用對應查詢，例如 `network vlan`。

<a id="bios"></a>
## 10. BIOS 屬性與待套用設定

```powershell
.\bmcmgr.cmd -d $Device bios info
.\bmcmgr.cmd -d $Device bios registry
.\bmcmgr.cmd -d $Device bios attributes
.\bmcmgr.cmd -d $Device bios get PowerProfile
.\bmcmgr.cmd -d $Device bios set PowerProfile Performance --dry-run
.\bmcmgr.cmd -d $Device bios pending
.\bmcmgr.cmd -d $Device bios reset-default --dry-run
```

`info` 顯示 BIOS 版本和登錄表 ID。`registry` 列出可用值、預設值與唯讀限制。`attributes` 顯示所有生效值，`get NAME` 查單項。限單一 System，名稱與值區分大小寫。

| 模擬器屬性 | 可用值 |
| --- | --- |
| `BootMode` | `UEFI`、`Legacy` |
| `HyperThreading`、`VirtualizationTechnology`、`TurboMode` | `Enabled`、`Disabled` |
| `SecureBoot` | `Disabled`、`Enabled` |
| `PowerProfile` | `Balanced`、`Performance`、`PowerSaving` |
| `MemoryFrequency` | `4800`，唯讀 |

實際執行 `set NAME VALUE` 會暫存一項設定。`pending` 顯示下次開機要套用的差異，空物件表示沒有差異。要撤銷單項變更，重新設定為目前生效的值。`reset-default` 會以所有可寫屬性的預設值覆蓋待套用設定。經確認重啟模擬設備後，用 `get` 與 `pending` 比對結果。

<a id="boot"></a>
## 11. 開機順序與指定開機目標

本章適用於 Phase 8.4 開發版。若 `boot --help` 未列出下列命令，請先用 `--version` 確認版本。Phase 7.2 尚未提供此功能。

```powershell
.\bmcmgr.cmd -d $Device boot status
.\bmcmgr.cmd -d $Device boot order
.\bmcmgr.cmd -d $Device boot options
.\bmcmgr.cmd -d $Device boot override pxe once --dry-run
.\bmcmgr.cmd -d $Device boot override usb continuous --dry-run
.\bmcmgr.cmd -d $Device boot override none --dry-run
```

`status` 顯示指定目標 `Target`、模式 `Mode` 和模擬器上次開機目標 `LastBoot`。`order` 按優先順序列出參照碼，從 1 起算。`options` 可核對參照碼、名稱及啟用狀態。限單一 System，永久順序僅供查詢。

`boot override TARGET [MODE]` 的目標可用 `pxe`（網路）、`hdd`（硬碟）、`usb`、`cd`（光碟）或 `bios`（設定畫面）。省略模式時使用 `once`，只影響下次開機。`continuous` 持續生效。`override none` 取消指定，不加模式。設定本身不會觸發重啟。實際套用後，在下次開機前後各查一次 `boot status`。

<a id="redfish"></a>
## 12. Redfish 資源存取

### 匿名讀取與登入

```powershell
.\bmcmgr.cmd -d $Device redfish root
.\bmcmgr.cmd -d $Device redfish get /redfish/v1/Systems -o json
```

從 `root` 回應中的 `@odata.id` 取得實際路徑，使用以 `/redfish/v1/` 開頭的 URI。GET 可彙整集合，最多 32 頁，回應與合併集合上限 4 MiB。服務回傳的絕對連結必須同來源。

一般模擬器查詢可匿名完成。若目標要求登入且已取得授權，使用下列其中一種方式。密碼依隱藏提示輸入，請勿寫在參數、環境變數或檔案中。

```powershell
$User = Read-Host '輸入獲授權的 BMC 使用者名稱'
.\bmcmgr.cmd -d $Device -u $User --auth session redfish root
.\bmcmgr.cmd -d $Device -u $User --auth basic redfish root
```

指定 `-u` 預設使用 SessionService。`basic` 需明確指定。唯讀請求在 Session 過期時最多重新登入一次。登出失敗時遠端工作階段可能仍有效。支援的單次唯讀命令可用 `--password-stdin` 從非互動管線接收單行密碼。請使用可信任的秘密管理工具提供輸入，避免把密碼字串放進命令歷程。

### 通用寫入命令

以下語法接在 `.\bmcmgr.cmd -d $Device -u $User` 後。只使用已授權資源的實際 URI 和符合該資源規格的 JSON。手動啟動的模擬器不提供通用寫入帳密。

| 語法 | 行為 |
| --- | --- |
| `redfish post URI --data FILE --dry-run` | 建立資源或呼叫服務宣告的動作 |
| `redfish patch URI --data FILE --dry-run` | 部分更新，取得 ETag 並使用 If-Match |
| `redfish put URI --data FILE --dry-run` | 替換資源，另需 Allow 明列 PUT |
| `redfish delete URI --dry-run` | 刪除資源，先讀 ETag，不接受資料檔 |

`--data` 讀取單一 JSON 物件，上限 1 MiB。URI 與檔案不可含秘密。預覽可能建立登入工作階段及讀取 ETag。實際寫入需互動終端，核對方法、主機、路徑和資料大小後依提示輸入主機。HTTP 412 表示資源版本已改變，重新讀取後再評估。HTTP 202 最多依 Location 輪詢 10 次。詳見 [Redfish 說明](REDFISH.md)。

<a id="vault"></a>
## 13. 登入資料與可攜式 Vault

`credential` 管理登入帳密，`--ca-file` 驗證伺服器身分。兩者用途不同。Windows 一般模式使用 DPAPI，可攜模式使用 Vault。切換模式前先確認要操作哪套資料。

### Windows 本機登入項目

```powershell
.\bmcmgr.cmd credential provider list
.\bmcmgr.cmd credential status
.\bmcmgr.cmd credential list
.\bmcmgr.cmd credential add labuser --dry-run
```

`provider list` 顯示後端。`status` 檢查環境，`list` 列出 ID 和數量。ID 長 1–64 字元，以小寫英文字母或數字開頭，其餘可加底線和連字號，勿用秘密當 ID。新增時移除 `--dry-run`，依提示重輸 ID、輸入單行帳號與密碼。建立後再選用下列操作。

```powershell
.\bmcmgr.cmd credential test labuser
.\bmcmgr.cmd credential edit labuser --dry-run
.\bmcmgr.cmd credential delete labuser --dry-run
```

`test` 驗證可在本機讀取，不會連線到 BMC。`edit` 修改登入項目，`delete` 刪除項目。受設備引用時先查看同模式的 `device list`，確認後用 `device edit ALIAS --clear-credential` 解除關聯。查詢 BMC 仍須依第 12 節使用 `-u`。

### 準備 Vault

測試包已含 helper。原始碼目錄先檢查 `Test-Path .\helpers\bmcmgr-vault.exe`。缺少時，若需要 Vault，可在已安裝符合 `helpers\vault\go.mod` 要求的 Go（本版 1.25.0）並可取得模組依賴的環境建置。

```powershell
Push-Location .\helpers\vault
try { go build -o ..\bmcmgr-vault.exe . } finally { Pop-Location }
```

預設儲存於 `.\.bmcmgr-vault`。可用 `BMCMGR_VAULT_DIR` 指定可信任的絕對目錄，請使用具私人 ACL 且支援硬連結的 NTFS 位置。`vault` 直接操作可攜式儲存區，讀寫其中帳密時要加 `--portable credential`。

```powershell
.\bmcmgr.cmd vault status
.\bmcmgr.cmd vault init --dry-run
```

`missing` 表示無主檔，確認要建立時執行 `.\bmcmgr.cmd vault init`，按提示確認並輸入兩次主密碼。`locked` 表示已有主檔，無須重建。請妥善保存主密碼。每次存取依提示解鎖，沒有跨程序解鎖或改密碼命令。

```powershell
.\bmcmgr.cmd --portable credential list
.\bmcmgr.cmd --portable credential add labuser --dry-run
.\bmcmgr.cmd vault backup first --dry-run
```

`--portable credential` 沿用本節的 `provider list`、`status`、`list`、`add`、`test`、`edit`、`delete` 語法。可攜設備與一般設備的資料庫各自獨立。

### 備份與還原

1. 實際備份用 `.\bmcmgr.cmd vault backup first`。確認名稱並輸入主密碼，建立 `backup-first.age`。省略名稱時使用 `default`，同名檔案不覆寫。備份名稱遵循登入 ID 的字元規則。
2. 還原前先另名備份目前的 Vault。用 `.\bmcmgr.cmd --portable device list` 檢查並處理引用。跨機移轉請先參閱 [Vault 復原流程](VAULT.md)。
3. 執行 `.\bmcmgr.cmd vault restore first --dry-run`。按提示輸入目的端目前的主密碼及來源備份主密碼。
4. **還原會整體取代主檔，不合併項目。** 確認後才執行 `.\bmcmgr.cmd vault restore first`，輸入備份名稱確認。再用 `.\bmcmgr.cmd --portable credential list` 和來源端主密碼驗證。設備清單需另行備份。

<a id="errors"></a>
## 14. 自動化輸出與故障排除

### PowerShell 讀取 JSON

```powershell
$Raw = .\bmcmgr.cmd -d $Device system info -o json
$Code = $LASTEXITCODE
if ($Code -ne 0) { throw "system info 失敗，結束碼 $Code" }
$Report = $Raw | ConvertFrom-Json
$Report.summary
$Report.results[0].data.Systems | Format-Table
```

一般 JSON 包含 `command`、`results` 與 `summary`。保留 stderr 供診斷，不要用 `2>&1` 混入 JSON。`inventory export` 與 `log export` 直接輸出資料。`watch -o json` 逐行解析。執行其他外部命令前先記下 `$LASTEXITCODE`。

### 結束碼與處理方式

| 結束碼 | 意義 | 建議處理 |
| --- | --- | --- |
| 0 | 命令成功 | 探索仍須逐台查看 `status` |
| 1 | 設定、檔案或資料庫錯誤 | 查路徑、權限、檔案格式、資料模式與重複記錄 |
| 2 | Invalid arguments | 檢查拼字、引號、參數、空變數及清單是否存在 |
| 3 | Connection failed | 確認模擬器仍在執行、主機與埠正確 |
| 4 | Authentication failed | 確認資源是否需登入、帳密是否正確。舊模擬器未載入新功能時請重啟 |
| 5 | Permission denied | 確認該帳號有目標資源的操作權限 |
| 6 | 功能未支援或缺少工具 | 查 `diag dependencies`、Vault helper 及設備支援的動作 |
| 7 | Timeout | 先讀回目前狀態，再評估網路與 `-t` |
| 9 | 無法取得登入資料 | 查 provider、ID、目錄權限、主密碼與互動終端 |
| 10 | TLS 驗證失敗 | 核對 `ca_file`、主機、埠、憑證有效期，依第 3 節更新 |
| 11 | Redfish 請求或回應異常 | 查看資源路徑、版本衝突或探索是否沒有可儲存的設備 |
| 12 | 已取消 | 確認輸入、終端及設備資料是否在確認時改變 |

### 常見 PowerShell 問題

- **找不到 bmcmgr.cmd**　用 `Get-Location` 和 `Test-Path .\bmcmgr.cmd` 確認目錄。PowerShell 從目前目錄執行要保留開頭的 `.\`。
- **最後多了一個反斜線**　例如 `--save\` 會被視為不同參數。命令應結束於 `--save`。請複製完整一行，不要在行尾加 `\`。
- **找不到清單**　用 `Test-Path -LiteralPath $Manifest` 檢查。視窗重開後需重新設定變數，模擬器重啟後需重新取得檔案。不要輸入字面值 `NEW_FOLDER`。
- **看不到已儲存設備**　核對 `--portable`、Windows 帳戶及專案位置。未加 `--save` 的探索不會儲存。
- **清單中有設備但連不上**　先查 `device info`，再做 `device ping`。記錄存在不保證目前在線。若 TLS 通過但出現錯誤碼 4，請轉查登入需求。
- **需要進一步回報**　附上版本、已遮蔽的命令、結束碼與錯誤文字。移除實際設備位址、使用者名稱、Token、密碼和私鑰。

延伸閱讀：[模擬器操作](SIMULATOR.md) · [CLI 參考](CLI.md) · [測試記錄](TESTING.md) · [開發規劃](ROADMAP.md)
