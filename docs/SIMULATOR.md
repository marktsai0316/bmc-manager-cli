# BMC 模擬器測試教學

## Phase 8.4 虛擬光碟與一次性開機

1. 在 PowerShell 視窗 A 啟動模擬器。使用 ZIP 時將 `python` 換成 `.\runtime\python\python.exe`。

```powershell
python simulator/redfish.py --port 8443 --media-scenario success
```

2. 在視窗 B 登錄本次清單，確認設備是 `127.0.0.1:8443`。若有舊憑證，先核對清單再確認更新。

```powershell
$Manifest = (Read-Host '貼上本次 instances.json 完整路徑').Trim('"')
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '探索失敗' }
$Device = $Saved.results[0].data.candidates[0].alias
if (-not $Device) { throw '沒有可用設備' }
.\bmcmgr.cmd device info $Device
```

3. 逐行執行。預覽不改變狀態。正式模擬掛載時依序輸入 `insert`、`127.0.0.1`，各按 Enter。確認 `Inserted=true` 且檔名為 `os.iso` 才繼續。

```powershell
.\bmcmgr.cmd -d $Device media list
.\bmcmgr.cmd -d $Device media insert --url https://media.example.test/os.iso --dry-run
.\bmcmgr.cmd -d $Device media insert --url https://media.example.test/os.iso
.\bmcmgr.cmd -d $Device media status -o json
```

4. 設定一次性光碟開機再重新啟動。兩次操作分別輸入 `override` 和 `restart`，第二次確認都輸入 `127.0.0.1`。預期 `LastBoot=Cd`。模擬器只記錄開機來源，不讀取 ISO 或安裝系統。

```powershell
.\bmcmgr.cmd -d $Device boot override cd
.\bmcmgr.cmd -d $Device power restart
.\bmcmgr.cmd -d $Device boot status
```

5. 卸載時輸入 `eject`、`127.0.0.1`。確認 `Inserted=false`，檢查健康與事件。空光碟機重做步驟 4 會回退到 `Hdd` 並記錄警告。

```powershell
.\bmcmgr.cmd -d $Device media eject --dry-run
.\bmcmgr.cmd -d $Device media eject
.\bmcmgr.cmd -d $Device media status
.\bmcmgr.cmd -d $Device health media
.\bmcmgr.cmd -d $Device log list
```

6. 視窗 A 輸入 `q` 按 Enter 停止。測試異常時將步驟 1 的 `success` 換成下列值，重新登錄後執行步驟 3。掛載命令結束後立即查 `$LASTEXITCODE`。

| 情境 | 結束碼 | 預期結果 |
|---|---|---|
| `failure` | 11 | 掛載失敗，`health media` 顯示 Warning |
| `denied` | 5 | 拒絕操作，狀態不變 |
| `disconnect` | 3 | 模擬器已執行但回覆中斷。先查 `media status`，不要直接重送 |

## Phase 8.3 模擬韌體更新與結果驗證

使用兩個 PowerShell 視窗。僅使用隨附的模擬檔，程式不會上傳檔案或刷寫實機。版本與工作都保存在記憶體，關閉 Python 程序會清除狀態。

### 1. 視窗 A 啟動成功情境

如果舊模擬器仍在執行，先輸入 `q` 並按 Enter。使用測試 ZIP 時，將 `python` 換成 `.\runtime\python\python.exe`。

```powershell
python simulator/redfish.py --port 8443 --firmware-scenario success
```

### 2. 視窗 B 重新登錄

使用本次啟動的清單，確認主機是 `127.0.0.1`、連接埠為 `8443`。若程式提示更新 CA，核對新清單和路徑後再確認。

```powershell
$Manifest = (Read-Host '貼上本次 instances.json 完整路徑').Trim('"')
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '探索失敗' }
$Device = $Saved.results[0].data.candidates[0].alias
if (-not $Device) { throw '沒有可用設備' }
.\bmcmgr.cmd device info $Device
.\bmcmgr.cmd -d $Device firmware inventory
```

### 3. 預檢、更新 BMC 並核對結果

```powershell
.\bmcmgr.cmd -d $Device firmware update --target bmc --file .\simulator\firmware\bmc.bin --dry-run
.\bmcmgr.cmd -d $Device firmware update --target bmc --file .\simulator\firmware\bmc.bin --wait --interval 2 --wait-timeout 60
```

第二行也會先執行預檢。確認 BMC 從 2.10 升到 2.11，依序輸入 `bmc` 和 `127.0.0.1`。若使用 `--admin-prompt` 啟動模擬器，第二行要在 `firmware` 前加入 `-u tester`。工作約需 12 秒。預期 `Status=Verified`、`ObservedVersion=2.11`、`Uploaded=false`。

```powershell
.\bmcmgr.cmd -d $Device task list
.\bmcmgr.cmd -d $Device firmware bmc
.\bmcmgr.cmd -d $Device bmc version
```

第一個模擬更新工作通常是 ID 8。重複更新相同版本會被拒絕。

### 4. 更新 BIOS

```powershell
.\bmcmgr.cmd -d $Device firmware update --target bios --file .\simulator\firmware\bios.bin --wait
.\bmcmgr.cmd -d $Device bios info
```

核對後輸入 `bios` 和 `127.0.0.1`，各按 Enter。預期 BIOS 版本從 1.20 升到 1.21。

### 5. 驗證失敗、斷線與逾時

每個情境都要重新啟動視窗 A，將第一步的 `success` 換成下表參數，再重做步驟 2 與 3。逾時測試請將第三步的 `--wait-timeout 60` 改為 `--wait-timeout 3`。

| 情境 | 預期結果 |
| --- | --- |
| `failure` | 進度到 60% 時失敗，狀態為 Exception，BMC 仍為 2.10 |
| `disconnect` | 接受後中斷回覆，CLI 回傳 3。工作仍會完成，不要再次提交 |
| `timeout` | 工作約需 120 秒，等待 3 秒後回傳 7，工作繼續進行 |

Ctrl+C 只中止本機等待。遇到 `Unknown` 或中斷時，請保持視窗 A 執行，以工作清單中的實際 ID 取代下方的 8。不要再執行 `firmware update`。

```powershell
.\bmcmgr.cmd -d $Device firmware status
.\bmcmgr.cmd -d $Device task list
.\bmcmgr.cmd -d $Device task wait 8 --wait-timeout 180
.\bmcmgr.cmd -d $Device firmware inventory
```

## Phase 8.2 Task 工作管理

使用下方 Phase 8.1 的步驟 1 和 2 啟動模擬器、登錄設備並取得 `$Device`。工作範例由模擬器建立，重新啟動 Python 程序可重設。`firmware update --dry-run` 不會建立或變更任何工作。

| ID | 初始狀態 | 用途 |
| --- | --- | --- |
| 1 | New | 首次讀取後約 12 秒完成，包含 `task list` 的讀取 |
| 2 | Running | 維持 40%，適合驗證逾時、Ctrl+C 和取消 |
| 3 | Completed | 已完成，進度 100% |
| 4 | Exception | 模擬失敗，包含錯誤訊息 |
| 5 | Cancelled | 已取消 |
| 6 | Running | 不支援取消 |
| 7 | Unknown | 結果與進度不明 |

### 1. 在視窗 B 觀察進度

```powershell
.\bmcmgr.cmd -d $Device task wait 1 --interval 2 --wait-timeout 30
.\bmcmgr.cmd -d $Device task list
.\bmcmgr.cmd -d $Device task status 4 -o json
```

第一行預期顯示 `Completed` 和 100%。第三行查看 `Message` 中的失敗原因。若要把最終結果交給 PowerShell，請用 `-o json | ConvertFrom-Json`，保持 stderr 與 stdout 分開。

### 2. 驗證逾時不會取消工作

```powershell
.\bmcmgr.cmd -d $Device task wait 2 --interval 1 --wait-timeout 3 -o json
$LASTEXITCODE
.\bmcmgr.cmd -d $Device task status 2
```

等待逾時回傳 7，結果為 `Unknown`。重新查詢仍為 `Running`。也可執行 `.\bmcmgr.cmd -d $Device task wait 2`，按 Ctrl+C 停止追蹤，再查詢一次。

### 3. 預覽並取消

```powershell
.\bmcmgr.cmd -d $Device task cancel 2 --dry-run
.\bmcmgr.cmd -d $Device task status 2
.\bmcmgr.cmd -d $Device task cancel 2
.\bmcmgr.cmd -d $Device task status 2
```

前兩行不會取消。第三行須核對工作及主機，再依序輸入 `cancel`、`127.0.0.1`，各按 Enter。若以 `--admin-prompt` 啟動，實際取消時請加 `-u tester` 或使用 Operator 帳號。最後應顯示 `Cancelled`。工作 6 的取消預覽會回傳 6。若連線中斷，先用 `task status 2` 查詢結果。

## Phase 8.1 韌體盤點與更新預檢

### 1. 視窗 A 啟動本機模擬器

在專案根目錄執行以下命令。使用 Windows 測試 ZIP 時，將開頭的 `python` 換成 `.\runtime\python\python.exe`。若舊版占用 8443，先在舊視窗輸入 `q` 再按 Enter。

```powershell
python simulator/redfish.py --port 8443
```

### 2. 視窗 B 登錄並確認目標

開啟同一目錄，貼上視窗 A 顯示的清單路徑。若出現 CA 更新提示，核對來源後再確認。

```powershell
$Manifest = (Read-Host '貼上本次 instances.json 完整路徑').Trim('"')
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '探索失敗' }
$Device = $Saved.results[0].data.candidates[0].alias
if (-not $Device) { throw '沒有可用設備' }
.\bmcmgr.cmd device info $Device
```

### 3. 盤點版本

主機應為 `127.0.0.1`，連接埠為 `8443`。8.3 模擬器的 `PreflightOnly` 為 false，單獨執行預檢仍只會查詢。

```powershell
.\bmcmgr.cmd -d $Device firmware inventory
.\bmcmgr.cmd -d $Device firmware bmc
.\bmcmgr.cmd -d $Device firmware bios
.\bmcmgr.cmd -d $Device firmware status
```

| 元件 | 目前版本 | 預檢候選版本 |
| --- | --- | --- |
| BMC | 2.10 | 2.11 |
| BIOS | 1.20 | 1.21 |
| CPLD | 1.05 | 僅盤點 |
| RAID Controller | 2.10 | 僅盤點 |
| NIC | 3.20 | 僅盤點 |
| PSU | 1.08 | 僅盤點 |

### 4. 分別預檢 BMC 和 BIOS

```powershell
.\bmcmgr.cmd -d $Device firmware update --target bmc --file .\simulator\firmware\bmc.bin --dry-run -o json
.\bmcmgr.cmd -d $Device firmware update --target bios --file .\simulator\firmware\bios.bin --dry-run -o json
.\bmcmgr.cmd -d $Device firmware inventory
```

確認 `results[0].data` 中的 `Status` 為 `preview`、`Uploaded` 為 false。最後一次盤點的版本應保持不變。隨附的 `.bin` 是 JSON 模擬資料，不能用於實機。

### 5. 驗證目標不符時拒絕

故意將 BIOS 測試檔指定給 BMC，預期 `$LASTEXITCODE` 為 2。此命令不會修改任何檔案。

```powershell
.\bmcmgr.cmd -d $Device firmware update --target bmc --file .\simulator\firmware\bios.bin --dry-run
$LASTEXITCODE
```

## Phase 7.5 User 帳號管理練習

### 1. 視窗 A 啟動管理員模式

先在舊模擬器視窗輸入 `q` 並按 Enter。以下只使用本機測試帳號，請勿輸入真實密碼。測試包將 `python` 換成 `.\runtime\python\python.exe`。

```powershell
python simulator/redfish.py --port 8443 --admin-prompt
```

輸入兩次相同的臨時管理員密碼（12–128 個可列印 ASCII 字元，不能全為空白），輸入時不回顯。這個模式只支援單台模擬器。管理員名稱為 `tester`。一般模式仍可匿名列出測試帳號和預覽，但無法實際變更帳號。

### 2. 視窗 B 重新登錄並預覽

在同一專案或解壓目錄貼上視窗 A 顯示的清單路徑。核對 CA 更新提示及 `device info` 的主機與埠。

```powershell
$Manifest = (Read-Host '貼上這次的 instances.json 路徑').Trim('"')
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '探索失敗' }
$Device = $Saved.results[0].data.candidates[0].alias
if (-not $Device) { throw '查無設備別名' }
.\bmcmgr.cmd device info $Device
.\bmcmgr.cmd -d $Device user list
.\bmcmgr.cmd -d $Device user add demo Operator --dry-run
```

初始清單只有 `tester`。預覽後仍沒有 `demo`。

### 3. 新增並驗證登入

```powershell
.\bmcmgr.cmd -d $Device -u tester user add demo Operator
```

依提示輸入管理員密碼、目標帳號 `demo`、主機 `127.0.0.1`，再輸入兩次新的測試密碼。每個答案都按 Enter。用下列命令確認新帳號已啟用，第二行請輸入 `demo` 的密碼。

```powershell
.\bmcmgr.cmd -d $Device user list -o json
.\bmcmgr.cmd -d $Device -u demo system info
```

### 4. 測試停用、角色與密碼變更

逐行執行。每次變更都要重新登入並確認目標。第一行停用後，用 `-u demo system info` 登入應失敗。重新啟用後可改為唯讀並更新密碼。

```powershell
.\bmcmgr.cmd -d $Device -u tester user disable demo
.\bmcmgr.cmd -d $Device -u demo system info
.\bmcmgr.cmd -d $Device -u tester user enable demo
.\bmcmgr.cmd -d $Device -u tester user role demo ReadOnly
.\bmcmgr.cmd -d $Device -u tester user password demo
.\bmcmgr.cmd -d $Device -u demo system info
.\bmcmgr.cmd -d $Device user list
```

在管理員模式下，未登入仍可查詢公開模擬資料。`ReadOnly` 不能寫入，`Operator` 可以操作模擬設備，只有 `Administrator` 可以變更帳號。舊版電源、Boot、BIOS 和 Network 寫入範例在此模式下也要加 `-u tester` 或其他有操作權限的帳號。

### 5. 刪除測試帳號

```powershell
.\bmcmgr.cmd -d $Device -u tester user delete demo --dry-run
.\bmcmgr.cmd -d $Device -u tester user delete demo
.\bmcmgr.cmd -d $Device user list
```

確認清單只剩 `tester`。執行 `user disable tester --dry-run` 應因保護最後一名管理員而回傳 5。停止 Python 程序後，所有模擬帳號、密碼驗證資料與工作階段都會消失。

## Phase 7.4 Storage 故障驗證

### 1. 視窗 A 啟動硬碟故障情境

若已有模擬器占用 8443，先在該視窗輸入 `q` 並按 Enter。從原始碼執行下列命令。使用 Windows 測試 ZIP 時，將開頭的 `python` 換成 `.\runtime\python\python.exe`。

```powershell
python simulator/redfish.py --port 8443 --fault drive
```

### 2. 視窗 B 登錄這次的模擬設備

在專案或解壓目錄執行。貼上視窗 A 顯示的 `instances.json` 路徑，不含引號。若出現更新 CA 的提示，請核對主機、連接埠與新路徑。

```powershell
$Manifest = Read-Host '輸入 instances.json 路徑'
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '探索失敗，請確認模擬器與清單路徑' }
$Device = $Saved.results[0].data.candidates[0].alias
if (-not $Device) { throw '查無設備別名' }
.\bmcmgr.cmd device info $Device
```

### 3. 核對硬碟與磁碟區

```powershell
.\bmcmgr.cmd -d $Device storage list
.\bmcmgr.cmd -d $Device storage controller
.\bmcmgr.cmd -d $Device storage drive
.\bmcmgr.cmd -d $Device storage drive Drive1 -o json
.\bmcmgr.cmd -d $Device storage volume
.\bmcmgr.cmd -d $Device storage raid
```

| 實體硬碟 | 配置 | 故障情境預期結果 |
| --- | --- | --- |
| Drive1–4 | 4 × 4 TB SAS HDD，Volume1 為 RAID 5，可用 12 TB | Drive1 為 Critical，Volume1 狀態 Degraded、健康 Warning |
| Drive5–6 | 2 × 960 GB SATA SSD，Volume2 為 RAID 1，可用 960 GB | Volume2 維持 OK |
| Drive7–8 | 2 × 1.92 TB PCIe NVMe，直接連接 | 不屬於 RAID，維持 OK |

### 4. 驗證健康與事件

```powershell
.\bmcmgr.cmd -d $Device health storage
.\bmcmgr.cmd -d $Device health
.\bmcmgr.cmd -d $Device log critical
```

只啟用 `--fault drive` 時，Storage 與 Overall 都應為 Critical，事件記錄有一筆 `Drive1 failed, RAID5 degraded`。若要恢復正常，請用 `q` 結束模擬器，移除 `--fault drive` 後重新啟動，再用新清單重做步驟 2–4。正常情境的兩個磁碟區與 Storage 健康值均為 OK。

## Phase 7.3 Boot 開機驗證

依下方「開始前」與「視窗 B 重新註冊」取得 `$Device`。先執行 `.\bmcmgr.cmd device info $Device`，確認是本次的 `127.0.0.1` 和連接埠。以下只在新啟動的本機模擬器練習，保持視窗 A 執行。模擬器只記錄選擇的開機目標，不會進行真正的 PXE 連線或重新啟動 Windows。

### 1. 查詢與預覽

```powershell
.\bmcmgr.cmd -d $Device boot order
.\bmcmgr.cmd -d $Device boot options
.\bmcmgr.cmd -d $Device boot override pxe --dry-run
.\bmcmgr.cmd -d $Device boot status
```

預覽顯示 `Pxe` 和 `Once`。最後一行仍應顯示 `Mode=Disabled`、`Target=None` 和 `LastBoot=Hdd`。

### 2. 指定下一次使用 PXE

逐行執行。每次寫入 Boot 時，依序輸入 `override` 和 `127.0.0.1`。每次執行模擬重啟時，依序輸入 `restart` 和 `127.0.0.1`。每個答案都按 Enter。

```powershell
.\bmcmgr.cmd -d $Device boot override pxe
.\bmcmgr.cmd -d $Device boot status
.\bmcmgr.cmd -d $Device power restart
.\bmcmgr.cmd -d $Device boot status
.\bmcmgr.cmd -d $Device power restart
.\bmcmgr.cmd -d $Device boot status
```

| 時點 | Mode | Target | LastBoot |
| --- | --- | --- | --- |
| 指定後，尚未重啟 | Once | Pxe | Hdd |
| 第一次重啟後 | Disabled | None | Pxe |
| 第二次重啟後 | Disabled | None | Hdd |

關機不會消耗一次性設定，關機後開機才會使用它。若 `bios pending` 有待套用值，重啟時也會一併生效。

### 3. 持續使用 USB，再取消

```powershell
.\bmcmgr.cmd -d $Device boot override usb continuous
.\bmcmgr.cmd -d $Device power restart
.\bmcmgr.cmd -d $Device boot status
.\bmcmgr.cmd -d $Device boot override none
.\bmcmgr.cmd -d $Device boot status
.\bmcmgr.cmd -d $Device power restart
.\bmcmgr.cmd -d $Device boot status
.\bmcmgr.cmd -d $Device boot order
```

取消後模式立即變成 `Disabled`，`LastBoot` 仍為 `Usb`，直到重啟才回到 `Hdd`。最後的開機順序應與第一步一致。

## Phase 7.2 BIOS 設定與重啟驗證

先依下方「開始前」及「視窗 B 重新註冊」啟動一台新模擬器並取得 `$Device`。用 `.\bmcmgr.cmd device info $Device` 確認主機是 `127.0.0.1` 且連接埠符合視窗 A。以下電源操作只供這台模擬設備使用。

### 1. 確認預設值並預覽

```powershell
.\bmcmgr.cmd -d $Device bios attributes
.\bmcmgr.cmd -d $Device bios registry
.\bmcmgr.cmd -d $Device bios set BootMode Legacy --dry-run
.\bmcmgr.cmd -d $Device bios pending -o json
```

預覽後 `Pending` 應為 `{}`。`MemoryFrequency` 唯讀，嘗試修改會回傳 2。

### 2. 暫存變更

執行第一行後，依序輸入 `set` 和 `127.0.0.1`，各按 Enter。接著確認 `get` 仍顯示 `UEFI`，而 `pending` 顯示 `Legacy`。

```powershell
.\bmcmgr.cmd -d $Device bios set BootMode Legacy
.\bmcmgr.cmd -d $Device bios get BootMode
.\bmcmgr.cmd -d $Device bios pending
```

### 3. 讓模擬設備重新開機

保持視窗 A 的 Python 程序執行。下列第一行需輸入 `restart` 和 `127.0.0.1`。重啟後 `BootMode` 應為 `Legacy`，`Pending` 應清空。關機後再開機也會套用設定，單獨關機不會套用。

```powershell
.\bmcmgr.cmd -d $Device power restart
.\bmcmgr.cmd -d $Device bios get BootMode
.\bmcmgr.cmd -d $Device bios pending
```

### 4. 還原預設值

先檢查預覽。還原會覆蓋全部可寫屬性的待套用值。第二行依序輸入 `reset-default` 和 `127.0.0.1`，再依上一步確認重啟。最後確認 `BootMode` 回到 `UEFI`。

```powershell
.\bmcmgr.cmd -d $Device bios reset-default --dry-run
.\bmcmgr.cmd -d $Device bios reset-default
.\bmcmgr.cmd -d $Device bios pending
.\bmcmgr.cmd -d $Device power restart
.\bmcmgr.cmd -d $Device bios get BootMode
```

關閉 Python 程序會清除全部模擬狀態，包括仍未套用的設定。

## Phase 7.1 網路設定練習

1. 依下方「開始前」啟動一台模擬器。使用「視窗 B 重新註冊」的步驟取得 `$Device`，確認目標為本次的 `127.0.0.1`。
2. 在視窗 B 查詢初始值，預覽後再次讀取。新啟動的模擬器預設 `VLANEnable` 為 `false`，預覽後仍為 `false`。

```powershell
.\bmcmgr.cmd -d $Device network info
.\bmcmgr.cmd -d $Device network vlan
.\bmcmgr.cmd -d $Device network set vlan 42 --dry-run
.\bmcmgr.cmd -d $Device network vlan
```

3. 執行下列第一行，核對變更後依序輸入 `set` 和 `127.0.0.1`，各按 Enter。任一步輸入不符會取消。第二行應顯示 `VLANEnable` 為 `true`、`VLANId` 為 `42`。

```powershell
.\bmcmgr.cmd -d $Device network set vlan 42
.\bmcmgr.cmd -d $Device network vlan -o json
```

4. 也可預覽其他設定。只有模擬器記憶體會改變，電腦網卡與連線位址保持原狀。重新啟動會還原所有模擬值。

```powershell
.\bmcmgr.cmd -d $Device network set hostname lab-bmc --dry-run
.\bmcmgr.cmd -d $Device network set dhcp off --dry-run
.\bmcmgr.cmd -d $Device network set ntp off --dry-run
```

## 開始前

在原始碼目錄可用 `python simulator/redfish.py --port 8443`。使用 Windows 測試 ZIP 時，請在解壓目錄執行 `.\runtime\python\python.exe simulator/redfish.py --port 8443`。

每次重新啟動後，請使用視窗 A 這次印出的 `instances.json`。若要用 `-d` 查詢，請重新執行 [discover --save](DISCOVERY.md) 以更新 CA 路徑，再用 `.\bmcmgr.cmd device list` 確認別名。

## Phase 6 電源、健康、事件與故障模擬

只使用你本機的模擬器。若舊版還在執行，先在原視窗輸入 `q` 再按 Enter。用兩個 PowerShell 視窗開啟專案或解壓目錄。

### 1. 視窗 A 啟動故障情境

```powershell
python simulator/redfish.py --port 8443 --fault cpu --fault fan --fault psu
```

使用 Windows 開發版 ZIP 時，將開頭的 `python` 替換為 `.\runtime\python\python.exe`。三種故障可任意組合，分別模擬 CPU 過熱、風扇停轉與電源供應器異常。不加 `--fault` 即為正常情境。每次啟動重新建立事件與電源狀態。

### 2. 視窗 B 重新註冊並選取這次啟動的設備

複製視窗 A 印出的 `instances.json` 完整路徑，在提示時貼上路徑本身，不含引號。

```powershell
$Manifest = Read-Host '輸入 instances.json 路徑'
$Saved = .\bmcmgr.cmd discover --simulator "$Manifest" --save -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw '未儲存，請檢查模擬器與清單' }
$Device = $Saved.results[0].data.candidates[0].alias
.\bmcmgr.cmd device info $Device
```

若程式列出手動登錄設備的新 CA 路徑，核對後輸入 `yes`。確認設備主機是 `127.0.0.1` 且連接埠符合視窗 A，再進行下列操作。

### 3. 診斷、查詢與監控

```powershell
.\bmcmgr.cmd -d $Device diag
.\bmcmgr.cmd -d $Device health
.\bmcmgr.cmd -d $Device health sensor
.\bmcmgr.cmd -d $Device power status
.\bmcmgr.cmd -d $Device power consumption
.\bmcmgr.cmd -d $Device sensor watch --interval 2 --count 3
.\bmcmgr.cmd -d $Device log critical
```

三種故障一起啟動時，預期整體為 Critical，事件中有三筆 Critical。CPU1 為 98 °C，Fan1 和 PSU1 讀值為 0。健康狀態 Unknown 代表資訊不足。正常情境下部分感測器數值隨時間變動。`--interval` 是兩次查詢間的等待秒數。省略 `--count` 會持續執行，按 Ctrl+C 結束。

### 4. 預覽及模擬關機、開機

```powershell
.\bmcmgr.cmd -d $Device power off --dry-run
.\bmcmgr.cmd -d $Device power status
.\bmcmgr.cmd -d $Device power off
.\bmcmgr.cmd -d $Device power status
.\bmcmgr.cmd -d $Device power on
```

預覽不會送出電源操作。正式執行模擬關機時，第一次輸入 `off`，第二次輸入 `127.0.0.1`，各按一次 Enter。狀態會從 On 變成 Off。開機時依序輸入 `on` 和 `127.0.0.1`。輸入不符會取消。這些操作只改變模擬器記憶體，不會關閉 Windows。

### 5. 匯出並清除測試日誌

```powershell
.\bmcmgr.cmd -d $Device log list
.\bmcmgr.cmd -d $Device log export | Set-Content -Encoding UTF8 ".\$Device-events.json"
.\bmcmgr.cmd -d $Device log clear --dry-run
.\bmcmgr.cmd -d $Device log clear
.\bmcmgr.cmd -d $Device log list
```

匯出範例會覆寫同名檔案。清除時依序輸入 `clear` 和 `127.0.0.1`，再查詢應看到空清單。清除歷史事件不會修復故障；若要恢復正常，停止模擬器後不帶故障參數重新啟動，再更新 CA 路徑。

## Phase 5 快速開始（Windows PowerShell）

在兩個 PowerShell 視窗切換到專案根目錄。需要 Python 3、Git for Windows、curl 和 jq。

### 1. 在視窗 A 啟動兩台設備

```powershell
python simulator/redfish.py --count 2 --port 8443
```

兩台 HTTPS 服務分別使用 8443、8444。若埠已占用，換一組連續可用的埠。不指定 `--port` 時由系統分配。保持視窗 A 開啟。

### 2. 在視窗 B 確認清單並儲存設備

```powershell
$file = Get-ChildItem "$env:TEMP\tmp*\instances.json" -File |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $file) { throw '找不到 instances.json，請先啟動模擬器。' }
$file.FullName
```

請先核對路徑和視窗 A 印出的一致。若同時執行多組模擬器，最新清單可能屬於別組。只使用自己啟動的模擬器清單，其中指定的 CA 會用於 HTTPS 驗證。

```powershell
.\bmcmgr.cmd discover --simulator "$($file.FullName)" --save
.\bmcmgr.cmd device list
```

只儲存驗證成功的本機端點。空資料庫會從 `bmc01` 開始分配別名。命令最後是 `--save`，不要加反斜線。

#### 已手動登錄 demo01、demo02、demo03 時

若同一 IP 和連接埠已由手動登錄的設備使用，且 CA 路徑缺失或不同，程式會列出別名、連接埠、新舊 CA 路徑，再顯示以下提示。

```text
Type yes to save this batch, or press Enter to cancel:
```

- 核對清單後輸入小寫 `yes` 並按 Enter，一次確認整批。原有別名和憑證關聯會保留，CA 變更時會清除舊清冊快取。
- 直接按 Enter 或輸入其他文字會取消整批，結束碼為 12，不會新增或更新設備。非互動環境需要確認時也會取消。
- 結果中的 `added`、`updated`、`unchanged` 分別代表新增、更新 CA 和未變更。重複儲存相同清單不會新增重複設備。手動登錄的設備仍維持手動管理，日後 CA 路徑變動會再次要求確認。

若第一台原本叫 `demo01`，可直接測試：

```powershell
.\bmcmgr.cmd device ping demo01
.\bmcmgr.cmd -d demo01 system info
.\bmcmgr.cmd -d demo01 sensor list
```

### 3. 查詢系統、BMC 和感測器

```powershell
$Device = 'bmc01'  # 請換成 device list 中的實際別名，例如 demo01
.\bmcmgr.cmd device ping $Device
.\bmcmgr.cmd -d $Device system info
.\bmcmgr.cmd -d $Device system cpu
.\bmcmgr.cmd -d $Device system memory
.\bmcmgr.cmd -d $Device system pcie
.\bmcmgr.cmd -d $Device bmc info
.\bmcmgr.cmd -d $Device sensor list
.\bmcmgr.cmd -d $Device sensor temperature
.\bmcmgr.cmd -d $Device sensor fan
.\bmcmgr.cmd -d $Device sensor threshold
```

範例設備有兩顆 CPU、八條 64 GiB DIMM 和兩個風扇。CPU1 為 45 °C，電壓軌的 12100 mV 會顯示成 12.1 V。數值是固定測試資料。

### 4. 更新及匯出清冊

```powershell
.\bmcmgr.cmd -d $Device inventory refresh
.\bmcmgr.cmd -d $Device inventory list
.\bmcmgr.cmd -d $Device inventory export | Set-Content -Encoding UTF8 ".\$Device-inventory.json"
```

匯出命令輸出 JSON，範例中的 Set-Content 會覆寫同名檔案。以別名匿名查詢時清冊快取保留五分鐘。感測器讀數每次重新查詢。

### 5. 停止與重啟

在視窗 A 輸入 `q` 再按 Enter，或按 Ctrl+C。**固定埠不會固定 CA**。下次使用相同起始埠重啟後，請完整重做步驟 2。相同端點會沿用自動分配的別名並更新 CA 路徑，不必刪掉再新增。

## 模擬器能做什麼？

BMC 是伺服器上的基板管理控制器，管理工具可以透過 Redfish API 查詢設備資訊。這個模擬器在你的電腦上提供部分 Redfish API，讓你不用連接實體伺服器，就能用 `bmcmgr` 練習探索設備、驗證 HTTPS 連線及管理本機設備清單。

## 工作原理

1. **啟動服務**。在視窗 A 執行 `simulator/redfish.py` 後，每台模擬設備都只接受來自本機的連線。它們共用 `127.0.0.1`，由作業系統分配不同的連接埠（`$BmcPort`）。
2. **驗證連線**。模擬器為每台設備產生臨時憑證。在視窗 B 執行 `bmcmgr` 時，透過 `--ca-file "$CA"` 指定該設備的 CA 憑證檔案，讓 CLI 驗證伺服器憑證，再讀取模擬器回傳的測試資料。
3. **探索設備**。單台或多台都會產生 `instances.json`。`discover --simulator` 只查詢清單中的本機端點，加入 `--save` 才會寫入資料庫。

### `instances.json` 裡有哪些資料？

`instances.json` 是本次啟動的設備清單，由模擬器自動建立。每筆資料代表一台設備。以下是兩台設備的範例，實際路徑和連接埠以視窗 A 的輸出為準。

```json
[
  { "host": "127.0.0.1", "port": 62235, "ca": "C:\\Temp\\tmpA\\ca.pem" },
  { "host": "127.0.0.1", "port": 62237, "ca": "C:\\Temp\\tmpB\\ca.pem" }
]
```

| 欄位 | 用途 | 對應的 CLI 參數 |
| --- | --- | --- |
| `host` | 模擬設備的本機 IP 位址 | `-H` |
| `port` | 該設備的 HTTPS 連接埠 | `--port` |
| `ca` | 簽發該設備伺服器憑證的憑證授權單位（CA）的憑證檔案路徑 | `--ca-file` |

JSON 用 `\\` 表示一個反斜線。PowerShell 的 `ConvertFrom-Json` 會自動還原路徑，例如第一筆的 `ca` 會讀成 `C:\Temp\tmpA\ca.pem`。

### `--ca-file` 要指定哪個檔案？

探索多台設備時，將 **`instances.json` 的路徑** 傳給 `discover --simulator`，CLI 會自行讀取每筆資料的 `ca`。直接查詢一台設備時，將 **該設備的 `ca.pem` 路徑** 傳給 `--ca-file`，讓 CLI 在建立 HTTPS 連線時驗證伺服器憑證。

每台模擬設備都有自己的臨時 CA。以上例來說，連接埠 `62235` 必須搭配 `tmpA` 下的 `ca.pem`。若誤用 `tmpB` 下的同名檔案，憑證驗證就會失敗。請從同一筆資料取得 `$BmcPort` 和 `$CA`，再執行下列指令。

```powershell
.\bmcmgr.cmd -H 127.0.0.1 --port $BmcPort --ca-file "$CA" redfish root
```

## 常見使用情境

| 想完成的任務 | 操作方式 |
| --- | --- |
| 確認 CLI 能透過 HTTPS 讀取設備資訊 | 啟動一台模擬器，執行 `redfish root`，查看回傳的 `RedfishVersion`。 |
| 確認兩台設備都能連線 | 用 `--count 2` 啟動兩台模擬器，執行 `discover --simulator`，確認兩個連接埠都顯示 `online`。 |
| 練習用別名管理設備 | 用 `device add` 將設備存入本機資料庫，再用 `device ping` 測試連線。 |

正常停止模擬器後，臨時憑證和清單會刪除，已註冊的本機設備記錄會保留。重新啟動後，請重新取得連接埠和 CA 憑證路徑，並更新已儲存的連接埠。

## Windows PowerShell 逐步操作

### 如何停止模擬器

在啟動模擬器的視窗輸入 `q` 再按 Enter，或按 Ctrl+C。看到 `Simulator stopped.` 代表所有實例已結束並清理臨時檔案。若視窗正在選取文字，先按 Esc。舊程序不會自動載入修正，須先結束再重新啟動。

### 1. 在兩個 PowerShell 視窗進入專案根目錄

以下為本機路徑，其他電腦請換成實際位置。

```powershell
Set-Location "C:\Users\Mark\Documents\ChatGPT\new project\bmc-manager-cli"
python --version
.\bmcmgr.cmd --version
.\bmcmgr.cmd diag dependencies
```

需要 Python 3、Git for Windows 的 Bash 和 OpenSSL，以及 curl 和 jq。確認 bash、curl、jq 顯示 available。缺少 jq 時參閱 [README](../README.md)。

### 2. 視窗 A 啟動模擬器

```powershell
python simulator/redfish.py
```

保持視窗開啟。複製輸出中從 `-H 127.0.0.1` 到 `redfish root` 的整行。每次重啟都要重新複製，連接埠和測試憑證路徑會改變。

### 3. 視窗 B 查詢服務

在下列提示出現後貼上剛才複製的整行，按 Enter。這段程式只擷取連接埠與 CA 檔案路徑。

```powershell
$line = Read-Host '貼上視窗 A 的整行參數'
if ($line -notmatch '^-H 127\.0\.0\.1 --port (\d+) --ca-file "([^"]+)" redfish root$') {
    throw '參數格式不符，請重新複製'
}
$BmcPort = $Matches[1]
$CA = $Matches[2]
$BMC = @('-H', '127.0.0.1', '--port', $BmcPort, '--ca-file', $CA)
.\bmcmgr.cmd @BMC redfish root
.\bmcmgr.cmd @BMC diag redfish
$LASTEXITCODE
```

預期看到 RedfishVersion 1.16.0、Status ok，結束碼為 0。要檢視完整 JSON 可執行下列命令。

```powershell
.\bmcmgr.cmd @BMC redfish root -o json | ConvertFrom-Json | ConvertTo-Json -Depth 10
```

### 4. 視窗 B 確認錯誤處理

```powershell
.\bmcmgr.cmd -H 127.0.0.1 --port $BmcPort redfish root
$LASTEXITCODE  # 10，未提供測試 CA
.\bmcmgr.cmd @BMC redfish get /redfish/v1/Item
$LASTEXITCODE  # 4，未登入
.\bmcmgr.cmd @BMC redfish get /redfish/v1/../test
$LASTEXITCODE  # 2，拒絕不合法路徑
```

### 5. 執行自動測試並關閉服務

```powershell
python tests/redfish.py
```

預期顯示 `Redfish HTTPS tests passed`。自動測試自行啟動獨立服務，使用隨機帳密測試登入與登出。手動模式不顯示密碼。回視窗 A 按 Ctrl+C 停止服務並清理暫存憑證。

## Phase 4 多台模擬器與設備管理

在視窗 A 執行以下命令，保持視窗開啟。

```powershell
python simulator/redfish.py --count 2
```

### 在視窗 B 使用 instances.json 探索設備

即使只啟動一台模擬器，視窗 A 會印出以 `discover --simulator` 開頭的命令參數。在視窗 B 輸入 `.\bmcmgr.cmd `，再貼上該行完整參數。

也可以用 PowerShell 的 `$env:TEMP` 代表 Windows 暫存資料夾。例如，若視窗 A 顯示的路徑是 `C:\Users\Mark\AppData\Local\Temp\tmp_89egkio\instances.json`，可執行以下命令：

```powershell
.\bmcmgr.cmd discover --simulator "$env:TEMP\tmp_89egkio\instances.json"
```

**每次啟動都要把 `tmp_89egkio` 換成本次顯示的資料夾名稱。** 保留雙引號，讓 PowerShell 展開環境變數。若找不到檔案，請確認視窗 A 仍在執行，並用以下命令檢查路徑：

```powershell
Test-Path "$env:TEMP\tmp_89egkio\instances.json"
```

若回傳 `False`，請重新複製視窗 A 的路徑。模擬器正常關閉後會刪除這份清單。

### 自動選取最新的 instances.json

在視窗 B 執行以下命令，依最後修改時間選取最新的清單，省去手動替換暫存路徑的步驟。

```powershell
$file = Get-ChildItem "$env:TEMP\tmp*\instances.json" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $file) {
    throw '找不到 instances.json，請先在視窗 A 執行 python simulator/redfish.py --count 2 並保持執行。'
}
.\bmcmgr.cmd discover --simulator "$($file.FullName)"
```

若同時執行多組模擬器，最新的清單可能屬於其他組。可先輸入 `$file.FullName` 核對視窗 A 顯示的路徑，或用上方的手動方式指定清單。

探索成功時應看到每台模擬器的連接埠及 `online` 狀態。若已使用 `--save`，可跳過下列手動註冊步驟。

### 從清單取得 `$BmcPort` 和 `$CA`

在視窗 B 確認 `$file.FullName` 與視窗 A 顯示的路徑一致，再執行下列指令。若先前手動輸入探索命令，請先執行上一節的程式碼設定 `$file`。

```powershell
$Instances = Get-Content -LiteralPath $file.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
$index = 0
$BmcPort = $Instances[$index].port
$CA = $Instances[$index].ca
.\bmcmgr.cmd -H 127.0.0.1 --port $BmcPort --ca-file "$CA" redfish root
```

`$index = 0` 選取第一台設備。要測試第二台，將它改成 `$index = 1` 並重新執行整段指令。這樣連接埠（`$BmcPort`）和 CA 憑證路徑（`$CA`）就會來自同一台設備。模擬器重啟後，請從上一節重新選取清單，再執行本節指令。

### 註冊設備並測試連線

沿用上一節設定的 `$BmcPort` 和 `$CA`，也可以依本頁步驟 3 手動設定。以下命令會在本機資料庫建立示範設備。先確認 `demo01` 尚未使用，依提示輸入 add 或 edit。

```powershell
.\bmcmgr.cmd device list
.\bmcmgr.cmd device add demo01 -H 127.0.0.1 --port $BmcPort --dry-run
.\bmcmgr.cmd device add demo01 -H 127.0.0.1 --port $BmcPort
.\bmcmgr.cmd device info demo01
.\bmcmgr.cmd device ping demo01 --ca-file $CA
.\bmcmgr.cmd -d demo01 --ca-file $CA redfish root
.\bmcmgr.cmd device export
```

模擬器重啟後，重新取得連接埠和 CA，再用 `.\bmcmgr.cmd device edit demo01 --port $BmcPort` 更新。測試完只移除自己新增的示範記錄，執行 `.\bmcmgr.cmd device remove demo01` 後輸入 remove。最後在視窗 A 按 Ctrl+C。

## 後續設計規劃

目標：從 Phase 1 起建立可重現本機測試後端，逐步擴充 Redfish fixture 與狀態，避免對真實 BMC 做未批准的測試。Simulator 實作語言未定，V12 評估既有 DMTF Redfish Mockup Server 加狀態/錯誤擴充，或獨立小型測試服務（不限制 Bash 核心語言）。

## 1. 執行模型
預設 loopback 127.0.0.1，獨立 ephemeral port、fixture config、測試 CA；只有明確批准才綁對外介面或啟用 SSDP multicast。每個 instance 有獨立狀態、模擬帳號/密碼（測試專用，勿作正式預設）、UUID、session、event log、task queue。測試前種固定 seed，測試結束重設並清理程序。模擬器不執行真實主機電源、Flash、OS 或存儲修改。

## 2. 功能與場景
| 階段 | Fixture/Behavior |
|---|---|
| 基礎 | Service root、Systems、Managers、Chassis、鏈結、分頁、Basic/Session、測試 TLS |
| 核心 | CPU/Memory/PCIe/Storage inventory、Sensor、Health、Power state、Event Log |
| 進階 | AccountService、Network、BIOS Pending/Boot、Virtual Media、UpdateService、TaskService |
| 擴充 | SSDP、EventService、OEM、multi-instance、error injection、timeouts |

| Profile | 用途 |
|---|---|
| normal | 合法支援資源及成功回應 |
| warning | 溫度/Storage warning |
| critical | 健康警告及嚴重事件 |
| timeout | 可控 delay、連線/請求逾時 |
| auth_error | 401/403、session expire |
| unsupported | 缺 resource/action/property |
| conflict | 412 ETag、409 conflict、異常 nextLink |
| async | 202 TaskMonitor、進度、失敗、斷線未知 |
| hostile_fixture | 越界 Location、惡意 JSON/URI、注入及遮蔽 sentinel |

## 3. 狀態契約
Power on/off/restart 僅更新模擬 state；log clear、user add/role、media insert、BIOS set 更新虛擬物件。Firmware 更新接受安全的測試假檔、模擬校驗/拒絕/狀態，絕不寫入真實固件。Task 模擬固定進度與可控完成/失敗；202 回 TaskMonitor，狀態可查。Login 限制測試帳號、生成 ephemeral token、支援 logout 與 timeout；測試 HTTPS 使用本地生成 CA 並向 CLI 明確提供，禁止把 --insecure 當成正常測試捷徑。

## 4. 測試控制
控制面僅本機測試程序可用，與被測 Redfish API 隔離。配置可指定 profile、seed、port、response latency、HTTP status/次數、feature switches。保留 request count/method/URI（secret 欄位遮蔽），供 dry-run 零修改、重試次數、登出等 assertions。Bats fixture scripts 啟動/關閉，timeout trap 清理失敗程序。CI 不需真實設備或外網。

## 5. 外部相容性驗證
DMTF Redfish Mockup/Service Validator 及 OpenBMC QEMU 受控環境補充模擬測試；不將模擬器成功推論為各廠牌實機支援。記錄 OpenBMC machine/image/commit 與 Redfish 版本；不得對未知 BMC 進行電源、帳號、韌體等變更。
