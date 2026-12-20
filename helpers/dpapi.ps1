param([string]$Action, [string]$Id)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$utf8 = [Text.UTF8Encoding]::new($false, $true)
$scope = [Security.Cryptography.DataProtectionScope]::CurrentUser
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User

function Assert-PrivatePath([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Link' }
    $acl = Get-Acl -LiteralPath $Path
    if ($acl.GetOwner([Security.Principal.SecurityIdentifier]) -ne $sid) { throw 'Owner' }
    $rules = $acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
    if (!$rules.Count) { throw 'ACL' }
    foreach ($rule in $rules) {
        if ($rule.IdentityReference -ne $sid -or $rule.AccessControlType -ne 'Allow') { throw 'ACL' }
    }
}

function Invoke-LocalStore([string]$Directory, [string]$Op, [string]$Key, [IO.TextReader]$Reader) {
    if ($Key -cnotmatch '\A[a-z0-9][a-z0-9_-]{0,63}\z') { throw 'ID' }
    $existing = Test-Path -LiteralPath $Directory
    if ($existing) { Assert-PrivatePath $Directory }
    if ($Op -eq 'status') { return }
    if ($Op -eq 'list') {
        if ($existing) {
            Get-ChildItem -LiteralPath $Directory -File -Filter 'id-*.bin' | ForEach-Object {
                Assert-PrivatePath $_.FullName
                if ($_.BaseName -cnotmatch '\Aid-([a-z0-9][a-z0-9_-]{0,63})\z') { throw 'ID' }
                $Matches[1]
            }
        }
        return
    }
    $file = Join-Path $Directory "id-$Key.bin"
    $found = Test-Path -LiteralPath $file
    if ($found) { Assert-PrivatePath $file }
    if ($found -eq ($Op -in 'add','check-add')) { throw 'Conflict' }
    if ($Op -in 'check-add','check-edit','check-delete') { return }
    $entropy = $utf8.GetBytes("bmcmgr/v1/$Key")
    if ($Op -eq 'delete') {
        [IO.File]::Delete($file)
        return
    }
    if ($Op -eq 'test') {
        $plain = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($file),$entropy,$scope)
        try {
            $record = ConvertFrom-Json -InputObject ($utf8.GetString($plain))
            if (!$record.user -or !$record.password) { throw 'Record' }
        } finally { [Array]::Clear($plain,0,$plain.Length) }
        return
    }
    if ($Op -notin 'add','edit') { throw 'Operation' }
    if (!$Reader) { $reader = [IO.StreamReader]::new([Console]::OpenStandardInput(),$utf8,$false) }
    $user = $reader.ReadLine()
    $password = $reader.ReadLine()
    if (!$user -or !$password -or $null -ne $reader.ReadLine() -or
        ($utf8.GetByteCount($user) + $utf8.GetByteCount($password)) -gt 16382) { throw 'Input' }
    $plain = $utf8.GetBytes((ConvertTo-Json -Compress -InputObject @{user=$user;password=$password}))
    try {
        $cipher = [Security.Cryptography.ProtectedData]::Protect($plain,$entropy,$scope)
    } finally { [Array]::Clear($plain,0,$plain.Length) }
    if (!$existing) {
        $acl = [Security.AccessControl.DirectorySecurity]::new()
        $acl.SetAccessRuleProtection($true,$false)
        $acl.SetOwner($sid)
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            $sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow'))
        $null = [IO.Directory]::CreateDirectory($Directory,$acl)
    }
    Assert-PrivatePath $Directory
    $temp = Join-Path $Directory ([IO.Path]::GetRandomFileName())
    try {
        $stream = [IO.File]::Open($temp,'CreateNew','Write','None')
        try { $stream.Write($cipher,0,$cipher.Length) } finally { $stream.Dispose() }
        Assert-PrivatePath $temp
        if ($found) { [IO.File]::Replace($temp,$file,[System.Management.Automation.Language.NullString]::Value) }
        else { [IO.File]::Move($temp,$file) }
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    try {
        $base = [Environment]::GetFolderPath('LocalApplicationData')
        if (!$base) { throw 'Profile' }
        Invoke-LocalStore (Join-Path $base 'bmcmgr-credentials') $Action $Id
    } catch { exit 9 }
}
