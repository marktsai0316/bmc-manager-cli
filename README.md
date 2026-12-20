# BMC Manager CLI (bmcmgr)

bmcmgr 是以 Bash 5 開發的 Redfish 命令列工具，可登錄 BMC、查詢網路設定與硬體清冊、監控感測器、讀取事件記錄及控制電源。

**Phase 8.4 · `0.8.0-dev.4` 開發版**　目前只在本機模擬器驗證，尚未發布正式版。IPMI 2.0、SSH 與批次管理仍在[規劃中](docs/ROADMAP.md)。

[Windows PowerShell 使用手冊](docs/WINDOWS.md) · [模擬器完整教學](docs/SIMULATOR.md) · [命令參考](docs/CLI.md) · [Windows 打包說明](docs/PACKAGING.md) · [變更紀錄](CHANGELOG.md)

## Windows 快速入門

以下流程會在本機資料庫登錄一台模擬設備，並查詢健康與電源狀態。請用兩個 PowerShell 視窗開啟同一個專案或解壓目錄。

### 1. 視窗 A 啟動模擬器

**從原始碼執行**需安裝 Git for Windows、Python 3 和 jq。Git for Windows 提供 Bash、curl 和 OpenSSL。若 jq 不在 PATH，可將 [jq Windows x64](https://github.com/jqlang/jq/releases/tag/jq-1.8.2) 放到 `helpers\windows\jq.exe`。

```powershell
git clone https://github.com/marktsai0316/bmc-manager-cli.git
cd bmc-manager-cli
.\bmcmgr.cmd diag dependencies
python simulator/redfish.py --port 8443
```

**已有 Windows 測試 ZIP** 時，請完整解壓，在解壓目錄改用內附的 Python 啟動。

```powershell
.\runtime\python\python.exe simulator\redfish.py --port 8443
```

保持視窗 A 開啟。找到 `discover --simulator` 那一行，複製引號內的 `instances.json` 完整路徑。

### 2. 視窗 B 探索並儲存設備

在專案或解壓目錄執行下列命令。看到提示時貼上路徑，不含引號。

```powershell
.\bmcmgr.cmd --version
$Manifest = Read-Host '輸入 instances.json 路徑'
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '探索失敗，請檢查視窗 A 的清單路徑' }
$Device = $Saved.results[0].data.candidates[0].alias
if (-not $Device) { throw '未取得設備別名，請確認模擬器仍在執行' }
.\bmcmgr.cmd device list
.\bmcmgr.cmd device info $Device
```

確認主機為 `127.0.0.1`、連接埠為 `8443`。`$Device` 取自這次探索的結果，不必猜測設備別名。

### 3. 在視窗 B 查詢與監控

```powershell
.\bmcmgr.cmd -d $Device diag
.\bmcmgr.cmd -d $Device system info
.\bmcmgr.cmd -d $Device health
.\bmcmgr.cmd -d $Device power status
.\bmcmgr.cmd -d $Device sensor watch --interval 2 --count 3
.\bmcmgr.cmd -d $Device log critical
```

感測器查詢執行三次，每次間隔兩秒。若要測試異常事件，請參閱[故障模擬教學](docs/SIMULATOR.md)。電源變更與清除日誌會寫入目標設備，請先核對目標並用 `--dry-run` 預覽。

### 4. 查詢網路並預覽設定

在視窗 B 沿用步驟 2 的 `$Device`。第一行顯示網路介面與 NTP 資訊，第二行以 JSON 列出 IPv4 位址，第三行預覽 VLAN 變更，不會寫入。

```powershell
.\bmcmgr.cmd -d $Device network info
.\bmcmgr.cmd -d $Device network ipv4 -o json
.\bmcmgr.cmd -d $Device network set vlan 42 --dry-run
```

`network set` 僅支援本機模擬器，可修改主機名稱、DHCPv4、VLAN 與 NTP 開關。詳見[操作與驗證](docs/SIMULATOR.md)及[命令限制](docs/CLI.md)。

### 5. 查詢 BIOS 與預覽變更

沿用視窗 B 的 `$Device`。新啟動的模擬器預設為 `UEFI`。以下範例只預覽，不會產生待套用設定。

```powershell
.\bmcmgr.cmd -d $Device bios info
.\bmcmgr.cmd -d $Device bios registry
.\bmcmgr.cmd -d $Device bios get BootMode
.\bmcmgr.cmd -d $Device bios set BootMode Legacy --dry-run
.\bmcmgr.cmd -d $Device bios pending
```

`bios set` 和 `bios reset-default` 只允許寫入本機模擬器。實際寫入後要重啟模擬設備才會生效。請參閱[模擬器教學](docs/SIMULATOR.md)了解如何驗證及還原。

### 6. 查詢開機順序與預覽 PXE 開機

```powershell
.\bmcmgr.cmd -d $Device boot status
.\bmcmgr.cmd -d $Device boot order
.\bmcmgr.cmd -d $Device boot options
.\bmcmgr.cmd -d $Device boot override pxe --dry-run
```

`boot override` 只允許寫入本機模擬器。預設為一次性，指定 `continuous` 可持續使用同一目標，以 `boot override none` 取消。原始順序不會改變。詳見[開機驗證步驟](docs/SIMULATOR.md)。

### 7. 檢查儲存設備與 RAID

在視窗 B 沿用 `$Device`，查詢控制器、實體硬碟、邏輯磁碟區與健康狀態。所有 Storage 命令均為唯讀。

```powershell
.\bmcmgr.cmd -d $Device storage list
.\bmcmgr.cmd -d $Device storage controller
.\bmcmgr.cmd -d $Device storage drive
.\bmcmgr.cmd -d $Device storage drive Drive1 -o json
.\bmcmgr.cmd -d $Device storage volume
.\bmcmgr.cmd -d $Device storage raid
.\bmcmgr.cmd -d $Device health storage
```

正常模擬器有 8 台硬碟，RAID 5 與 RAID 1 各一組。要驗證硬碟故障與降級，可依[模擬器教學](docs/SIMULATOR.md)使用 `--fault drive` 啟動。

### 8. 查詢與預覽 BMC 帳號

```powershell
.\bmcmgr.cmd -d $Device user list
.\bmcmgr.cmd -d $Device user add demo Operator --dry-run
```

預覽不會建立帳號。實際變更限本機模擬器，需以 `--admin-prompt` 啟動並為 `tester` 設定臨時測試密碼。此模式下其他模組的寫入也需登入。請依[帳號管理教學](docs/SIMULATOR.md)重新登錄模擬器後操作。`user` 管理 BMC 帳號，`credential` 管理本機保存的登入資料，兩者不會同步。

### 9. 盤點韌體與預檢測試檔

沿用視窗 B 的 `$Device`，在專案或測試包根目錄執行。

```powershell
.\bmcmgr.cmd -d $Device firmware inventory
.\bmcmgr.cmd -d $Device firmware status
.\bmcmgr.cmd -d $Device firmware update --target bmc --file .\simulator\firmware\bmc.bin --dry-run -o json
```

預期結果是 `CurrentVersion=2.10`、`NewVersion=2.11`、`Uploaded=false`。這兩個版本是模擬值。預檢只接受隨附的 BMC 或 BIOS 模擬資料檔，不上傳、不刷寫，也不驗證真實廠商映像。請參閱[模擬器教學](docs/SIMULATOR.md)。

### 10. 追蹤模擬工作

沿用視窗 B 的 `$Device`。工作 1 在第一次讀取後約 12 秒完成。工作 2 會持續執行，可用來預覽取消。

```powershell
.\bmcmgr.cmd -d $Device task list
.\bmcmgr.cmd -d $Device task wait 1 --interval 2 --wait-timeout 30
.\bmcmgr.cmd -d $Device task status 2
.\bmcmgr.cmd -d $Device task cancel 2 --dry-run
```

按 Ctrl+C 只停止本機追蹤。逾時後用 `task status ID` 查詢最新結果。工作是模擬器預設的範例，韌體預檢不會建立工作。實際取消僅限本機模擬器，詳見[操作教學](docs/SIMULATOR.md)。

### 11. 執行本機韌體模擬更新

確認 `$Device` 指向本次的 `127.0.0.1` 模擬器。執行第一行後核對版本及目標，依序輸入 `bmc`、`127.0.0.1`，各按 Enter。使用管理員模式時請在 `firmware` 前加 `-u tester`。

```powershell
.\bmcmgr.cmd -d $Device firmware update --target bmc --file .\simulator\firmware\bmc.bin --wait
.\bmcmgr.cmd -d $Device firmware bmc
```

`--wait` 會先執行預檢，再建立模擬工作。只有工作完成且回讀版本為 `2.11` 時才顯示 `Verified`。程式不會傳送檔案或刷寫硬體。若斷線或逾時，先用 `task list` 和 `firmware inventory` 確認結果，請勿直接重送。[模擬器教學](docs/SIMULATOR.md)另有 BIOS 與失敗情境。

### 12. 預覽虛擬光碟掛載

```powershell
.\bmcmgr.cmd -d $Device media list
.\bmcmgr.cmd -d $Device media insert --url https://media.example.test/os.iso --dry-run
.\bmcmgr.cmd -d $Device media status
```

預覽後 `Inserted` 仍為 `false`。完整的[掛載、光碟開機與卸載步驟](docs/SIMULATOR.md)只在本機模擬器執行，不下載 ISO。

### 13. 停止與重新啟動

回到視窗 A，輸入 `q` 再按 Enter，或按 Ctrl+C。看到 `Simulator stopped.` 即表示已停止。重新啟動會產生新的測試憑證，請用新清單重做步驟 2，更新已登錄的 CA 路徑。

| 常見問題 | 處理方式 |
| --- | --- |
| `device list` 沒有新設備 | 探索預設只顯示結果。加上 `--save`，並確認兩個命令使用相同的 `--portable` 設定。 |
| `Invalid arguments` | 請用 `--save`，移除尾端多餘的反斜線。 |
| 重新啟動後出現 CA 更新提示 | 手動登錄的設備需核對端點和新 CA 路徑，確認相符後輸入 `yes`。 |

## 命令列與設定

Windows 已安裝 Git for Windows 時，可在專案根目錄用 PowerShell 或 CMD 執行以下命令。

```powershell
.\bmcmgr.cmd --version
.\bmcmgr.cmd --help
.\bmcmgr.cmd diag dependencies
.\bmcmgr.cmd config list -o json
```

Windows ZIP 優先使用 `runtime\usr\bin\bash.exe`，再查找 `runtime\bin\bash.exe` 和 Git Bash。原始碼不含打包的執行環境。參數遵循 CMD 的引號與展開規則，請勿傳入密碼或不受信任的命令字串。

在專案根目錄使用 Bash 5+（Windows 可使用 Git Bash）。

```bash
bash bin/bmcmgr --help
bash bin/bmcmgr --version
bash bin/bmcmgr diag dependencies
bash bin/bmcmgr config list -o json
bash bin/bmcmgr config get timeout
bash bin/bmcmgr --portable config list
```

Linux 讀取 `$XDG_CONFIG_HOME/bmcmgr/config.json`（預設 `~/.config/bmcmgr/config.json`），Git Bash 讀取 `%LOCALAPPDATA%/bmcmgr/config.json`。指定 `--portable` 時只讀專案內的 `configs/config.json`。設定檔可省略，存在時需 jq。僅接受以下三個非機密欄位，範例亦為預設值。

```json
{"output":"table","timeout":30,"retry":2}
```

優先順序為命令列、JSON、預設值。支援 `-o table|json`、`-t` 正整數秒與 `--retry` 非負整數，數值上限 2147483647。只有 config 命令讀取檔案。`diag dependencies` 回報工具是否存在，`-d ALIAS diag` 則驗證 HTTPS、TLS 及 Redfish 版本。Redfish 的 `--retry` 限 0 至 5。執行 `bash tests/check.sh` 需要 jq、Bats ≥ 1.5、ShellCheck、shfmt。離線模擬器只接受 `bash simulator/mock.sh GET /redfish/v1/`。

## 設備管理

需要 Python 3（含標準函式庫 sqlite3）及 jq。無須另裝 sqlite3 命令列工具。在 PowerShell 執行 `.\bmcmgr.cmd device list` 查看已登錄設備，或用 `python tests/devices.py` 執行隔離測試。詳見 [多台模擬器操作教學](docs/SIMULATOR.md) 與 [資料庫說明](docs/DATABASE.md)。

## Linux 本機 Redfish 測試

需要 Bash 5、支援 `%{header_json}` 的 curl、jq、Python 3 和 OpenSSL。執行 `python3 simulator/redfish.py` 後，在另一個終端輸入 `bash bin/bmcmgr `，再貼上模擬器印出的整行 `-H 127.0.0.1` 參數。將末尾的 `redfish root` 換成 `diag redfish` 可檢查服務版本。

若要自動驗證認證及錯誤流程，可執行 `python3 tests/redfish.py`。這些測試只連線至 127.0.0.1。參閱 [Redfish 命令與限制](docs/REDFISH.md)。

## 本機憑證管理

先預覽操作。以下指令不會建立憑證。

```powershell
.\bmcmgr.cmd credential provider list
.\bmcmgr.cmd credential status
.\bmcmgr.cmd credential list
.\bmcmgr.cmd credential add demo --dry-run
```

確認後執行 `.\bmcmgr.cmd credential add demo`，依提示再次輸入 ID、帳號、密碼。密碼不回顯。請勿將密碼放在命令列。ID 會出現在清單和診斷訊息，請使用不含敏感資訊的代號。可用 `credential test demo` 驗證本機讀取；不會登入 BMC。`edit` 會更換帳密，`delete` 會刪除憑證，兩者皆支援先用 `--dry-run` 預覽。

- Windows 須允許執行本機 Windows PowerShell 5.1 腳本。使用 DPAPI CurrentUser，密文位於目前使用者的 LocalApplicationData 下的 `bmcmgr-credentials`。開發版預期 Windows 安裝在 C:\Windows。
- Linux 使用 `bash bin/bmcmgr credential status`。需要系統 Python 3.9+、SecretStorage 3.x（Ubuntu 套件 `python3-secretstorage`）、桌面 D-Bus 與已解鎖的預設 Secret Service collection。缺少服務或鎖定時回傳 9。僅使用測試快取不會啟用系統用戶端。
- 設備可關聯憑證 ID。已被引用的憑證須先解除關聯才能修改或刪除。請避免並行修改。建議先用測試帳密評估。詳見 [CLI](docs/CLI.md)。

## Portable Vault

從 Git 取得原始碼後需先建置 Go helper（Go 1.25+）。已建置的電腦不必重複此步驟。Windows 在專案根目錄執行 `go -C helpers/vault build -trimpath -o ../bmcmgr-vault.exe .`，Linux 執行 `go -C helpers/vault build -trimpath -o ../bmcmgr-vault .`。

```powershell
.\bmcmgr.cmd vault status
.\bmcmgr.cmd vault init
.\bmcmgr.cmd --portable credential add demo
.\bmcmgr.cmd --portable credential list
.\bmcmgr.cmd vault backup first
.\bmcmgr.cmd vault restore first --dry-run
```

首次初始化依提示輸入 `default`，再輸入兩次主密碼。請使用獨立、足夠長的主密碼並妥善保存，遺失後無法重設。每次操作都要重新解鎖。一般 `credential` 命令仍使用作業系統後端，兩種儲存區不會自動同步。

**還原會取代整個 Vault**，並沿用備份的主密碼。請先備份目前版本。預設位置為專案根目錄下的 `.bmcmgr-vault`，備份與原檔在同一目錄，另存一份到獨立媒體才能防止磁碟損壞。跨平台搬移與權限需求見 [Vault 使用說明](docs/VAULT.md)。

## 使用限制與後續規劃

目前只驗證本機回環模擬器。探索僅讀取指定的模擬器清單。設備登錄的憑證 ID 不會自動用於 Redfish 登入。僅操作獲授權的設備，請勿將密碼放在命令列。

下一階段規劃 IPMI、SSH 與 OEM 外掛。其他目標及驗證狀態見 [路線圖](docs/ROADMAP.md) 與 [測試記錄](docs/TESTING.md)。

## 專案文件與開發
- [正式計畫](plan.md)、[架構](architecture.md)、[AI Agent 規範](AGENTS.md)、[安全](SECURITY.md)
- [CLI](docs/CLI.md)、[Database](docs/DATABASE.md)、[Redfish](docs/REDFISH.md)、[Discovery](docs/DISCOVERY.md)、[Plugin](docs/PLUGIN.md)
- [測試](docs/TESTING.md)、[Simulator](docs/SIMULATOR.md)、[Packaging](docs/PACKAGING.md)、[Roadmap](docs/ROADMAP.md)
- [貢獻規範](CONTRIBUTING.md)、[變更紀錄](CHANGELOG.md)

專案授權規劃 MIT，第三方元件遵循各自授權。正式 LICENSE 與 Release 尚未建立。
