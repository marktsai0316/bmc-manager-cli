$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/../helpers/dpapi.ps1"
$dir = Join-Path ([IO.Path]::GetTempPath()) ("bmcmgr-" + [guid]::NewGuid())
$path = Join-Path $dir 'id-demo.bin'
function Assert-Rejected([scriptblock]$Check) {
    try { & $Check } catch { return }
    throw 'Expected failure'
}
try {
    foreach ($operation in 'add','edit') {
        $marker = [guid]::NewGuid().ToString()
        $inputReader = [IO.StringReader]::new("user`n$marker`n")
        Invoke-LocalStore $dir $operation demo $inputReader
        Invoke-LocalStore $dir test demo
        Assert-Rejected { Invoke-LocalStore $dir check-add demo }
        if ((Invoke-LocalStore $dir list unused) -ne 'demo') { throw 'List' }
        $bytes = [IO.File]::ReadAllBytes($path)
        if ([Text.Encoding]::ASCII.GetString($bytes).Contains($marker)) { throw 'Plaintext' }
        $data = [Security.Cryptography.ProtectedData]::Unprotect($bytes,$utf8.GetBytes('bmcmgr/v1/demo'),$scope)
        if (($utf8.GetString($data) | ConvertFrom-Json).password -ne $marker) { throw 'Round trip' }
    }
    $bytes[0] = $bytes[0] -bxor 1
    [IO.File]::WriteAllBytes($path,$bytes)
    Assert-Rejected { Invoke-LocalStore $dir test demo }
    Invoke-LocalStore $dir delete demo
    Assert-Rejected { Invoke-LocalStore $dir test demo }
    Assert-Rejected { Invoke-LocalStore ([IO.Path]::GetTempPath()) status unused }
    'DPAPI checks passed'
} finally {
    if ([IO.File]::Exists($path)) { [IO.File]::Delete($path) }
    if ([IO.Directory]::Exists($dir)) { [IO.Directory]::Delete($dir) }
}
