$ErrorActionPreference = "Stop"
Get-Process NetWidget -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
$dest = "$env:LOCALAPPDATA\NetWidget"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot "netwidget_win.py") -Destination (Join-Path $dest "netwidget_win.py") -Force

$exeSrc = Join-Path $PSScriptRoot "dist\NetWidget.exe"
if (-not (Test-Path $exeSrc)) { $exeSrc = Join-Path $PSScriptRoot "NetWidget.exe" }
if (Test-Path $exeSrc) {
    Copy-Item -Path $exeSrc -Destination (Join-Path $dest "NetWidget.exe") -Force
    Start-Process -FilePath (Join-Path $dest "NetWidget.exe") -WorkingDirectory $dest
} else {
    & (Join-Path $PSScriptRoot "build-exe.ps1")
    Start-Process -FilePath (Join-Path $dest "NetWidget.exe") -WorkingDirectory $dest
}
Write-Host "Updated NetWidget v1.4.3 on Windows 11."
