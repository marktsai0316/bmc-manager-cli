# 測試與驗收規範

## 依變更選擇測試

在專案根目錄執行。Linux 若使用 `python3`，請將下表的 `python` 換成 `python3`。

| 驗證項目 | 命令 |
| --- | --- |
| Shell 基本檢查 | `bash tests/check.sh` |
| Redfish 連線 | `python tests/redfish.py` |
| 設備與探索 | `python tests/devices.py` |
| 硬體清冊 | `python tests/hardware.py` |
| 電源與事件記錄 | `python tests/operations.py` |
| T08 網路查詢與設定 | `python tests/network.py` |
| T08 BIOS 設定與重啟 | `python tests/bios.py` |
| T08 Boot 開機狀態與重啟 | `python tests/boot.py` |
| T08 Storage 與硬碟故障 | `python tests/storage.py` |
| T08 AccountService 與權限 | `python tests/users.py` |
| T09 / V13 韌體預檢 | `python tests/firmware.py` |
| T09 Task 工作管理 | `python tests/tasks.py` |
| T09 / V13 模擬更新 | `python tests/update.py` |
| 模擬器結束流程 | `python tests/shutdown.py` |
| 可攜版 | `python tests/portable.py` |

下方各階段的實測結果只適用於當時的版本與環境。

### 0.8.0-dev.4 Virtual Media（T09）

執行 `python tests/media.py`。Windows 驗證查詢、預覽、網址限制及非互動拒絕。Linux 另用虛擬終端驗證雙重確認、掛載與卸載、重複操作、CD 開機、健康、事件及三種異常。`python tests/portable.py` 在解壓後驗證預覽及狀態。未測試實機。

### 0.8.0-dev.3 Firmware（M13、M25、T09 / V13 模擬項目）

`tests/update.py` 驗證服務能力、錯誤校驗值、權限、並行提交、重複版本、BMC 與 BIOS 版本同步。WSL Ubuntu 另以虛擬終端驗證二次確認、取消、更新進度、回讀不符、失敗、等待逾時、斷線不重送和 Ctrl+C 不取消工作。Windows 原生互動更新、真實映像與實機更新未驗證。

### 0.8.0-dev.2 Task（M25、T09）

`tests/tasks.py` 驗證清單、狀態、進度、例外訊息、取消預覽、未知結果、輪詢逾時、跨來源連結及不合法進度。WSL Ubuntu 虛擬終端另測 Ctrl+C 不取消工作、兩次確認、權限拒絕、ETag 衝突、成功取消及回覆中斷只送一次 DELETE。Windows 原生互動取消與實機尚未驗證。

### 0.8.0-dev.1 Firmware（M13、T09 / V13 部分項目）

`tests/firmware.py` 比對六種版本與 BMC、BIOS 兩種模擬檔。覆蓋路徑含空白、檔案不存在、空檔、超過大小限制、修改檔案與旁附校驗值、目標錯誤、版本相同或降版、型號與廠商不符、服務停用、跨來源連結。測試核對模擬器只收到 GET。尚未執行真實映像或實機測試，Task 與更新中斷處理屬後續工作。

### 0.7.0-dev.5 User User（M15、T08）

`tests/users.py` 涵蓋匿名預覽、角色限制、停用後登入、密碼更新、工作階段撤銷、重複帳號、管理員保護及 ETag 衝突。WSL Ubuntu 虛擬終端另測 CLI 完整生命週期、密碼不回顯與輸出遮蔽、兩次確認、取消、斷線及逾時不重送。Windows 原生互動寫入與實機尚未驗證。

### 0.7.0-dev.4 Storage（M16、T08）

`tests/storage.py` 驗證正常容量、控制器集合與內嵌格式、硬碟篩選、RAID 成員、故障降級、健康狀態與事件。負向測試涵蓋未知 ID、缺少健康資訊、拒絕跨來源連結與寫入語法。模擬器記錄的匿名查詢只允許 GET。尚未驗證實體控制器或硬碟。

### 0.7.0-dev.3 Boot（M18、T08）

- `tests/boot.py` 核對開機順序與選項、五種目標預覽、模式與能力檢查、非互動拒絕、舊 ETag、關機保留及開機後自動取消。
- WSL Ubuntu 虛擬終端另測兩次確認、取消、BIOS 與 Boot 同次套用、持續指定與還原、403、412、斷線與逾時不重送。Windows 原生互動寫入及實機尚未驗證。

### 0.7.0-dev.2 BIOS（T08）

- `tests/bios.py` 驗證七種屬性、讀取與預覽、唯讀與允許值檢查、無互動終端拒絕寫入、ETag 衝突、關機保留與開機套用。
- WSL Ubuntu 虛擬終端另驗證取消、合併與撤銷、重啟、恢復預設、403、412、斷線及逾時不重送。Windows 原生互動寫入與實機相容性尚未驗證。

### 0.7.0-dev.1 網路管理（T08）

- Windows 與 WSL Ubuntu 測試十種查詢、表格及 JSON、輸入限制、預覽不寫入、非互動拒絕、模擬器標記和 ETag 衝突。
- Ubuntu 虛擬終端另測兩次確認、取消、四種設定、403、412、連線中斷與逾時。後兩項檢查 PATCH 次數恰為一次。Windows 原生互動寫入和實機尚未驗證。

### 0.6.0-dev.1 本機驗證（T07、T13、T19 部分項目）

- Windows 和 WSL Ubuntu 的 `tests/operations.py` 使用 127.0.0.1 HTTPS 測試正常與故障健康狀態、缺少讀數狀態、日誌篩選、匯出、拒絕非互動寫入、預覽、兩次監控取樣及不支援的 ResetType。Linux 虛擬終端另測六種電源操作、清除事件、確認不符取消、寫入逾時只送一次、Ctrl+C 結束。
- WSL Ubuntu 執行 `bash tests/check.sh`、Redfish、設備、硬體、模擬器關閉、Vault 測試通過。Windows `python tests/portable.py` 在暫存資料夾及隔離 PATH 驗證 ZIP 的版本、空設備庫、模擬器啟動、探索、電源狀態、健康、事件及關機預覽。
- 未測實體設備、Windows 互動寫入、遠端 CI 或乾淨作業系統。模擬電源變更僅更新程序內狀態，無法驗證硬體實際重啟過程。

### 0.5.0-dev.1 本機驗證（T06）

- Windows 和 WSL Ubuntu 執行 `tests/hardware.py`、`tests/devices.py`、`tests/shutdown.py` 通過。使用兩台本機 HTTPS 模擬器與臨時 SQLite，驗證 v1 備份與升級、重複儲存、CA 更新及錯誤 CA 拒絕、多 Systems、缺少健康欄位、CPU、DIMM、PCIe、Manager、感測器單位、零讀值、閾值、清冊匯出及過期重讀。硬體測試確認所有請求均為 GET。
- 啟動測試涵蓋固定埠、單台和三台 Ctrl+C、輸入 q 退出及清理。Windows 啟動檔測試通過。WSL 另通過 `bash tests/check.sh`（12 項 Bats、ShellCheck、shfmt）、Redfish 和 Vault 回歸測試。
- 未執行遠端 CI、真實 BMC 或不同廠牌的 Redfish 版本相容性測試。感測器查詢採 Chassis 的 Sensors 集合，未涵蓋舊版 Thermal/Power 端點。

### 0.4.0-dev.1 本機驗證（T02、T03 部分項目）

- Windows 的 `python tests/devices.py` 與 WSL Ubuntu 的 `python3 tests/devices.py` 通過。測試使用兩台 127.0.0.1 HTTPS 模擬器與臨時 SQLite 資料庫，涵蓋去重、越界拒絕、設備操作、別名存取、JSON/CSV、整批回滾、憑證關聯保護、排他鎖、未知版本、損壞檔案及 Linux 權限拒絕。
- Windows 啟動檔測試通過。WSL 的 `bash tests/check.sh`（12 項 Bats、ShellCheck、shfmt）、`python3 tests/vault.py` 和 `python3 tests/redfish.py` 皆通過。
- 未驗證 Windows 跨帳號 ACL、斷電復原、8/64 worker、遠端 CI 或真實 BMC。探索僅使用模擬器清單，沒有 SSDP 或實際網段測試。

### 0.3.0-dev.1 本機驗證（T05、T17）

Windows 與 WSL Ubuntu 的 [Redfish 模擬器測試](SIMULATOR.md) 通過，涵蓋 TLS、Basic、Session、分頁、逾時、跨來源拒絕與敏感值遮蔽。Linux 另驗證 Ctrl+C 登出、寫入確認、ETag、412 不重送及 202 輪詢。12 項 Bats、ShellCheck、shfmt 及 Windows 啟動檔測試通過。未測 Windows 互動寫入、實機及遠端 CI。

### 0.2.0-dev.2 本機驗證（V07）

- WSL Ubuntu x64 使用 Go 1.26.8。於 helpers/vault 執行 `go mod verify`、`go vet ./...` 和 `go test -v ./...` 通過。Windows x64 交叉編譯測試程式後原生執行通過。覆蓋初始化、錯誤密碼、竄改、重複備份、還原、鎖衝突及 Linux 目錄權限與符號連結。
- WSL 於根目錄執行 `python3 tests/vault.py --windows` 通過。需先建置兩平台 helper，使用臨時目錄、Linux 虛擬終端和 Windows 原生 helper 驗證雙向備份還原。只測 Linux 時可省略 `--windows`。
- `bash tests/check.sh` 的 12 項 Bats、ShellCheck、shfmt、離線 fixture 通過。Windows 啟動檔、狀態查詢與初始化預覽通過。未使用真實憑證。
- NOT RUN 包含 Windows 真人互動、跨帳戶 ACL、斷電、遠端 CI、V16 無人值守及發行封裝。

### 0.2.0-dev.1 本機驗證（T04、T17 部分項目）

- Windows PowerShell 5.1 執行 `tests/dpapi.ps1`，暫存目錄同使用者加解密、修改、重複 ID、刪除、竄改及 ACL 拒絕測試通過。PowerShell 5.1、7.7 執行 `tests/windows.ps1` 通過。CMD 啟動檔另測 status 及 add 預覽，未使用正式憑證。
- WSL Ubuntu 執行 `bash tests/check.sh`，11 項 Bats、ShellCheck、shfmt 與離線模擬器通過。`python3 tests/prompt.py` 驗證虛擬終端隱藏輸入及取消。使用 Ubuntu 套件快取的 SecretStorage 3.5.0、GNOME Keyring 50.0，執行 `python3 tests/secret_service.py`，隔離 D-Bus 與暫存 HOME 連續五次通過，含鎖定拒絕。此測試直接呼叫 helper。正式 Linux CLI 使用系統 Python 隔離模式，不讀取測試快取。
- NOT RUN 包含 Windows 跨帳號解密拒絕、Windows 真人互動輸入、Linux 系統安裝後的完整桌面流程、遠端 CI、Vault、TLS、真實設備。加入資產 DB 前須補憑證參照檢查。

### Phase 1 本機驗證記錄（M01、M32、D01、D02）

- WSL Ubuntu 執行 `bash tests/check.sh`，Bash 語法、ShellCheck、shfmt、離線 fixture 與 T01 的 8 項 Bats 測試通過。
- Windows Git Bash 5.3.20 已試跑 help、version、diag dependencies、config list/get 與 portable JSON 預設值。缺少 jq，未測 Windows JSON 檔案載入。
- NOT RUN 包含 Windows Portable 封裝、原生 Linux 發行矩陣、遠端 CI 與實機。下表為完整規劃。

## 1. 測試層級
| 層級 | 工具／方法 | 驗收 |
|---|---|---|
| 格式/靜態 | shfmt、ShellCheck、bash -n | 專案腳本通過；例外有理由與批准 |
| Unit | Bats-core | 核心、parser、output、config、DB wrapper、provider、模組 fixtures |
| Integration | 本地 BMC Simulator、curl、SQLite | REST 與錯誤情境、跨模組、batch、session |
| Compatibility | DMTF mockup/validator、OpenBMC QEMU、授權實體 BMC | 實際版本/廠牌/能力紀錄 |
| Security | sentinel/負向案例、ACL、TLS、Vault、plugin、供應鏈 | P0 安全需求全數通過才發布 |
| Performance | 1/8/32/64 workers、可控制模擬延遲 | 測量 throughput、p50/p95、CPU/RAM、失敗率及清理 |
| Acceptance | 真實 Windows PowerShell/CMD、Linux shell、Docker | 乾淨環境解壓及離線使用測試 |

## 2. 追溯矩陣
| Test ID | Requirements | 測試 |
|---|---|---|
| T01 | M01,M32,D01,D02 | Help、version、正/負參數、exit code、設定優先順序 |
| T02 | M02,D03 | SSDP/Range/去重/非法 scope/逾時、Win/WSL2 適配 |
| T03 | M03,D04,D05,D06 | DB CRUD、回滾、import/export、版本遷移、路徑與 ACL |
| T04 | M04,M27,SEC01–SEC08 | Prompt/DPAPI/Secret Service/Vault/provider 鎖定及錯密碼、session 清理 |
| T05 | M05,D10 | HTTP verbs、pagination、ETag、404/401/403/429/412、跨 origin |
| T06 | M08,M09,M20 | CPU/DIMM/PCIe/Manager、缺屬性/多 Systems、快取 stale |
| T07 | M10,M11,M12,M24 | Power actions allowed values、watch/cancel、Sensor unit、log clear/health unknown |
| T08 | M14,M15,M16,M18,M19 | Network、Account、Storage、Boot、BIOS pending settings |
| T09 | M13,M17,M25 | 更新預檢、Task 進度、逾時未知、Media insert/eject |
| T10 | M06,M07,M29,D11,D12 | IPMI/SSH 能力、host-key 驗證、plugin trust/fallback |
| T11 | M21,M22,M23,D07–D09 | Group/Rack、U 重疊、bounded worker/取消/部分失敗與順序 |
| T12 | M30,D13–D15 | Shell history、安全 tokenizer、.bmc script、completion、session reuse |
| T13 | M26,M28,M31 | 報告輸出、audit redaction、CSV quoting/公式、diag 缺依賴 |
| T14 | D16–D18,D25 | Win Portable、native Linux、Docker、無網路安裝、unicode path |
| T15 | D19,D20 | Simulator、QEMU OpenBMC、可重現 fixture |
| T16 | D21–D24,D26 | CI gate、SBOM、CVE、簽章/checksum、第三方授權 |
| T17 | SEC09–SEC11 | TLS CA/過期/hostname、log sentinel、NTFS/Linux ACL |
| T18 | SEC12–SEC17 | Backup/restore/rotate/auto lock、provider optional、external 無人值守 |
| T19 | 安全整合 | 未知寫入結果不重試、批次目標確認、dry-run 零修改、路徑/SQL/shell 注入、秘密 argv/env/DB 掃描 |

## 3. CI / 環境矩陣
Ubuntu 22.04、24.04 x64 為持續 gate；Windows server runner（僅代表其 OS），Windows 10/11 x64 真實桌面、Linux ARM64、WSL2、Docker 分別實測。必要時 self-hosted runner 專用 Windows/ARM64，先確認可用性及安全隔離。未支援或 skipped 的組合必須單獨記錄，不借用其他平台結果。macOS/NAS/OpenBMC 選配需各自驗證。
建議 pipeline：lint → unit → simulator integration → security negative → package smoke → SBOM/vulnerability/license → signature/release 守門。禁止使用真實生產秘密；受控測試秘密不寫 log。

## 4. 特別驗收
- 使用唯一虛擬 sentinel 密碼，檢查 process arguments、環境變數、stdout/stderr、DB/WAL、history、備份、temp、CI artifacts（不從真實密碼取樣）。
- Vault 損毀/錯密碼、其他 OS 使用者、Linux provider 不可用與 ACL 不符均 fail closed。
- Timeout/HTTP 202/錯誤注入後必須保留 per-device outcome。測試 dry-run 與未確認高危命令不產生寫入。
- 測試 Windows 路徑有空格、繁中、Unicode，CRLF/LF、特殊 argv、PowerShell 5.1/7、CMD，並確認相同 exit code。
- Performance gate：並行不超上限、無遺留 worker、有限 DB lock 時間、成功與失敗總數一致；以實測建立 p95/資源基準，不先聲稱吞吐保證。
- Firmware 更新驗收先模擬，再使用兼容的授權測試設備；不使用生產設備或推斷可回滾。
- 規格與資源不支援的能力可標 Unsupported，不能將測試跳過視為通過。

## 5. 測試報告格式
日期、version/commit、OS/architecture、runner、工具版本、命令、test ID、預期、結果（PASS/FAIL/SKIP/NOT RUN）、證據、缺陷、限制。所有 V01–V16 對應驗證完成或有明確風險/支援範圍批准後才 v1.0.0。
