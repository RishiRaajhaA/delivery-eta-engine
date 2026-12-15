param([switch]$UseExistingDatabase)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path .venv/Scripts/python.exe)) {
    py -3.10 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 environment creation failed' }
}
& .venv/Scripts/python.exe -m pip install --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
if (!(Test-Path .env)) {
    $localPassword = [guid]::NewGuid().ToString('N')
    $config = Get-Content .env.example -Raw
    $config = $config.Replace('POSTGRES_PASSWORD=', "POSTGRES_PASSWORD=$localPassword")
    [IO.File]::WriteAllText((Join-Path (Get-Location) '.env'), $config)
}
if (!$UseExistingDatabase) {
    docker compose -p valuehealth-final up -d postgres
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL startup failed' }
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        docker compose -p valuehealth-final exec -T postgres pg_isready -U eta -d delivery_eta_project_final | Out-Null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (!$ready) { throw 'PostgreSQL readiness timed out' }
}
& .venv/Scripts/python.exe -m scripts.run_project
if ($LASTEXITCODE -ne 0) { throw 'Integrated verification failed' }
