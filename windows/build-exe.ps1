$ErrorActionPreference = "Stop"
$py = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
if (-not (Test-Path $py)) {
    $py = (Get-Command python -ErrorAction SilentlyContinue).Source
}
& $py -m pip install --upgrade pyinstaller psutil
& $py -m PyInstaller --noconfirm --onefile --windowed --name NetWidget (Join-Path $PSScriptRoot "netwidget_win.py")
New-Item -ItemType Directory -Force -Path "$env:LOCALAPPDATA\NetWidget" | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot "dist\NetWidget.exe") -Destination "$env:LOCALAPPDATA\NetWidget\NetWidget.exe" -Force
Write-Host "Built and installed $env:LOCALAPPDATA\NetWidget\NetWidget.exe"
