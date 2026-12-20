# BMC Discovery 設計

## 在 PowerShell 儲存模擬設備

確認 `$file` 指向這次啟動的 `instances.json`，再執行下列兩行。`--save` 後面不要加反斜線，否則會收到 `Invalid arguments`。

```powershell
.\bmcmgr.cmd discover --simulator "$($file.FullName)" --save
.\bmcmgr.cmd device list
```

自 0.5.0-dev.1 起支援 `discover --simulator FILE --save`。只將 HTTPS 驗證成功的回環端點寫入 SQLite。按連接埠順序分配第一個未使用的 bmcNN 別名。同埠自動註冊設備可更新 CA 路徑。手動登錄的同端點設備在 CA 路徑變動時需互動確認，保留原別名。取消時整批回滾。未指定 `--save` 時只顯示結果。

若只想檢查端點，可用 `discover --simulator FILE`，僅接受本機模擬器建立的清單，最多 32 筆 127.0.0.1 端點。依連接埠去重後逐一驗證 HTTPS Redfish 版本，不登入、不自動儲存。參閱 [實測步驟](SIMULATOR.md)。以下 SSDP、Range 和 CIDR 等為未實作的設計。

## 1. 範圍與方法
僅搜尋使用者明確指定或確認的管理網段/介面；無 scope 不自動掃描全部網路。拒絕超過配置上限、外部或不授權範圍，禁止猜測密碼、爆破或自動認證。
| 優先 | 方法 | 實作概念 |
|---|---|---|
| P0 | SSDP | Redfish M-SEARCH、合法回覆候選 |
| P0 | IP Range/CIDR | 明確範圍、bounded TCP/HTTPS probe |
| P0 | Redfish probe | Service root 結構與 TLS 信任狀態 |
| P0 | Manual | 直接註冊，後續驗證 |
| P1 | IPMI RMCP | 依工具支援探測、不登入猜密碼 |
| P1 | mDNS、IPv6、ARP | 只在授權介面及平台可行時 |
| P2 | OEM | 經可信插件提供映射 |

DMTF DSP0266 說明 Redfish SSDP 為可選能力，搜尋目標 `urn:dmtf-org:service:redfish-rest:1`；使用 UDP 1900，實際 BMC 可能未開啟。規格來源：<https://www.dmtf.org/standards/redfish>。Windows/WSL2 多介面、Multicast 與 Firewall 需測試。不自動更改 Firewall。

## 2. 工作流程
1. 取得平台 NIC 清單，按 --interface/--subnet/--range 驗證 scope，明確見到搜尋範圍。
2. 選 SSDP、Range/CIDR 或明確 IPMI 探測；Discovery 建議預設 8 worker，可指定至 64（實測與 rate limit）；timeout 預設 5 秒。
3. 回應為不可信資料：解析 LOCATION、USN、ST，限制長度，核對 host/port/scheme、授權範圍；禁止指向任意內部管理端點或下載執行內容。
4. 對候選發送無秘密 Redfish service root probe；自簽憑證標記 untrusted，401 標記 candidate/auth required，不聲稱已驗證。正常可辨識服務 root 才標 confirmed。
5. 使用 service UUID（來源可信時）、endpoint、manager metadata 進行候選去重；UUID 碰撞提示使用者，不任意合併。輸出 host、port、protocol、vendor/model（若可得）、status、trust、來源。
6. `--save` 顯示新增/衝突目標，經確認才 transaction 寫 DB；不儲存秘密或自動綁定 credential。

## 3. 命令
```bash
bmcmgr discover --ssdp --interface eth0
bmcmgr discover --subnet 192.168.1.0/24
bmcmgr discover --range 192.168.1.100-200 --parallel 16 --timeout 5
bmcmgr discover --redfish --subnet 192.168.1.0/24 -o json
bmcmgr discover --ssdp --save
```
--range/--subnet 互斥，IPv4 驗證起訖/遮罩；IPv6 不展開巨大網段。建議每次掃描預設最大 1,024 hosts，未經批准不擴大（細部上限待效能實測）。控制速率、取消清理、逾時結果分辨 unknown/offline/untrusted。沒有 socat/nmap 時，列出缺少的功能；不阻礙其餘命令。

## 4. 測試
本地模擬多 BMC、無回應、SSDP 重複/格式錯誤、LOCATION 越界、UUID 衝突、TLS 不信任、IPv4 端點、未授權 scope、極大 CIDR、Ctrl+C、Windows 多 NIC/WSL2 NAT。真實網段須額外授權，不做例行網路掃描。
