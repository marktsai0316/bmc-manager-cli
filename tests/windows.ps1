$ErrorActionPreference = 'Stop'
$launcher = Join-Path (Split-Path -Parent $PSScriptRoot) 'bmcmgr.cmd'
$expected = Get-Content (Join-Path $PSScriptRoot '../VERSION')
$version = & $launcher --version
if ($LASTEXITCODE -ne 0 -or $version -ne $expected) { throw 'Version mismatch' }
$providers = & $launcher credential provider list -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $providers.results[0].data.provider -ne 'dpapi') { throw 'DPAPI routing' }
$result = & $launcher --portable config list -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $result.results[0].data.mode -ne 'portable') { throw 'Invalid JSON result' }
Push-Location (Split-Path -Parent $launcher)
try {
    foreach ($item in @(
        @{ argv = '--help'; code = 0 }
        @{ argv = '--version ""'; code = 2 }
        @{ argv = 'config get "a&b"'; code = 2 }
        @{ argv = 'firmware info'; code = 6 }
        @{ argv = 'health'; code = 2 }
    )) {
        & "$env:SystemRoot\System32\cmd.exe" /d /c ('.\bmcmgr.cmd ' + $item.argv + ' >nul 2>&1')
        if ($LASTEXITCODE -ne $item.code) { throw "Unexpected exit code for $($item.argv)" }
    }
} finally {
    Pop-Location
}
Write-Output 'Windows launcher checks passed'
