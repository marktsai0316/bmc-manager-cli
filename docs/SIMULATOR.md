# BMC 模擬器測試教學

## 模擬器能做什麼？

BMC 是伺服器上的基板管理控制器，管理工具可以透過 Redfish API 查詢設備資訊。這個模擬器在你的電腦上提供部分 Redfish API，讓你不用連接實體伺服器，就能用 `bmcmgr` 練習探索設備、驗證 HTTPS 連線及管理本機設備清單。

## 工作原理

1. **啟動服務**。在視窗 A 執行 `simulator/redfish.py` 後，每台模擬設備都只接受來自本機的連線。它們共用 `127.0.0.1`，由作業系統分配不同的連接埠（`$BmcPort`）。
2. **驗證連線**。模擬器為每台設備產生臨時憑證。在視窗 B 執行 `bmcmgr` 時，透過 `--ca-file "$CA"` 指定該設備的 CA 憑證檔案，讓 CLI 驗證伺服器憑證，再讀取模擬器回傳的測試資料。
3. **探索多台設備**。啟動兩台以上時，模擬器會把每台設備的位址、連接埠和 CA 憑證路徑寫入 `instances.json`。`discover --simulator` 會依清單逐台查詢 Redfish 版本，不會掃描區域網路，也不會自動將設備存入資料庫。

### `instances.json` 裡有哪些資料？

`instances.json` 是本次啟動的設備清單，由模擬器自動建立。每筆資料代表一台設備。以下是兩台設備的範例，實際路徑和連接埠以視窗 A 的輸出為準。

```json
[
  { "host": "127.0.0.1", "port": 62235, "ca": "C:\\Temp\\tmpA\\ca.pem" },
  { "host": "127.0.0.1", "port": 62237, "ca": "C:\\Temp\\tmpB\\ca.pem" }
]
```

| 欄位 | 用途 | 對應的 CLI 參數 |
| --- | --- | --- |
| `host` | 模擬設備的本機 IP 位址 | `-H` |
| `port` | 該設備的 HTTPS 連接埠 | `--port` |
| `ca` | 簽發該設備伺服器憑證的憑證授權單位（CA）的憑證檔案路徑 | `--ca-file` |

JSON 用 `\\` 表示一個反斜線。PowerShell 的 `ConvertFrom-Json` 會自動還原路徑，例如第一筆的 `ca` 會讀成 `C:\Temp\tmpA\ca.pem`。

### `--ca-file` 要指定哪個檔案？

探索多台設備時，將 **`instances.json` 的路徑** 傳給 `discover --simulator`，CLI 會自行讀取每筆資料的 `ca`。直接查詢一台設備時，將 **該設備的 `ca.pem` 路徑** 傳給 `--ca-file`，讓 CLI 在建立 HTTPS 連線時驗證伺服器憑證。

每台模擬設備都有自己的臨時 CA。以上例來說，連接埠 `62235` 必須搭配 `tmpA` 下的 `ca.pem`。若誤用 `tmpB` 下的同名檔案，憑證驗證就會失敗。請從同一筆資料取得 `$BmcPort` 和 `$CA`，再執行下列指令。

```powershell
.\bmcmgr.cmd -H 127.0.0.1 --port $BmcPort --ca-file "$CA" redfish root
```

## 常見使用情境

| 想完成的任務 | 操作方式 |
| --- | --- |
| 確認 CLI 能透過 HTTPS 讀取設備資訊 | 啟動一台模擬器，執行 `redfish root`，查看回傳的 `RedfishVersion`。 |
| 確認兩台設備都能連線 | 用 `--count 2` 啟動兩台模擬器，執行 `discover --simulator`，確認兩個連接埠都顯示 `online`。 |
| 練習用別名管理設備 | 用 `device add` 將設備存入本機資料庫，再用 `device ping` 測試連線。 |

正常停止模擬器後，臨時憑證和清單會刪除，已註冊的本機設備記錄會保留。重新啟動後，請重新取得連接埠和 CA 憑證路徑，並更新已儲存的連接埠。

## Windows PowerShell 逐步操作

### 如何停止模擬器

在啟動模擬器的視窗輸入 `q` 再按 Enter，或按 Ctrl+C。看到 `Simulator stopped.` 代表所有實例已結束並清理臨時檔案。若視窗正在選取文字，先按 Esc。舊程序不會自動載入修正，須先結束再重新啟動。

### 1. 在兩個 PowerShell 視窗進入專案根目錄

以下為本機路徑，其他電腦請換成實際位置。

```powershell
Set-Location "C:\Users\Mark\Documents\ChatGPT\new project\bmc-manager-cli"
python --version
.\bmcmgr.cmd --version
.\bmcmgr.cmd diag dependencies
```

需要 Python 3、Git for Windows 的 Bash 和 OpenSSL，以及 curl 和 jq。確認 bash、curl、jq 顯示 available。缺少 jq 時參閱 [README](../README.md)。

### 2. 視窗 A 啟動模擬器

```powershell
python simulator/redfish.py
```

保持視窗開啟。複製輸出中從 `-H 127.0.0.1` 到 `redfish root` 的整行。每次重啟都要重新複製，連接埠和測試憑證路徑會改變。

### 3. 視窗 B 查詢服務

在下列提示出現後貼上剛才複製的整行，按 Enter。這段程式只擷取連接埠與 CA 檔案路徑。

```powershell
$line = Read-Host '貼上視窗 A 的整行參數'
if ($line -notmatch '^-H 127\.0\.0\.1 --port (\d+) --ca-file "([^"]+)" redfish root$') {
    throw '參數格式不符，請重新複製'
}
$BmcPort = $Matches[1]
$CA = $Matches[2]
$BMC = @('-H', '127.0.0.1', '--port', $BmcPort, '--ca-file', $CA)
.\bmcmgr.cmd @BMC redfish root
.\bmcmgr.cmd @BMC diag redfish
$LASTEXITCODE
```

預期看到 RedfishVersion 1.16.0、Status ok，結束碼為 0。要檢視完整 JSON 可執行下列命令。

```powershell
.\bmcmgr.cmd @BMC redfish root -o json | ConvertFrom-Json | ConvertTo-Json -Depth 10
```

### 4. 視窗 B 確認錯誤處理

```powershell
.\bmcmgr.cmd -H 127.0.0.1 --port $BmcPort redfish root
$LASTEXITCODE  # 10，未提供測試 CA
.\bmcmgr.cmd @BMC redfish get /redfish/v1/Systems
$LASTEXITCODE  # 4，未登入
.\bmcmgr.cmd @BMC redfish get /redfish/v1/../test
$LASTEXITCODE  # 2，拒絕不合法路徑
```

### 5. 執行自動測試並關閉服務

```powershell
python tests/redfish.py
```

預期顯示 `Redfish HTTPS tests passed`。自動測試自行啟動獨立服務，使用隨機帳密測試登入與登出。手動模式不顯示密碼。回視窗 A 按 Ctrl+C 停止服務並清理暫存憑證。

## Phase 4 多台模擬器與設備管理

在視窗 A 執行以下命令，保持視窗開啟。

```powershell
python simulator/redfish.py --count 2
```

### 在視窗 B 使用 instances.json 探索設備

啟動兩台以上的模擬器時，視窗 A 會印出以 `discover --simulator` 開頭的命令參數。在視窗 B 輸入 `.\bmcmgr.cmd `，再貼上該行完整參數。

也可以用 PowerShell 的 `$env:TEMP` 代表 Windows 暫存資料夾。例如，若視窗 A 顯示的路徑是 `C:\Users\Mark\AppData\Local\Temp\tmp_89egkio\instances.json`，可執行以下命令：

```powershell
.\bmcmgr.cmd discover --simulator "$env:TEMP\tmp_89egkio\instances.json"
```

**每次啟動都要把 `tmp_89egkio` 換成本次顯示的資料夾名稱。** 保留雙引號，讓 PowerShell 展開環境變數。若找不到檔案，請確認視窗 A 仍在執行，並用以下命令檢查路徑：

```powershell
Test-Path "$env:TEMP\tmp_89egkio\instances.json"
```

若回傳 `False`，請重新複製視窗 A 的路徑。模擬器正常關閉後會刪除這份清單。

### 自動選取最新的 instances.json

在視窗 B 執行以下命令，依最後修改時間選取最新的清單，省去手動替換暫存路徑的步驟。

```powershell
$file = Get-ChildItem "$env:TEMP\tmp*\instances.json" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $file) {
    throw '找不到 instances.json，請先在視窗 A 執行 python simulator/redfish.py --count 2 並保持執行。'
}
.\bmcmgr.cmd discover --simulator "$($file.FullName)"
```

若同時執行多組模擬器，最新的清單可能屬於其他組。可先輸入 `$file.FullName` 核對視窗 A 顯示的路徑，或用上方的手動方式指定清單。

探索成功時應看到每台模擬器的連接埠及 `online` 狀態。`discover` 只查詢，不會自動儲存。要讓設備出現在 `device list`，請繼續以下步驟。

### 從清單取得 `$BmcPort` 和 `$CA`

在視窗 B 確認 `$file.FullName` 與視窗 A 顯示的路徑一致，再執行下列指令。若先前手動輸入探索命令，請先執行上一節的程式碼設定 `$file`。

```powershell
$Instances = Get-Content -LiteralPath $file.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
$index = 0
$BmcPort = $Instances[$index].port
$CA = $Instances[$index].ca
.\bmcmgr.cmd -H 127.0.0.1 --port $BmcPort --ca-file "$CA" redfish root
```

`$index = 0` 選取第一台設備。要測試第二台，將它改成 `$index = 1` 並重新執行整段指令。這樣連接埠（`$BmcPort`）和 CA 憑證路徑（`$CA`）就會來自同一台設備。模擬器重啟後，請從上一節重新選取清單，再執行本節指令。

### 註冊設備並測試連線

沿用上一節設定的 `$BmcPort` 和 `$CA`，也可以依本頁步驟 3 手動設定。以下命令會在本機資料庫建立示範設備。先確認 `demo01` 尚未使用，依提示輸入 add 或 edit。

```powershell
.\bmcmgr.cmd device list
.\bmcmgr.cmd device add demo01 -H 127.0.0.1 --port $BmcPort --dry-run
.\bmcmgr.cmd device add demo01 -H 127.0.0.1 --port $BmcPort
.\bmcmgr.cmd device info demo01
.\bmcmgr.cmd device ping demo01 --ca-file $CA
.\bmcmgr.cmd -d demo01 --ca-file $CA redfish root
.\bmcmgr.cmd device export
```

模擬器重啟後，重新取得連接埠和 CA，再用 `.\bmcmgr.cmd device edit demo01 --port $BmcPort` 更新。測試完只移除自己新增的示範記錄，執行 `.\bmcmgr.cmd device remove demo01` 後輸入 remove。最後在視窗 A 按 Ctrl+C。

## 後續設計規劃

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
