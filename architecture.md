# 系統架構 — BMC Manager CLI

基準：Project Plan v1.0。目前為 Phase 7.5 開發版。架構圖包含未來模組，實際支援範圍見 [CLI](docs/CLI.md)。

## 1. 設計理念
- Bash 負責協調、命令政策、流程與輸出；成熟外部工具負責 HTTP、JSON、資料庫、密碼學及協定。
- 使用同一套 CLI/核心模組；平台差異隔離在 Platform Adapter 與 Helper。
- 預設無破壞性動作；協定能力不足時明確回報 Unsupported，不偽造空資料或自動改用低安全協定。
- 機密資料與資產資料分離；傳輸、輸出與紀錄皆依最小暴露原則。
- 測試優先使用本地模擬器，不需真實 BMC 或雲端。

## 2. 邏輯架構

```mermaid
flowchart TD
  L[Linux Bash] --> C[CLI Core]
  W[Windows CMD / PowerShell Launcher] --> P[Portable Bash]
  P --> C
  C --> R[Parser / Router / Policy]
  R --> M[Command / Interactive / Script Context]
  M --> S[Application Services]
  S --> D[Device / Group / Rack]
  S --> Q[Discovery / Batch / Task]
  S --> B[System / Power / Sensor / Health / Firmware / Other Modules]
  D --> DB[(SQLite metadata)]
  Q --> DB
  B --> A[Protocol Abstraction]
  A --> F[Redfish]
  A --> I[IPMI]
  A --> H[SSH]
  F --> V[Trusted OEM mapping]
  F --> T[BMC]
  I --> T
  H --> T
  V --> F
  F --> K[Credential / TLS / Session]
  I --> K
  H --> K
  K --> DP[Windows DPAPI]
  K --> SS[Linux Secret Service]
  K --> EV[Encrypted Vault / External]
  S --> O[Output / Audit / Error Mapping]
```

## 3. 模組分層與依賴
| Layer | 路徑 | 責任／契約 |
|---|---|---|
| Entry | bin/bmcmgr、bmcmgr.cmd、bmcmgr.ps1 | 建立可信任 root、固定 locale、原樣傳遞 argv、exit code |
| Platform | lib/platform/ | OS 判別、XDG/LocalAppData、TTY、ACL、網路介面、工具位置 |
| Core | lib/core/ | Parser、Context、Config、Logger、Policy、錯誤、取消 |
| Security | lib/security/、helpers/ | Secret provider、TLS trust、Session、Redaction |
| Database | lib/database/ | schema 讀寫、migration、transaction、輸入綁定 |
| Discovery | lib/discovery/ | scope、SSDP/scan probe、候選資料及去重 |
| Protocol | lib/protocol/ | 能力發現、請求與錯誤映射、認證、輸入驗證 |
| Services | lib/modules/ | 領域命令、能力檢查、可預覽變更與結果模型 |
| Batch | lib/batch/ | Worker Pool、timeout、single writer、取消、聚合 |
| Shell | lib/shell/ | Context、命令 tokenizer、history、completion |
| Vendor | lib/vendor/、plugins/ | OEM 映射、裝置判別、經批准的已載入程式 |
| Output | lib/output/ | Table、JSON、CSV、YAML、XML、Raw、安全過濾 |

模組依賴方向為入口 → 服務/核心 → 協定/DB/安全/平台 → 外部工具。底層不得反向呼叫 CLI。共享函式使用 `bmcmgr_<domain>_<name>` 前綴。資料用 JSON 契約或明確參數傳遞，不以拼接程式碼傳遞；每次來源載入只從安裝根目錄或已批准的可信路徑。

## 4. 管理命令流程
1. 解析全域參數及子命令，檢查互斥 target、格式、能力及權限。
2. 合併 CLI > 環境允許清單（非秘密） > 使用者 JSON > 預設設定；明確的 target 優先，否則取預設或 shell context；無 target 時拒絕遠端命令。
3. 解析裝置及 credential reference；列出所有寫入目標並套用確認策略。
4. Credential Manager 從 provider 取得短期秘密；驗證 TLS；Redfish 登入時取得 Token 與 session URI。
5. 根據服務根的鏈結、實際能力及 OEM mapping 決定操作，執行讀寫，追蹤適用的遠端 Task。
6. 正規化結果、稽核、輸出；退出/cancel 時妥善清理 session、worker 及敏感資料。

批次：固定 target 快照 → bounded queue → 個別 worker/獨立 session → collector → 單一 DB writer → 保持確定順序的輸出。預設 8、上限 64；韌體/批次電源預設 1。認證錯誤不重試；唯讀暫時性故障最多 2 次重試，寫入逾時結果為 unknown，先再查狀態。

## 5. 資料模型與安全邊界
- DB：device/group/rack/credential reference、能力與盤點快取、任務及 audit 資料。
- Config JSON：非秘密設定；優先 CLI 及平台預設，避免來源自動執行。
- Secret store：DPAPI/Secret Service/Vault/External；DB 僅存 provider reference。
- Session：限制於 BMC origin、使用者及執行 context；不持久化 token。
- stdout 是可解析輸出；stderr 為已遮蔽的診斷。Raw 模式對敏感 header/body 仍須安全限制。
- 未受信任的 BMC Response、SSDP LOCATION、Plugin metadata 或匯入檔案不得成為 executable shell、任意路徑或任意網路轉送目的地。

## 6. 建議專案骨架
```text
bmc-manager-cli/
├── bin/bmcmgr
├── lib/{core,platform,protocol,security,database,discovery,modules,batch,shell,output,vendor}/
├── helpers/{windows,linux}/
├── plugins/
├── runtime/                 # Windows 發行時建置；不預設提交完整二進位
├── simulator/
├── configs/
├── database/{schema,migrations}/
├── scripts/{build,package,install,security}/
├── tests/{unit,integration,security,performance,fixtures}/
├── examples/
├── completions/
├── docs/
├── licenses/
├── .github/workflows/
├── bmcmgr.cmd
├── bmcmgr.ps1
├── Makefile
├── VERSION
├── plan.md
├── architecture.md
├── AGENTS.md
├── SECURITY.md
├── README.md
├── CHANGELOG.md
├── CONTRIBUTING.md
└── LICENSE
```

目前入口為 `bmcmgr.cmd` 和 `bin/bmcmgr`。Bash 負責路由，`lib/modules/` 透過 `lib/protocol/` 呼叫 curl 與 jq。設備資料由 `helpers/devices.py` 寫入 SQLite v2。Vault 使用 Go helper，模擬器使用 Python 與 OpenSSL。上列目錄保留規劃結構，V01–V16 驗證狀態見 [測試記錄](docs/TESTING.md)。

## 7. 延伸設計文件
[CLI](docs/CLI.md) ｜ [Database](docs/DATABASE.md) ｜ [Redfish](docs/REDFISH.md) ｜ [Plugin](docs/PLUGIN.md) ｜ [Discovery](docs/DISCOVERY.md) ｜ [Security](SECURITY.md) ｜ [Tests](docs/TESTING.md)
