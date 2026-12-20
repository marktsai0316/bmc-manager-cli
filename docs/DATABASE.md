# Device Database 設計（SQLite）

## 0.6.0-dev.1 實際使用的資料庫（schema v2）

| 模式 | 預設檔案 |
| --- | --- |
| Windows | `%LOCALAPPDATA%\bmcmgr\data\devices.sqlite3` |
| Linux | `$XDG_DATA_HOME/bmcmgr/devices.sqlite3`，未設定時使用 `$HOME/.local/share/bmcmgr/devices.sqlite3` |
| `--portable` | 專案或解壓目錄下的 `data/devices.sqlite3` |

設備匯出只包含 `alias`、`host`、`port`、`protocol`、`credential_id`。匯出檔不包含 CA 路徑。

首次開啟 v1 資料庫時，會先在同一資料夾建立 `devices-v1-*.sqlite3` 備份，再於交易內套用 [002.sql](../database/migrations/002.sql)。新增 CA 絕對路徑、自動註冊標記及 inventory 快取表。不儲存 CA 私鑰。清冊五分鐘後重新查詢，失敗時回報錯誤。設備刪除時一併清除快取。

新資料庫使用 Python sqlite3 與 [001.sql](../database/migrations/001.sql) 初始化 devices、credentials、audit_logs、schema_version。其餘下列表格仍屬規劃。資料庫檔名為 devices.sqlite3，僅存資產資料和憑證 ID。檢查版本及遷移校驗值，遇未知版本停止。Linux 要求目錄和資料庫限本人存取，Windows 使用使用者資料夾繼承的 ACL。Portable 模式另用專案下 data 目錄。

別名限 1–64 字元，英數開頭，可含底線和連字號，統一小寫。預設 Redfish 443。匯入最多 4 MiB、10000 筆，憑證 ID 須已在本庫登錄。仍被引用的憑證不能透過 CLI 修改或刪除，還原 Portable Vault 前需先解除其設備關聯。

**以下為長期設計，實際路徑與已支援的遷移以上節為準。**

## 1. 儲存位置
| 類型 | Windows | Linux |
|---|---|---|
| 設定 | %LOCALAPPDATA%/bmcmgr/config/ | $XDG_CONFIG_HOME/bmcmgr/（預設 ~/.config） |
| DB、資產 | %LOCALAPPDATA%/bmcmgr/data/ | $XDG_DATA_HOME/bmcmgr/（預設 ~/.local/share） |
| Cache | %LOCALAPPDATA%/bmcmgr/cache/ | $XDG_CACHE_HOME/bmcmgr/（預設 ~/.cache） |
| Log、狀態 | %LOCALAPPDATA%/bmcmgr/state/ | $XDG_STATE_HOME/bmcmgr/（預設 ~/.local/state） |
| Secret ciphertext | 使用者受控目錄 | provider 或私有目錄 |

Portable Mode 統一 `<install-root>/data/` 下子路徑，明確啟用、檢查可寫與 ACL；非 NTFS/無可靠權限時警告並拒絕不安全的秘密保存。Docker /data/ 掛載，勿把 secret 放入 image。

## 2. 預定 schema（欄位最小契約）
ID 用內部穩定 UUID/Text；Alias 可改但唯一（規劃小寫比較）。時間統一 UTC ISO 8601；severity/state/protocol 為明確 enum 或驗證值。
| Table | PK | 主要欄位／約束 |
|---|---|---|
| devices | device_id | alias UNIQUE, host, port, protocol, credential_id FK nullable, service_uuid nullable, vendor, model, tags_json, last_seen_at, created_at, updated_at |
| credentials | credential_id | provider, provider_ref UNIQUE, display_name, created_at；無密碼 |
| groups | group_id | name UNIQUE, description |
| group_members | (group_id,device_id) | FKs，成員唯一 |
| racks | rack_id | name UNIQUE, location, height_u >0 |
| rack_members | (rack_id,device_id) | FKs, start_u, height_u；一裝置至多一 rack，位置範圍/重疊交易檢查 |
| interfaces | (device_id,resource_id) | MAC, addresses_json, source_uri, observed_at |
| capabilities | (device_id,key) | state, resource_uri, details_json, observed_at |
| inventory | (device_id,resource_id) | kind, value_json, observed_at, source_uri |
| health_history | health_id | device_id, status, detail_json, observed_at |
| tasks | task_id | device_id, correlation_id, action, remote_task_uri, state, percent, error_code, timestamp；無 token |
| audit_logs | audit_id | actor, device_id nullable, correlation_id, command_id, timestamp, outcome, exit_code, safe_details |
| settings | key | value_json（非秘密） |
| schema_version | version | applied_at, migration_checksum |

必要索引：devices(alias/service_uuid/host+port+protocol)、group_members(device_id)、rack_members(rack_id,start_u)、inventory(device_id,kind)、tasks(state,updated_at)、health_history(device_id,observed_at)、audit_logs(timestamp,correlation_id)。tasks 的 timestamp 由 created_at、updated_at 實作。未驗證 UUID 不作唯一信任證明；設備間 UUID 衝突要人工處理。裝置刪除 FK 交易清除成員及快取，audit 保存摘要；仍被引用 credential 不可刪除。

## 3. 讀寫、並行、遷移
- 每次連線啟用 foreign_keys；驗證 schema version、busy timeout（建議 5s）及交易結果。只使用綁定/已驗證參數，不將外部文字拼接成 SQL。
- 單次 import/add/rack placement 使用原子 transaction。Workers 不直接同時覆寫同 DB；collector 集中寫入。WAL 是否啟用依本機檔案系統及實測，不假設 NAS share 可安全 WAL。
- schema 檔位於 database/schema/，連續編號 migration 在 database/migrations/；先備份、一 transaction（適用時）、完整性驗證，拒絕未知新版本；遷移失敗不覆寫原資料。
- 健康/inventory/capability 快取含 observed_at / stale status；即時命令不得把舊值假裝當前值。設計暫定保留：health 30 天、audit 90 天、task 30 天，皆可設定且不自動刪除進行中任務。保留策略須在實作驗證並提供 export。

## 4. Import / Export
JSON versioned document；CSV 用穩定表頭。例：
```json
{"schema_version":1,"devices":[
  {"alias":"server01","host":"192.168.1.101","port":443,
   "protocol":"redfish","credential_id":"cred-001"}
]}
```
匯入前驗證所有欄位、大小上限、重複 alias/endpoint/UUID、credential ref；未知 credential 要求重綁或標記未設定，禁止默認使用別的 secret。預設不覆蓋已註冊設備，提供 dry-run 和明確衝突策略；同批錯誤預設 rollback。CSV 不輸出可執行公式；報告、備份不得包含 provider 密文以外的秘密。Metadata export 與 encrypted Vault backup 是分開動作。

## 5. 驗收
並行 8/64 worker、同一裝置重複匯入、FK/重疊 U 檢查、鎖競爭、崩潰/遷移失敗、備份還原、特殊字元/SQL injection 及 DB/WAL sentinel 掃描，詳見 [TESTING.md](TESTING.md)。
