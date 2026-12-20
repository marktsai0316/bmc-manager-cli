# BMC Manager CLI (bmcmgr)

以 Bash 5.x 開發的 BMC 命令列管理工具，面向企業內網與本地部署，規劃支援 Redfish、IPMI 2.0、SSH、單台及批次管理。

**Phase 5 開發版 0.5.0-dev.1** 新增唯讀硬體查詢、感測器及清冊匯出。參閱 [PowerShell 教學](docs/SIMULATOR.md)，從固定埠啟動、探索與儲存設備到查詢和匯出。僅完成本機模擬器驗證，尚未發布。

## 從原始碼執行
Windows 已安裝 Git for Windows 時，可在專案根目錄用 PowerShell 或 CMD 執行以下命令。

```powershell
.\bmcmgr.cmd --version
.\bmcmgr.cmd --help
.\bmcmgr.cmd diag dependencies
.\bmcmgr.cmd config list -o json
```

啟動檔優先使用專案的 `runtime\bin\bash.exe`，再查找系統或個人預設安裝位置的 Git Bash。開發版尚未附帶 runtime。參數遵循 CMD 的引號與展開規則，請勿傳入密碼或不受信任的命令字串。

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

優先順序為命令列、JSON、預設值。支援 `-o table|json`、`-t` 正整數秒與 `--retry` 非負整數，數值上限 2147483647。只有 config 命令讀取檔案。diag 僅回報工具是否存在，缺少工具仍可完成查詢。執行 `bash tests/check.sh` 需要 jq、Bats ≥ 1.5、ShellCheck、shfmt。離線模擬器只接受 `bash simulator/mock.sh GET /redfish/v1/`。

## 設備管理

需要 Python 3（含標準函式庫 sqlite3）及 jq。無須另裝 sqlite3 命令列工具。在 PowerShell 執行 `.\bmcmgr.cmd device list` 查看已登錄設備，或用 `python tests/devices.py` 執行隔離測試。詳見 [多台模擬器操作教學](docs/SIMULATOR.md) 與 [資料庫說明](docs/DATABASE.md)。

## 本機 Redfish 範例

需要 Bash 5、支援 `%{header_json}` 的 curl 以及 jq。Windows 可把已驗證的 [jq Windows x64](https://github.com/jqlang/jq/releases/tag/jq-1.8.2) 放在 `helpers/windows/jq.exe`，本機執行檔不納入 Git。

1. 在專案根目錄執行 `python simulator/redfish.py`（Linux 使用 `python3`）。模擬器需要 Python 3 和 OpenSSL，Windows 預設使用 Git for Windows 的 OpenSSL。
2. 保持該視窗開啟。在另一個 PowerShell 視窗輸入 `.\bmcmgr.cmd `，接著貼上模擬器印出的完整參數。Linux 則使用 `bash bin/bmcmgr ` 加上同一組參數。
3. 將最後的 `redfish root` 換成 `diag redfish` 可檢查服務版本。完成後在第一個視窗按 Ctrl+C。每次啟動會產生新的連接埠和臨時測試憑證。

若要自動驗證認證及錯誤流程，可執行 `python tests/redfish.py`。這些測試只連線至 127.0.0.1。參閱 [Redfish 命令與限制](docs/REDFISH.md)。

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
- 本版不支援非互動修改、設備關聯或並行修改。建議先用測試帳密評估。詳見 [CLI](docs/CLI.md)。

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

## 規劃功能
- BMC 探索、註冊、SQLite 資產管理、群組與 Rack。
- System、BMC、Inventory、Power、Sensor、Health、Event Log。
- Network、BIOS、Boot、Storage、User、Firmware、Virtual Media。
- Redfish 通用 API、OEM Plugin、Batch、Interactive Shell、Script Mode。
- Local credential 與 Portable Vault、安全 TLS、稽核與報告。

## 平台與部署
Windows 10/11 x64 目標為 Portable ZIP，含 Bash 與必要 DLL；Linux Ubuntu 22.04/24.04 x64 使用 Native Bash；Linux ARM64、Docker、WSL2 等依發布矩陣確認。無必要外部網際網路依賴，操作對象須在使用者授權範圍。

正式發行後 Linux 預計使用 `bmcmgr`，Windows 使用 `bmcmgr.cmd`（CMD/PowerShell）；安裝及打包規格見 [PACKAGING.md](docs/PACKAGING.md)。

## 預期快速入門（尚未實作）
```bash
bmcmgr --help
bmcmgr --version
bmcmgr diag dependencies
bmcmgr credential add cred-001
bmcmgr device add server01 --host 192.168.1.101 --credential cred-001
bmcmgr -d server01 system info
bmcmgr -d server01 health
bmcmgr -d server01 sensor list -o json
```

密碼採隱藏輸入；不要把密碼附在命令列。域名及 IP 僅為範例。裝置可能不提供所有 Redfish 資源；寫入操作須依安全確認策略執行。

## 專案文件與開發
- [正式計畫](plan.md)、[架構](architecture.md)、[AI Agent 規範](AGENTS.md)、[安全](SECURITY.md)
- [CLI](docs/CLI.md)、[Database](docs/DATABASE.md)、[Redfish](docs/REDFISH.md)、[Discovery](docs/DISCOVERY.md)、[Plugin](docs/PLUGIN.md)
- [測試](docs/TESTING.md)、[Simulator](docs/SIMULATOR.md)、[Packaging](docs/PACKAGING.md)、[Roadmap](docs/ROADMAP.md)
- [貢獻規範](CONTRIBUTING.md)、[變更紀錄](CHANGELOG.md)

專案授權規劃 MIT，第三方元件遵循各自授權。正式 LICENSE 與 Release 尚未建立。
