# Changelog

此文件記錄設計基準而非已發布功能。版本規畫使用 Semantic Versioning；正式 Release 才填實際版本日期。

## [Unreleased] — Phase 0（2026-12-20）
### 規劃
- 專案 BMC Manager CLI，命令統一 bmcmgr，Bash 5.x、Windows Portable Bash、Linux Native Bash。
- 32 個功能模組、26 項設計決策、17 項安全需求、16 項待技術驗證，導入 SQLite 與可信 OEM Plugin。
- 定義 Redfish 優先、IPMI/SSH 後續、單台/群組/Rack/批次、Local/Portable credential。
- 完成 16 份 Markdown 文件、開發時程與驗收矩陣。
### 尚未進行
- 未建立 Repository、程式碼、模擬器、CI、正式 LICENSE 或二進位發行包。
- 所有功能、跨平台及安全測試 NOT RUN；Vault 工具/格式、Windows IPMI/SSDP、再散布授權、Simulator 選型待驗證。
