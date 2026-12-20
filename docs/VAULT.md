# Portable Vault 操作與復原

## 還原前檢查設備關聯

請用 `.\bmcmgr.cmd --portable device list` 查看可攜版資料庫。省略 `--portable` 會查詢使用者的預設資料庫。

若仍有設備引用憑證 ID，`vault restore` 會拒絕還原，受引用的憑證也無法修改或刪除。先將 `ALIAS` 換成實際別名，預覽解除關聯的結果。

```powershell
.\bmcmgr.cmd --portable device edit ALIAS --clear-credential --dry-run
```

確認後移除 `--dry-run` 執行，逐一解除相關設備的關聯，再進行還原。

## 儲存位置

預設使用專案根目錄的 `.bmcmgr-vault`，可將環境變數 `BMCMGR_VAULT_DIR` 指向可信任的絕對目錄。此變數只放路徑。請選擇私人、未共用且不受他人修改的上層目錄，讓 `vault init` 建立子目錄。Linux 要求目前帳戶擁有目錄及檔案，群組和其他使用者不得有權限。WSL 建議使用 Linux 家目錄，例如 `export BMCMGR_VAULT_DIR="$HOME/.bmcmgr-vault"`。Windows 請使用支援私人 ACL 和硬連結的 NTFS。無權限保護的共用磁碟不適合直接操作。

`vault status` 回報 `missing`（尚無主檔）或 `locked`（主檔存在）。此命令不解密，不代表內容已驗證。使用 `--portable credential list` 驗證主密碼和完整性。`--portable credential add|edit|delete|test ID` 的 ID 規則與本機模式相同。項目 ID 和備份名稱可出現在輸出、檔名或操作紀錄，請勿使用秘密作為名稱。

## 備份及跨平台移轉

1. 在來源端執行 `vault backup first`，輸入 `first` 確認，再輸入主密碼。這會建立 `backup-first.age`。省略名稱時使用 `default`。相同名稱不可覆寫，請換另一個名稱。
2. 在目的端先使用 `vault init` 建立全新的私有儲存區。若目的端已有資料，先用不同名稱備份，避免遺失。只複製來源端的 `backup-first.age` 到目的端私有目錄。Linux 確認檔案屬於本人且模式為 600，Windows 讓檔案繼承目的目錄的私人 ACL。
3. 先執行 `vault restore first --dry-run`，依序輸入目的端目前主密碼和來源備份主密碼。確認成功後，執行 `vault restore first` 並輸入 `first` 確認。這會整體取代 `vault.age`，不合併項目。之後使用來源端主密碼。
4. 執行 `--portable credential list` 確認結果。原主檔若已毀損，請保留原目錄，改在新的私有目錄執行前述步驟。

## 格式與限制

- 以 [filippo.io/age v1.4.0](https://pkg.go.dev/filippo.io/age@v1.4.0) 的密碼模式加密完整版本 1 JSON，包含 ID、帳號和密碼。使用套件預設 scrypt 工作因子，讀取上限 logN 18。密文上限 8 MiB，帳密欄位限單行 UTF-8，各自最多 16384 位元組。
- 寫入流程包含排他目錄鎖、同目錄密文暫存、讀回驗證和替換。程序意外終止可能留下 `.write-lock`，請先確認沒有其他操作及保留備份，再處理殘留鎖。請勿在檔案同步期間操作。未驗證斷電復原。
- 每次操作重新輸入主密碼，不提供持續解鎖、密碼重設或自動跨後端遷移。Bash 和 Go 均無法保證完全清除記憶體副本。請先以測試帳密評估。
- Go 模組以 go.mod、go.sum 鎖定。原始碼建置方式見 [README](../README.md)。helper 執行檔不納入 Git。
