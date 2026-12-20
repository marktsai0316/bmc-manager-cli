# AGENTS.md — AI Coding Agent 開發規範

## 1. 專案與工作邊界
- 本專案名稱 BMC Manager CLI，命令唯一名稱 `bmcmgr`；不得改回 bmcctl。
- 以 [plan.md](plan.md) 為需求基準，[architecture.md](architecture.md) 為架構基準，[SECURITY.md](SECURITY.md) 為安全硬限制；專項文件提供詳細契約。
- 目前為 Phase 8.4 開發版，功能狀態見 [測試記錄](docs/TESTING.md)。修改任何功能程式碼、資料庫 migration、對外 API、Git push、Release 或操作真實設備前，先列出變更範圍、影響及測試方案，取得使用者確認。確認範圍外的工作另行詢問。
- 不得擅自修改已確認架構、功能、CLI 命令、相容性、依賴及安全策略。遇衝突先說明並請確認；最新明確使用者指示優先。
- 不建立或推送 Repository、不執行真實 BMC 寫入、不修改設備帳號或電源，除非使用者明確批准該動作與目標。

## 2. 工程規範
- Bash 5.x 模組化：入口薄、功能與平台隔離、函式命名 bmcmgr_<domain>_<verb>；避免不必要子程序。
- 檔案 UTF-8；Bash 腳本 LF；Windows Launcher 換行及路徑處理另行測試。繁體中文註解及文件，CLI 命令及機器欄位英文。
- 陣列傳遞 argv，變數加引號；禁止 eval 與不可信 source、未驗證路徑、命令字串拼接、未綁定 SQL 輸入。
- 明確檢查回傳值與 pipeline；適當使用 pipefail、trap、timeout/取消；不能僅依賴 set -e 判斷所有錯誤。
- 新依賴須確認版本、跨平台適用性、授權、供應鏈風險及替代方案，optional 不應阻斷無關命令。
- stdout 機器輸出、stderr 診斷；遵循 CLI exit code。功能不支援要回明確錯誤。
- 所有模組提供對應 Bats 測試；ShellCheck 與 shfmt gate；修正 bug 加 regression test。

## 3. 安全必守
- 不將密碼/token/master password/private key 放入 argv、環境變數、DB、明文永久檔、報告、測試快照及 git。
- 禁止含秘密的 xtrace、curl verbose dump；禁止自行撰寫加密演算法。
- 不自動關閉 TLS/SSH host key 驗證；插件為受信任程式碼，禁止自 BMC 自動下載執行。
- 所有寫入及危險操作遵循確認、dry-run、稽核及不盲目重試。無 TTY 時需要明確授權選項；不能以工具便利性繞過限制。
- 對任何未受信任網路回覆、URI、DB/import、plugin、檔案路徑進行驗證；最小權限及機密遮蔽。
- 不將真實憑證或 IP 清單送至第三方服務。

## 4. 工作流程
1. 讀取本檔與 plan、architecture、SECURITY、相關 docs。
2. 確認現有環境、Repository 及 git status（若存在）；保留使用者已修改內容。
3. 提出變更計畫，取得批准，再執行最小必要變更。
4. 執行 lint、單元/整合測試、相關負向安全測試；報告命令、環境、失敗、跳過原因。
5. 更新相關文件及 CHANGELOG；不偽造實作、測試結果、Release 或支援狀態。
6. Release 前驗證 SBOM、簽章、checksum、再散布授權、漏洞結果及平台實測矩陣。

## 5. 完成定義
需求 ID、實作、測試、實際結果可追溯；所有回歸通過或明列 blocker；不留下秘密、暫存檔或不相關變更。完成報告列出檔案、功能、已執行/未執行測試、風險及下一步。
