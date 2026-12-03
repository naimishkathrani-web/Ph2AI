# Starts Ph2AI Siebel chat bridge on 127.0.0.1:8088 (used by siebeltraining nginx).
$ErrorActionPreference = 'Stop'
$Root = 'C:\sites\Ph2AI'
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

$env:PORT = '8088'
$python = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw "Missing venv python at $python"
}

& $python (Join-Path $Root 'scripts\run_siebel_chat_server.py')
