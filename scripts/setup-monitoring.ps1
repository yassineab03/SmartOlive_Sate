# Generate only OliveSmart monitoring secrets; preserve existing values.
$ErrorActionPreference = 'Stop'
$repoPath = Split-Path -Parent $PSScriptRoot
$privatePath = Join-Path $repoPath '.runtime/monitoring'
New-Item -ItemType Directory -Path $privatePath -Force | Out-Null
function Protect-LocalFile([string]$Path) {
    if ($env:OS -eq 'Windows_NT') {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
        & icacls $Path /inheritance:r /grant:r "${identity}:F" 'SYSTEM:F' | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Cannot protect monitoring secret file.' }
    } else {
        & chmod 600 $Path
        if ($LASTEXITCODE -ne 0) { throw 'Cannot protect monitoring secret file.' }
    }
}
function Get-OrCreateSecret([string]$Name) {
    $path = Join-Path $privatePath $Name
    if (-not (Test-Path -LiteralPath $path)) {
        [IO.File]::WriteAllText($path, '')
        Protect-LocalFile $path
        $bytes = New-Object byte[] 32
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        $secret = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
        [IO.File]::WriteAllText($path, $secret, (New-Object Text.UTF8Encoding $false))
    }
    Protect-LocalFile $path
    $value = [IO.File]::ReadAllText($path).Trim()
    if ($value -notmatch '^[a-f0-9]{64}$') { throw 'Invalid existing monitoring secret; it was preserved.' }
    return $value
}
$collectorSecret = Get-OrCreateSecret 'metrics-password.txt'
$grafanaSecret = Get-OrCreateSecret 'grafana-password.txt'
$envPath = Join-Path $privatePath 'collector.env'
if (-not (Test-Path -LiteralPath $envPath)) { [IO.File]::WriteAllText($envPath, '') }
Protect-LocalFile $envPath
[IO.File]::WriteAllText($envPath, "OLIVESMART_METRICS_PASSWORD=$collectorSecret`n", (New-Object Text.UTF8Encoding $false))
Write-Output 'OliveSmart monitoring secrets ready in .runtime/monitoring (ignored by Git). No password was displayed.'
