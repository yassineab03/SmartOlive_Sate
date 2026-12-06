# Generate local credentials without printing them or overwriting an existing .env.
$ErrorActionPreference = 'Stop'
$repoPath = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repoPath '.env'
if (Test-Path -LiteralPath $envPath) {
    throw '.env already exists. Keep it and update missing values manually; it was not overwritten.'
}
$envContent = [IO.File]::ReadAllText((Join-Path $repoPath '.env.example'))
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    foreach ($placeholder in @('replace_admin_password', 'replace_auth_password', 'replace_orchard_password', 'replace_analysis_password', 'replace_bootstrap_admin_password')) {
        $secretBytes = New-Object byte[] 32
        $rng.GetBytes($secretBytes)
        $passwordValue = [BitConverter]::ToString($secretBytes).Replace('-', '').ToLowerInvariant()
        $envContent = $envContent.Replace($placeholder, $passwordValue)
    }
} finally {
    $rng.Dispose()
}
[IO.File]::WriteAllText($envPath, $envContent, (New-Object Text.UTF8Encoding $false))
Write-Output 'Created local .env with five random passwords. Credentials were not printed.'
