# OEM Plugin 設計

0.6.0-dev.1 尚未提供外掛載入功能。[路線圖](ROADMAP.md) 將 OEM 外掛列於 Phase 9。模擬器的 `Oem.Bmcmgr.Simulator` 標記只用於本機測試。

目標：通用 Redfish 優先，保留 OpenBMC、Nuvoton、ASPEED、Gigabyte、Dell、HPE、Lenovo、Supermicro 等擴充槽位。這些名稱為規劃，並不代表已完成廠牌支援或廠商認證。

## 契約
Plugin 儲存於 lib/vendor/（內建）或 plugins/（外掛）；每個獨立目錄包含 manifest.json、受審核 adapter、tests/。Manifest 最小欄位：
```json
{"id":"example","version":"0.1.0","api_version":1,
 "priority":100,"vendor_match":["example"],
 "entry":"adapter.sh","commands":["vendor.example.info"]}
```
API v1 提供 detect(context/resource metadata)、capabilities(context)、map_resource(action,context)、register_commands、diagnostic。Plugin 回傳正規化 JSON/狀態，使用共用 transport 與 Policy/Credential Manager；不得另外繞過 TLS、安全確認、追蹤及 output。具體函式簽章於 Phase 9 前固定。

## 探測與選取
優先明確 vendor 選項 > 可信 plugin detection（Manufacturer、Model、已知 OEM key，不以 SoC 廠牌唯一判斷）> generic。多個同優先權或識別不清時 require selection。探測只讀、bounded、不得執行網路傳來的程式碼。

## 安全與生命週期
插件等同本機程式碼，無 Bash sandbox 保證。禁用未經使用者核准的第三方 plugin；來源須可信、版本鎖定、校驗/簽章與檔案權限檢查，禁止 symlink/entry traversal、任意 import 路徑。Manifest 驗證 api_version、命令 namespace 及衝突，不能覆蓋核心命令。Disable 立即使新命令不可用；正在執行的 context 依取消策略收尾。Plugin 更新及安裝均需明確同意，不從 BMC 自動下載。

## CLI
```bash
bmcmgr vendor list
bmcmgr -d server01 vendor detect
bmcmgr -d server01 vendor info
bmcmgr plugin list
bmcmgr plugin enable nuvoton
bmcmgr plugin disable nuvoton
```
測試：未知廠牌 fallback、重複 ID、錯版本、惡意路徑、未授權 plugin、OEM mapping fixture、TTL 與 capability 變更；只有實測廠牌列為支援。
