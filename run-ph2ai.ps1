# Starts Ph2AI API on 127.0.0.1:8080 with env from C:\sites\Ph2AI\.env
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$envFile = Join-Path $Root '.env'
if (-not (Test-Path $envFile)) {
    throw "Missing $envFile"
}

Get-Content $envFile | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith('#')) { return }
    $idx = $line.IndexOf('=')
    if ($idx -lt 1) { return }
    $name = $line.Substring(0, $idx).Trim()
    $value = $line.Substring($idx + 1)
    [System.Environment]::SetEnvironmentVariable($name, $value, 'Process')
}

$adc = Join-Path $Root 'config\application_default_credentials.json'
if (Test-Path $adc) {
    $env:GOOGLE_APPLICATION_CREDENTIALS = $adc
}

$python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw "Missing venv python at $python"
}

& $python -m uvicorn motabhai.server:app `
    --host 127.0.0.1 `
    --port 8080 `
    --workers 1 `
    --no-access-log `
    --ws-max-size 150000
