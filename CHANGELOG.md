# Changelog

## [Unreleased] — Phase 8.4（0.8.0-dev.4）

- 新增 `media list/status/insert/eject` 與 `health media`。本機模擬器支援唯讀虛擬光碟、開機事件和故障情境，不下載 ISO。

## Phase 8.3（0.8.0-dev.3）

- `firmware update --wait` 在本機模擬器建立更新工作，追蹤進度並回讀 BMC 或 BIOS 版本。只傳送元件、版本與 SHA256，不傳檔案。
- 模擬器支援成功、失敗、接受後斷線及長時間執行情境。限制同時一個更新工作。
- 新增 T09 / V13 模擬更新測試及 PowerShell 操作教學。

## Phase 8.2（0.8.0-dev.2）

- 新增 Task 清單、狀態、等待與取消。模擬器提供七個範例工作。
- 輪詢支援進度、間隔和等待上限。逾時或 Ctrl+C 不會取消設備工作。
- 實際取消限本機模擬器，支援預覽、ETag、二次確認與稽核。新增 T09 與 Windows ZIP 驗證。

## Phase 8.1（0.8.0-dev.1）

- 加入 Firmware 盤點、BMC 和 BIOS 版本、UpdateService 狀態與本機預檢。
- 隨附兩個模擬資料檔。預檢使用固定 SHA256、相容性和版本檢查，只讀取資料，不上傳韌體。
- 新增 T09 / V13 預檢測試、PowerShell 教學與 Windows 測試包驗證。

## Phase 7.5（0.7.0-dev.5）

- 加入 User 帳號查詢、新增、刪除、啟停、角色及密碼變更。寫入限本機模擬器。
- 新增 `--admin-prompt` 臨時測試管理員、角色權限、工作階段撤銷、目前登入者與最後一名管理員保護。
- 補上 T08、Windows ZIP 查詢與預覽測試，以及 PowerShell 操作教學。

## Phase 7.4（0.7.0-dev.4）

- 新增 Storage 唯讀查詢及 `health storage`，整體健康納入儲存設備。
- 模擬器提供 SAS、SATA、NVMe 與兩組 RAID。`--fault drive` 模擬 Drive1 故障、RAID 5 降級及事件記錄。
- 新增 T08、Windows ZIP 驗證及 PowerShell 故障排查步驟。

## Phase 7.3（0.7.0-dev.3）

- 新增 [Windows PowerShell 使用手冊](docs/WINDOWS.md)，涵蓋安裝、命令範例、設備憑證更新與故障排除。

- 新增 Boot 狀態、順序及裝置查詢。僅限本機模擬器指定一次性或持續開機目標，支援取消與預覽。
- 模擬器記錄最近一次開機目標，重啟時同步套用 BIOS 變更並保留原始順序。
- 新增 T08 Boot 測試、Windows ZIP 預覽驗證及 PowerShell 教學。

## Phase 7.2（0.7.0-dev.2）

- 新增 BIOS 查詢、屬性登錄表、設定預覽與恢復預設值。寫入限本機模擬器。
- 模擬設備重新開機後才套用暫存設定。停止模擬器會清除記憶體狀態。
- 新增 T08 BIOS 測試、Windows ZIP 預覽驗證及 PowerShell 操作教學。

## Phase 7.1（0.7.0-dev.1）

- 新增 network 查詢、表格與 JSON 輸出及模擬器限定的設定操作。
- 新增 T08 互動確認、衝突及斷線不重送測試，補齊模擬器 CA 的金鑰用途與識別欄位。
- Windows 測試包新增網路查詢和 VLAN 預覽驗證。

## Phase 6（0.6.0-dev.1）

- 新增電源與日誌操作、健康彙整、診斷、定時監控、故障模擬及 Windows 本機測試 ZIP。
- 更新快速入門、模擬器教學、實作範圍與測試索引，區分開發版功能和後續規劃。

## [Unreleased] — Phase 5（0.5.0-dev.1）

- 新增 System、BMC、Inventory、Sensor 查詢，以及模擬器固定連接埠、探索儲存與 CA 路徑管理。
- SQLite v2 在升級前備份 v1，支援五分鐘硬體清冊快取。

- 修正 Windows 模擬器無限等待導致 Ctrl+C 無法結束的問題，新增 q 加 Enter 停止方式及獨立主控台回歸測試。

## [Unreleased] — Phase 4（0.4.0-dev.1）

- 新增 SQLite 設備管理、憑證參照、JSON/CSV 匯入匯出、Redfish 別名及多台本機模擬器探索。

## [Unreleased] — Phase 3（0.3.0-dev.1）

- 新增 Redfish HTTPS 用戶端、Session 與 Basic 認證、分頁、ETag、寫入確認及本機 HTTPS 模擬器。

## [Unreleased] — Phase 2（0.2.0-dev.2）

- 新增 age Portable Vault、Windows 和 Linux 權限檢查、加密備份還原及互動式 portable credential 操作。
- 加入 Go 原生測試、Linux 虛擬終端及 WSL 跨平台移轉測試。

## [Unreleased] — Phase 2（0.2.0-dev.1）

- 新增本機 DPAPI、Secret Service 憑證操作、隱藏輸入、預覽、操作確認及隔離測試。Portable Vault 尚待選型。
- 修正 Git Bash 回報 cygwin 時的 Windows 平台判別。

## [Unreleased] — Phase 1（0.1.0 開發版）

- 新增 Windows 啟動檔 `bmcmgr.cmd` 與 PowerShell、CMD 測試 `tests/windows.ps1`。

- 新增 Bash 入口、參數解析、本機設定查詢、依賴診斷及 table/json 輸出。
- 新增 T01 測試、離線 Service Root fixture 與 GitHub Actions 工作流程。

## [Unreleased] — Phase 0（2026-12-20）
### 規劃
- 專案 BMC Manager CLI，命令統一 bmcmgr，Bash 5.x、Windows Portable Bash、Linux Native Bash。
- 32 個功能模組、26 項設計決策、17 項安全需求、16 項待技術驗證，導入 SQLite 與可信 OEM Plugin。
- 定義 Redfish 優先、IPMI/SSH 後續、單台/群組/Rack/批次、Local/Portable credential。
- 完成 16 份 Markdown 文件、開發時程與驗收矩陣。
### 尚未進行
- 未建立 Repository、程式碼、模擬器、CI、正式 LICENSE 或二進位發行包。
- 所有功能、跨平台及安全測試 NOT RUN；Vault 工具/格式、Windows IPMI/SSDP、再散布授權、Simulator 選型待驗證。
