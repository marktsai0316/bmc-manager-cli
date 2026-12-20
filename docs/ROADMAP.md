# Roadmap — 開發里程碑

目前 Phase 0 文件規劃；以下版本與功能均未發布。P0/P1/P2 表示功能重要性，不代表單一版本全部完成。先前提出的核心 MVP 對應 v0.6.0 累計功能；v0.1.0 只為基本框架。

| Phase | 目標版本 | 交付 | 驗收 gate |
|---|---|---|---|
| 0 | v0.0.1 | 需求、架構、16 份 Markdown | 文件一致性及需求追溯 |
| 1 | v0.1.0 | CLI/Config/Logger/Output、最小 simulator、CI 初始、Windows smoke | T01、格式、exit code、雙平台初測 |
| 2 | v0.2.0 | Credential、DPAPI/Secret Service、Vault、安全政策基礎 | T04/T17、V05–V07/V16；V07 選型先批准 |
| 3 | v0.3.0 | Redfish Client/Authentication/Session | T05、TLS/登出、URI 及錯誤 |
| 4 | v0.4.0 | Discovery/Device Manager/SQLite | T02/T03、V03/V04/V08 |
| 5 | v0.5.0 | System/BMC/Inventory/Sensor | T06、感測器查詢及數值正規化 |
| 6 | v0.6.0 | Power/Health/Event Log/Diag、核心 MVP | T07/T13/T19、Windows Portable 基礎版 |
| 7 | v0.7.0 | Network/BIOS/Boot/Storage/User | T08、危險寫入確認與負向 |
| 8 | v0.8.0 | Firmware/Virtual Media/Task | T09、V13、安全與未知結果 |
| 9 | v0.9.0 | IPMI/SSH/OEM Plugin | T10、V02/V10、供應商能力矩陣 |
| 10 | v0.10.0 | Rack/Group/Batch/Parallel | T11、V09、8/64 Worker |
| 11 | v0.11.0 | Interactive/Script/Completion | T12、安全 parser/history/session |
| 12 | v0.12.0 | Report/History/Audit | T13、稽核保留/報告格式；基本 audit 早期同步 |
| 13 | v0.13.0 | Windows/Linux Release packaging | T14、V01/V14/V15、乾淨離線部署 |
| 14 | v0.14.0 | 整合、安全、效能、OpenBMC QEMU | T15–T19、V01–V16 結果及明列限制 |
| 15 | v1.0.0 | 正式 Release | 確認實測支援矩陣、SBOM、CVE、授權、簽章 |

## 階段依賴與批准
Core → Credential → Redfish → Discovery/DB → 讀取模組 → 寫入模組 → OEM/Batch/Shell → 發行。安全、測試、模擬與 CI 自 Phase 1 平行持續進行；沒有握手、TLS 與秘密保護，不開始真實 BMC 認證；未通過模擬與安全驗收，不做實機危險寫入。
每階段開始先由 Coding Agent 提交修改範圍、檔案與測試計畫，取得使用者同意。階段結束附實際測試結果、限制、風險與 Release artifact（如有）。

## 下一個實際工作：Phase 1
1. 依 architecture 建立最小 repository skeleton（需確認 Repository 建立方式）。
2. 建立 VERSION、bin/bmcmgr、CLI parser/router、core config/logger/output/common/platform。
3. 實作 --help、--version、diag dependencies、config list/get（不接 BMC）。
4. 依 T01 建立 Bats 測試、ShellCheck/shfmt、基本 CI 與模擬器骨架。
5. Linux 實際執行及 Windows Portable Runtime 初步 smoke（若有適合環境），將未測列為 NOT RUN。
6. 完成 v0.1.0 實作驗收，經確認後才進 Phase 2。

本階段文件交付不代表上述任何程式已完成。
