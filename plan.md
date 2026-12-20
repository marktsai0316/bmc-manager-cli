# BMC Manager CLI — Project Plan v1.0

- 專案：BMC Manager CLI
- Repository：`bmc-manager-cli`（[GitHub](https://github.com/marktsai0316/bmc-manager-cli)）
- CLI 名稱：`bmcmgr`
- 階段：Phase 7.3 開發版 `0.7.0-dev.3`
- 文件日期：2026-12-20
- 文件狀態：本文保留完整需求基準。可用功能見 [CLI](docs/CLI.md)，驗收範圍見 [測試記錄](docs/TESTING.md)。尚未正式發布。

## 1. 目標與範圍

建立供機房、企業內網、開發實驗室使用的 BMC CLI；可對單台、多台、群組及機櫃查詢、監控、設定與維護，亦可作為自動化腳本的穩定介面。通用 Redfish 功能優先，IPMI 2.0 LAN 與 SSH 為後續協定擴充，OEM 透過可信任插件處理。支援 OpenBMC、eBMC 與不同廠牌 BMC；實際功能取決於設備提供的服務、資源及權限，不保證所有設備支援全部命令。

採 Bash 5.x 模組化設計，Windows 與 Linux 共用核心，英文命令、繁體中文文件及註解；基本工具為 curl、jq、sqlite3、Coreutils、CA 憑證。網路管理不須依賴外部雲端服務。發布時須提供離線使用說明、第三方授權與依賴鎖定。專案授權規劃為 MIT（第三方元件另依其授權）。

不包含 GUI、中央 SaaS 服務、預設背景常駐掃描或自行研發加密演算法。GUI 共用底層介面僅是未來可能方向。

## 2. 執行平台

| 優先級 | 平台 | 方式 |
|---|---|---|
| P0 | Windows 10/11 x64 | Portable MSYS2 Bash；CMD/PowerShell 入口 |
| P0 | Ubuntu 22.04/24.04 x64 | Native Bash |
| P1 | Debian/Fedora/Rocky/RHEL x64、Linux ARM64 | Native Bash；依套件與實測矩陣確認 |
| P1 | Windows Server x64、WSL2、Docker | 平台適配；WSL2 網路探索特別驗證 |
| P2 | macOS Intel/ARM64、NAS、Raspberry Pi、OpenBMC ARM32/64 | 選配，需確認 Bash 與工具可用性 |

Windows 正常 Redfish 操作不應需要 Administrator，使用者不必另裝 WSL、MSYS2、Git Bash、Python 或額外 .NET Runtime。這是交付目標；支援標籤須以實測結果為準。

## 3. 功能需求（32 個模組）

P0：核心，P1：進階，P2：擴充。階段對照 [ROADMAP.md](docs/ROADMAP.md)。

| ID | 模組 | 優先級 | 交付與驗收重點 |
|---|---|---|---|
| M01 | CLI Core | P0 | Help、Version、命令路由及一致 exit code；無效參數拒絕 |
| M02 | Discovery | P0 | SSDP、IP Range/CIDR、Redfish 探測及去重；僅授權範圍 |
| M03 | Device Manager | P0 | Alias、Tag、CRUD、匯入匯出、預設裝置 |
| M04 | Authentication | P0 | Credential 參照、Basic/Session、登入登出 |
| M05 | Redfish Client | P0 | 通用 HTTP API、URI 探索、分頁、ETag、錯誤 |
| M06 | IPMI Client | P1 | LAN 2.0、唯讀探測及已驗證操作 |
| M07 | SSH Client | P1 | 主機金鑰驗證及明確授權的遠端操作 |
| M08 | System Information | P0 | CPU、DIMM、BIOS、Board、GPU、PCIe、NIC、Chassis |
| M09 | BMC Information | P0 | Manager 型號、版本、狀態、時間、能力；支援時 Reset |
| M10 | Power Control | P0 | 狀態、電源命令、功耗；寫入前確認 |
| M11 | Sensor Monitor | P0 | 溫度/風扇/電壓/功率等、閾值及 watch |
| M12 | Event Log | P0 | 事件查詢、嚴重度/時間過濾、匯出、清除確認 |
| M13 | Firmware Manager | P1 | 韌體盤點、更新預檢、Task 追蹤、結果 |
| M14 | Network Manager | P1 | 介面、IPv4/IPv6、DNS、VLAN、NTP、DHCP、Hostname |
| M15 | User Manager | P1 | BMC 帳號、啟停、角色、密碼變更 |
| M16 | Storage Manager | P1 | HDD/SSD/NVMe、Controller、RAID 資訊 |
| M17 | Virtual Media | P1 | Media 狀態、ISO URL 掛載及卸載 |
| M18 | Boot Manager | P1 | Boot Override、順序及選項 |
| M19 | BIOS Manager | P1 | Attributes、Registry、Pending、設定及恢復預設 |
| M20 | Inventory | P0 | 硬體資產盤點、快取、來源時間、匯出 |
| M21 | Group Manager | P1 | 群組 CRUD 與成員管理 |
| M22 | Rack Manager | P1 | Rack、U Position、成員及摘要 |
| M23 | Batch Manager | P1 | 有界並行、結果收集、取消及批次保護 |
| M24 | Health Monitor | P0 | 整體及子系統健康、未知狀態不視為 OK |
| M25 | Task Manager | P1 | BMC Task URI、狀態/進度/錯誤及查詢 |
| M26 | Report Manager | P1 | Table/JSON/CSV/YAML/XML/Raw（適用時） |
| M27 | Security Manager | P0 | Credential、Vault、TLS、權限、敏感資訊遮蔽 |
| M28 | Audit Logger | P0 | 變更操作及結果，禁止秘密進入紀錄 |
| M29 | Vendor Extension | P2 | OEM 探測、可信插件、通用 fallback |
| M30 | Interactive Shell | P2 | Context、History、Completion、Script Mode |
| M31 | Diagnostic | P0 | 依賴、網路、TLS、Redfish/IPMI/SSH 診斷及明確錯誤 |
| M32 | Configuration | P0 | JSON 設定、優先順序、Local/Portable mode |

## 4. 已確認設計決策

| ID | 項目 | 基準 |
|---|---|---|
| D01 | CLI Architecture | 階層式命令 |
| D02 | Exit Code | 統一 exit code |
| D03 | Discovery | SSDP、IP Scan、IPMI（分期） |
| D04 | Device Database | SQLite |
| D05 | Import/Export | JSON、CSV |
| D06 | Data Directory | Local、Portable |
| D07 | Parallel Engine | Bash Worker Pool |
| D08 | Default Workers | 8 |
| D09 | Maximum Workers | 64 |
| D10 | Redfish Raw API | 支援 |
| D11 | OEM Extension | Plugin Architecture |
| D12 | Vendor Auto Detection | 支援 |
| D13 | Interactive Shell | 支援 |
| D14 | Script Mode | 支援 |
| D15 | Tab Completion | 支援 |
| D16 | Windows Runtime | Portable MSYS2 Bash |
| D17 | Linux Runtime | Native Bash |
| D18 | Docker | 支援 |
| D19 | BMC Simulator | 支援 |
| D20 | OpenBMC QEMU Test | 支援 |
| D21 | CI/CD | GitHub Actions |
| D22 | SBOM | SPDX、CycloneDX |
| D23 | CVE Scan | 支援 |
| D24 | Release Signature | 支援 |
| D25 | Offline Deployment | 支援 |
| D26 | License | MIT |

## 5. 安全基準

完整 SEC01–SEC17、威脅模型與驗收見 [SECURITY.md](SECURITY.md)。摘要：不保存明文秘密；Windows DPAPI CurrentUser、Linux Secret Service、可攜加密 Vault；TLS 驗證預設開啟；秘密不進 argv、環境變數、日誌及資料庫；危險操作確認；唯讀重試與寫入不盲目重送。無人值守使用受控外部供應者，不以明文密碼換便利。

## 6. 開發與驗收

- Phase 0：本文件組、命令契約、架構、威脅模型、測試規格。
- Phase 1 起同步建立模擬器、CI、安全與跨平台 smoke test。
- Phase 1–6 的累計成果作為首個核心功能 MVP（v0.6.0）；v0.1.0 指 CLI 基礎版本，不等於全功能 MVP。誠實標示尚未完成模組。
- Phase 7–12 進階功能、協定、批次、互動、報告。Phase 13 完整打包、Phase 14 整合/安全/效能，Phase 15 v1.0.0。
- 每階段須先列變更範圍並取得程式碼開發批准，再實作、測試、更新文件；發布須確認 SBOM、第三方授權、CVE、簽章。
- 使用本地模擬器及授權測試裝置驗證；不自動連接或修改使用者真實 BMC。

## 7. 風險與驗證清單（尚未驗證）

| ID | 風險／驗證 | 完成條件 |
|---|---|---|
| V01 | Portable Runtime DLL | 全新 Windows 10/11、不同路徑無缺 DLL |
| V02 | Windows IPMI | 可用客戶端、授權、基本 LAN 2.0 測試 |
| V03 | Windows SSDP | 多 NIC、Multicast、Firewall、逾時 |
| V04 | WSL2 Discovery | NAT/可用網路模式分開記錄 |
| V05 | DPAPI Helper | 同使用者 round-trip、異使用者拒絕、無秘密 argv |
| V06 | Headless Secret Provider | 無 D-Bus/鎖定時 fail closed；外部供應者 |
| V07 | Vault 格式 | 選定工具、跨 OS 遷移、錯密碼/竄改/備份測試 |
| V08 | SQLite | 交易、鎖競爭、遷移、崩潰復原 |
| V09 | 64 Worker | 1/8/32/64 壓測、資源上限、取消清理 |
| V10 | Redfish 相容性 | 多版本與廠牌、缺失資源、能力矩陣 |
| V11 | OpenBMC QEMU | 受控映像、登入、唯讀整合 |
| V12 | Simulator 語言 | 評估 mock server 與可控擴充；選定後記錄 |
| V13 | Firmware | 相容性、簽章/校驗、Task、斷線及未知結果 |
| V14 | 再散布授權 | Runtime 套件清單、必要授權/源碼提供方式 |
| V15 | ARM64 | Linux ARM64 必測；Windows ARM64 待可行性確認 |
| V16 | 無人值守解鎖 | OS 身分/外部 secret、最小權限、失效行為 |

## 8. 文件導航

- [README.md](README.md)：專案入口與快速入門（規劃）
- [architecture.md](architecture.md)：系統架構、模組責任與資料流程
- [AGENTS.md](AGENTS.md)：Coding Agent 規範
- [SECURITY.md](SECURITY.md)：安全政策
- [CLI.md](docs/CLI.md)、[DATABASE.md](docs/DATABASE.md)、[REDFISH.md](docs/REDFISH.md)
- [PLUGIN.md](docs/PLUGIN.md)、[DISCOVERY.md](docs/DISCOVERY.md)
- [TESTING.md](docs/TESTING.md)、[PACKAGING.md](docs/PACKAGING.md)、[SIMULATOR.md](docs/SIMULATOR.md)
- [ROADMAP.md](docs/ROADMAP.md)、[CONTRIBUTING.md](CONTRIBUTING.md)、[CHANGELOG.md](CHANGELOG.md)
