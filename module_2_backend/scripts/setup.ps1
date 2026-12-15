param([ValidateSet('3.10', '3.11')][string]$PythonVersion = '3.10')
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..\..')
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw "Command failed: $LASTEXITCODE" } }
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    & py "-$PythonVersion" -m venv .venv
    Check-Exit
}
& .\.venv\Scripts\python -c "import sys; assert sys.version_info[:2] in ((3, 10), (3, 11)), 'Use an existing Python 3.10 or 3.11 environment'"
Check-Exit
& .\.venv\Scripts\python -m pip install -r module_2_backend/requirements-lock.txt
Check-Exit
if (-not (Test-Path -LiteralPath '.env')) {
    $bytes = New-Object byte[] 32
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $generator.GetBytes($bytes)
    $generator.Dispose()
    $secret = [Convert]::ToBase64String($bytes)
    $contents = (Get-Content -LiteralPath 'module_2_backend/backend.env.example' -Raw).Replace('POSTGRES_PASSWORD=', "POSTGRES_PASSWORD=$secret")
    [IO.File]::WriteAllText((Join-Path (Get-Location) '.env'), $contents)
}
docker compose up -d --wait
Check-Exit
& .\.venv\Scripts\python -m module_2_backend.database.connection
Check-Exit
& .\.venv\Scripts\python -m module_2_backend.database.apply_indexes
Check-Exit
Write-Output 'Database ready. Set MODEL_MODE=temporary explicitly to test without Member 1 artifacts.'
