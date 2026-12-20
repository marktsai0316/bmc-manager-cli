# BMC Manager CLI (bmcmgr)

以 Bash 5.x 開發的 BMC 命令列管理工具，面向企業內網與本地部署，規劃支援 Redfish、IPMI 2.0、SSH、單台及批次管理。

**狀態：Phase 0 設計文件 v1.0，尚無可執行程式。以下為未來預期命令，不是現有可執行功能。**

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

專案授權規劃 MIT，第三方元件遵循各自授權。正式 LICENSE、Repository、CI 與 Release 尚未建立。
