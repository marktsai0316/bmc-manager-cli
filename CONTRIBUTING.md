# 貢獻與開發規範

先閱讀 [plan.md](plan.md)、[architecture.md](architecture.md)、[AGENTS.md](AGENTS.md)、[SECURITY.md](SECURITY.md)。目前開發版為 `0.6.0-dev.1`。

## 本機驗證

從專案根目錄執行 `bash tests/check.sh`，再依修改範圍選擇 [測試腳本](docs/TESTING.md)。電源、健康或日誌改動請執行 `python tests/operations.py`（Linux 使用 python3）。Windows 打包改動請先建置，再執行 `python tests/portable.py`。測試只用隔離資料庫和本機模擬器。

## 工作流程
1. 提出功能/缺陷、對應 M/D/SEC/V ID、影響 CLI/DB/安全/平台及測試方案。
2. 取得使用者確認後開發；未來使用 feature/fix branch、小型 commit，避免不相關改動。不得未經批准直接 push 或發布。
3. 補齊 Bats、ShellCheck、shfmt、模擬整合測試；實際執行環境與跳過情形要記錄。
4. 更新 CLI/Architecture/專項文件、CHANGELOG；功能未實作不得列為已完成。
5. Pull Request 應含目的、變更、相容性、風險、測試、平台與回退方案；安全/韌體/資料庫遷移需特別審核。

## 程式與文件
- UTF-8、Bash LF、命令/欄位英語、繁中註解；公開介面穩定，重大 breaking change 明確宣布。
- 不提交秘密、個資、真實設備清單、解密資料或未授權 Runtime。
- 測試使用合成 fixture；真實測試需明確設備與操作批准。
- 新依賴提供理由、來源/版本、授權、跨平台相容性與漏洞風險。
- 規劃 MIT，實際貢獻及第三方授權遵守建立 Repository 後公布的 LICENSE/notice。
