# 跨平台打包與部署

狀態：發行設計，未完成 runtime、套件、安裝腳本或 Release。

## 1. 交付矩陣
| Package | 優先 | 內容 |
|---|---|---|
| bmcmgr-windows-x64.zip | P0 | Windows 10/11 x64 Portable |
| bmcmgr-linux-x64.tar.gz | P0 | Native Bash + 安裝/相依檢查 |
| bmcmgr-linux-arm64.tar.gz | P0 | ARM64 Native Bash |
| bmcmgr-source.tar.gz | P0 | Source、docs、tests、fixture |
| Docker image / offline image tar | P1 | 非 root 預設、外部引入 secrets |
| deb / rpm | P1 | OS package |
| MSI / macOS | P2 | 經驗證後另行發布 |

## 2. Windows ZIP 目錄
```text
bmcmgr-windows-x64/
├── bmcmgr.cmd
├── bmcmgr.ps1
├── bin/bmcmgr
├── runtime/bin/          # bash.exe、curl.exe、jq.exe、sqlite3.exe、必要 DLL/coreutils
├── lib/
├── helpers/windows/
├── plugins/
├── configs/
├── licenses/
├── README.md
├── VERSION
└── dependency-lock.json
```
Launchers 固定可信任 install root 與 runtime（不依目前工作目錄）；安全轉送 argv、避免 shell 解譯與 PATH hijack，還原 MSYS2 路徑差異、保留 exit code。CMD 與 PowerShell 分開驗證特殊字元及空參數；禁止秘密參數。檔案資料位置預設 %LOCALAPPDATA%，Portable Mode 明確選擇。

Portable MSYS2 只打包核准的必要工具與完整 DLL closure、CA bundle、locale 及授權材料；不得假設單一 bash.exe 即可執行。DPAPI helper 須以系統能力或受審核 helper 執行；不能降低 ACL 或 Execution Policy 來規避問題。Windows 免預裝 MSYS2/WSL/Git Bash/Python/額外 .NET Runtime 是交付目標，待 V01/V05。Nmap/IPMI/socat 需獨立確認 Windows binary/driver/授權；無法安全部署則對相關功能標 Unsupported 或改用經驗證的 adapter。

## 3. Linux
Native Bash 5.x，系統基本 tools 由發行版套件或可核准離線套件安裝，並提供依賴與最低版本清單。系統安裝預計：
```text
/usr/local/bin/bmcmgr
/usr/local/lib/bmcmgr/
/usr/local/share/bmcmgr/
/etc/bmcmgr/
```
User install 可用 ~/.local/bin、~/.local/lib/bmcmgr；Portable 模式從解壓路徑執行。安裝或移除須明列影響路徑，預設保留 user DB/Vault；不無條件 sudo，不覆寫未知檔案。Docker 非 root、/data volume、管理網路 scope；SSDP 可能依容器網路限制，README 明載經驗證設定。

## 4. 依賴
| 工具 | 必要程度 | 功能 |
|---|---|---|
| Bash 5.x | 核心 | script runtime |
| curl、jq、sqlite3、Coreutils、CA Certificates | 核心 | transport、JSON、DB、工具與 TLS |
| age 或批准的等效工具 | 啟用 Vault 所需 | 加密，V07 決定 |
| OS Secret Service client / Windows helper | 對應 provider 所需 | local credential |
| ssh、ipmitool | 協定選配 | SSH、IPMI |
| socat、nmap 或經驗證 helper | 探索選配 | SSDP、range scan |
| yq/XML serializer、dialog | 格式/TUI 選配 | YAML/XML/TUI |
| bats、ShellCheck、shfmt、kcov | 開發/CI | 測試、格式、coverage |
| Syft、Trivy 或核准等效工具 | Release CI | SBOM、CVE |

版本與 hash 不在本設計虛構；於實際構建固定來源、版本、下載 SHA256 及授權。diag dependencies 列核心/選配 availability，缺選配不妨礙 help 或核心命令。

## 5. Release pipeline
1. 取得已批准 source/tag、固定依賴與建置腳本。
2. 組裝 Windows/Linux/ARM64；清單及檔案 hash；測試新 OS、路徑、offline clean install/portable。
3. 生成 SPDX 與 CycloneDX SBOM，包含 Runtime 所有二進位、版本及授權。
4. 以定期更新且可核對日期的 CVE DB 掃描；高嚴重度問題不默默略過，記錄修補/經批准例外；offline 掃描須標 DB 日期。
5. 產生 SHA256SUMS、release signature（簽章工具/金鑰管理待確認）、license notice、測試矩陣、CHANGELOG；驗證簽章和校驗碼。
6. 預設不自動更新；可選 version check/self-update 須另行批准及安全設計。

再散布需審查 Bash、MSYS2 runtime、coreutils、curl 等個別 package 及依賴的授權/源碼提供義務；MIT 不覆蓋第三方。Release 未通過 V14 前不宣稱可合法任意分發。
