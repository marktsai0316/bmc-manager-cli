# Roadmap — 開發里程碑

目前為 **Phase 8.4 開發版 0.8.0-dev.4**。已提供本機模擬器與 Windows x64 測試包，尚未正式發布。下表列出各期目標，實際通過項目以 [測試記錄](TESTING.md) 為準。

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

## Phase 7 進度

7.1 已提供十種網路查詢及本機模擬器的主機名稱、DHCPv4、VLAN 和 NTP 設定。7.2 已加入 BIOS 查詢、設定暫存、恢復預設值與模擬重啟套用。7.3 已加入開機順序與裝置查詢、一次性與持續指定開機目標及取消操作。7.4 已提供 Storage 唯讀查詢、健康彙整及硬碟故障模擬。7.5 已提供帳號清單、角色、啟停與密碼管理，寫入限本機模擬器。

## Phase 8 進度

8.1 已提供韌體盤點與本機模擬檔預檢。8.2 已加入 Task 查詢、等待及模擬器取消。8.3 已提供模擬更新、Task 追蹤與版本回讀驗證，8.4 已提供虛擬光碟查詢和本機模擬掛載及卸載。V13 的真實韌體簽章與設備相容性仍待驗證。

T09 已驗證模擬工作進度、取消、逾時與結果不明時不重送。虛擬媒體測試涵蓋一次性開機與空機回退。

Phase 6 尚未完成實機相容性、Windows 互動寫入及乾淨環境打包驗收。SSDP、實際網段探索及以已儲存憑證自動登入仍屬規劃。
