# Add auth settings to an existing local .env without changing database passwords.
$ErrorActionPreference = 'Stop'
$repoPath = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repoPath '.env'
if (-not (Test-Path -LiteralPath $envPath)) {
    & (Join-Path $PSScriptRoot 'setup-env.ps1')
    return
}
$envContent = [IO.File]::ReadAllText($envPath)
$settings = [ordered]@{
    AUTH_PORT = '8081'
    AUTH_ISSUER = 'http://localhost:8081'
    AUTH_BOOTSTRAP_ADMIN_EMAIL = 'admin@olivesmart.local'
}
foreach ($name in $settings.Keys) {
    if ($envContent -notmatch "(?m)^$name=") { $envContent += "`n$name=$($settings[$name])" }
}
if ($envContent -notmatch '(?m)^AUTH_BOOTSTRAP_ADMIN_PASSWORD=') {
    $secretBytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($secretBytes) } finally { $rng.Dispose() }
    $passwordValue = [BitConverter]::ToString($secretBytes).Replace('-', '').ToLowerInvariant()
    $envContent += "`nAUTH_BOOTSTRAP_ADMIN_PASSWORD=$passwordValue`n"
}
[IO.File]::WriteAllText($envPath, $envContent, (New-Object Text.UTF8Encoding $false))
Write-Output 'Local auth settings ready. Existing database credentials were preserved.'
