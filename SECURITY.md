# SECURITY — BMC Manager CLI

狀態：Phase 6 開發版已完成部分隔離驗證，完整安全驗收仍在規劃中。若有漏洞，勿公開真實帳密、Token 或設備清單；正式維護聯絡方式尚待公布。

## 1. 威脅模型
保護 BMC 帳密、Master Password、Session Token、SSH identity、裝置資產、設定及稽核資料。考量資料檔被複製、同主機其他低權限帳號、MITM、不可信 BMC 回應、惡意 Plugin、Shell/SQL injection、誤操作多台設備、韌體不相容與供應鏈風險。已遭 root/Admin 或同一 OS 使用者身分控制的主機非完整防禦邊界；Bash 不保證可靠記憶體抹除。使用最小權限 BMC 帳號與隔離的管理網路。

## 2. 安全需求
| ID | 需求 | 優先級 | 驗收 |
|---|---|---|---|
| SEC01 | 禁止明文密碼儲存 | P0 | DB/設定/log/cache 不含秘密 |
| SEC02 | Device/Credential 分離 | P0 | DB 僅 provider 參照 |
| SEC03 | Windows DPAPI CurrentUser | P0 | 異使用者正常情況無法解密；ACL 受控 |
| SEC04 | Linux Secret Service | P0 | Locked/unavailable 拒絕而非 fallback 明文 |
| SEC05 | Portable Encrypted Vault | P0 | Windows/Linux 解密、完整性與錯密碼拒絕 |
| SEC06 | Master Password | P0 | 隱藏 TTY 輸入、不落盤、不進 argv/env |
| SEC07 | 隱藏密碼輸入 | P0 | 不出現在終端回顯或歷史 |
| SEC08 | Redfish Session Token | P0 | Origin-bound、清理及逾時、無 token log |
| SEC09 | TLS 憑證驗證 | P0 | 不受信憑證、過期、hostname 錯誤拒絕 |
| SEC10 | 敏感資訊遮蔽 | P0 | 診斷/Raw/錯誤/稽核負向測試 |
| SEC11 | ACL/檔案權限 | P0 | Linux 600/700；Windows NTFS 使用者 ACL |
| SEC12 | Backup/Restore | P1 | 僅加密備份，還原預檢/原子替換 |
| SEC13 | Rotation | P1 | 安全更新/失敗回復，不殘留舊明文 |
| SEC14 | Vault Auto Lock | P1 | Idle/exit/disconnect 使保留的解鎖失效 |
| SEC15 | Windows Credential Manager | P1 | 使用者保護及權限驗證 |
| SEC16 | GPG Provider | P1 | 加密 backend 與相符金鑰驗證 |
| SEC17 | External Vault Integration | P2 | 最小權限、失效及無人值守測試 |

## 3. Credential Manager
| Provider | 預設用途 |
|---|---|
| prompt | 不儲存、單次互動取用 |
| session | 目前 shell context，結束即失效 |
| dpapi | Windows 本機模式，CurrentUser |
| secret-service | Linux Desktop 本機模式 |
| vault | Portable/Headless/WSL2（需解鎖或安全供應者） |
| wincred / gpg | 進階選配 |
| external | 企業與 Docker/非互動自動化；例如部署者的 Secret Manager |

DPAPI 使用個人身分保護，不使用 LocalMachine scope。隨 OS 使用者或主機移動可能不能解密，跨平台改用 Portable Vault 的加密匯出。Linux Secret Service 必須檢查 session bus、collection 與 lock 狀態；失敗時報錯，不默默降級。相同 credential_id 可綁定多裝置，但重要 BMC 建議不同帳密。

Provider 抽象：list/put/get/delete/status/test；list/status 不回傳秘密；get 只交給指定認證 adapter，最小期限。更換或刪除 Credential 時檢查 DB 關聯；若裝置仍引用，拒絕刪除或要求先重綁。非互動模式選擇已授權且可解鎖的 provider；否則回 exit 9，不提示掛起。

## 4. Vault 規格
- 在 V07 詳細選型：優先評估成熟 age 密碼加密模式及受審查 helper；如選 age，遵守其既有格式與 KDF，不套用自訂 AES-GCM 格式。另一候選為成熟函式庫提供 AES-256-GCM + Argon2id，隨機 salt、每次獨立 nonce、驗證 tag。禁止用 Bash 自製密碼演算法。
- Vault 內容包含 format version、credential IDs、帳號、秘密及必要中繼資料；整體加密。只在必要時解密至管線或受控 helper 記憶體，不寫明文暫存檔。
- 更新：鎖定 encrypted vault → 解密/驗證 → 修改 → 新加密檔（私有 ACL）→ 確認可讀且完整 → 原子替換；失敗保留原檔。備份只輸出加密內容；還原先驗證版本、完整性、參照衝突。
- unlock 僅在互動式 Shell 或另經審核的 Credential Agent 存活時有效；單次程序退出不留下解鎖 key。初期建議按次解鎖，Agent 尚未設計完成。
- 無人值守優先 OS credential 或外部短期秘密，不將 Master Password 寫進腳本、排程參數或環境變數。若失去解鎖資訊，無法保證復原。

## 5. 傳輸與 Session
- 僅 HTTPS 傳輸登入資料與 Token。預設驗證 chain、hostname、期限；自簽裝置應由使用者明確指定 CA/trust（如 --ca-file），其有效性仍須檢查。
- `--insecure` 僅明確單次指定的診斷/隔離測試用途，顯示警告及稽核，禁止作為持久預設或無人值守 credential 傳送方式；本設計禁止在跳過驗證時發送保存的秘密。
- Redfish SessionService 發現登入 URI；保存 token 與 session Location 於目前程序 context，正常退出或取消嘗試刪除 session，失敗不曝露 token；設備逾時仍可能留下暫時 session。
- Token 僅對原 BMC scheme/host/port 有效。拒絕跨 origin redirect/回覆 URI，避免洩露認證資料；SSH 驗證已知 host key。
- 協定 helper 必須透過安全 stdin/pipe/FD 或可信記憶體 IPC 傳遞敏感值，測試 curl header/body、登入、HTTP error path；不得把秘密插入 curl -u、-H 的 argv。
- 禁止把秘密放在命令列選項 `-p`；交互隱藏輸入或明確 `--password-stdin`（注意 stdin 不能同時放另一個 request payload）。

## 6. 寫入防護與稽核
變更前產生 target 清單、動作、參數摘要及能力檢查。dry-run 不送出任何變更，稽核 safe preview；危險操作必須確認，非互動僅對允許的操作採 --yes，不能跳過高危批次和韌體的額外確認策略。批次電源/韌體並行預設 1；遇未知結果停止該裝置寫入，不盲重送。
Firmware 須核對廠商、型號、版本、來源簽章或可信校驗、更新介面與相容性；不主動降版、不保證 rollback 或設備救援。
稽核欄位：timestamp、actor 本機身分、correlation ID、目標、命令 ID、結果、exit code、已遮蔽錯誤；不可記秘密、完整請求或登入回覆。Audit 資料屬敏感資產，依 ACL 保護與保留期限清理；本機 log 不聲稱可抵抗已入侵管理者的竄改。

## 7. 參考規格（實作時固定版本）
- Microsoft DPAPI：<https://learn.microsoft.com/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata>（CurrentUser 與 LocalMachine 範圍）
- DMTF Redfish DSP0266：<https://www.dmtf.org/standards/redfish>（Session、HTTPS、資源連結）
- Secret Service：<https://specifications.freedesktop.org/secret-service-spec/latest/>（設計參考，平台後端仍須驗證）
- age：<https://github.com/FiloSottile/age>（已選用 Go 模組 v1.4.0，見 [Vault](docs/VAULT.md)）

## 8. 安全驗收
依 [TESTING.md](docs/TESTING.md) 完成秘密洩露 sentinel、TLS、跨 origin、注入、目標確認、Vault 竄改、plugin trust、ACL、CVE 掃描。已測 DPAPI 同帳號讀寫、隔離 Secret Service、Vault 跨平台移轉、TLS 負向情境及模擬寫入取消。跨帳號 ACL、實機及發行前安全審查仍待驗證。
