# Pull latest Ph2AI and restart the Windows API service.
$ErrorActionPreference = 'Stop'
$Root = 'C:\sites\Ph2AI'
Set-Location $Root

git fetch origin
git checkout main
git pull origin main

if (Test-Path (Join-Path $Root '.venv\Scripts\python.exe')) {
    & (Join-Path $Root '.venv\Scripts\python.exe') -m pip install -e ".[voice]"
}

$svc = Get-Service -Name 'Ph2AI-API' -ErrorAction SilentlyContinue
if ($null -eq $svc) {
    throw 'Ph2AI-API service not installed'
}

Restart-Service -Name 'Ph2AI-API' -Force
Start-Sleep -Seconds 2
Get-Service -Name 'Ph2AI-API' | Format-Table Name, Status, StartType
try {
    $h = Invoke-WebRequest -Uri 'http://127.0.0.1:8080/health' -UseBasicParsing -TimeoutSec 10
    Write-Host "API health: $($h.StatusCode) $($h.Content)"
} catch {
    Write-Host "API health check failed: $($_.Exception.Message)"
}
