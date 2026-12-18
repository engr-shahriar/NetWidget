$ErrorActionPreference = "Stop"
Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process -Force
$dest = "$env:LOCALAPPDATA\NetWidget"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot "netwidget_win.py") -Destination (Join-Path $dest "netwidget_win.py") -Force

$pyw = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\pythonw.exe"
if (-not (Test-Path $pyw)) {
    $py = (Get-Command python -ErrorAction SilentlyContinue).Source
    $pyw = if ($py) { Join-Path (Split-Path $py) "pythonw.exe" } else { throw "pythonw.exe not found" }
}
Start-Process -FilePath $pyw -ArgumentList "`"$dest\netwidget_win.py`"" -WorkingDirectory $dest
Write-Host "Updated NetWidget v1.4.1 on Windows 11."
