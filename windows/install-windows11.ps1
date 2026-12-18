$ErrorActionPreference = "Stop"
Write-Host "Installing NetWidget prerequisites for Windows 11..."

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    } else {
        Write-Error "Python 3 not found and winget is unavailable. Install Python 3.12+ manually."
    }
}

python -m pip install --upgrade pip psutil

$TargetDir = Join-Path $env:LOCALAPPDATA "NetWidget"
New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
Copy-Item (Join-Path $PSScriptRoot "netwidget_win.py") (Join-Path $TargetDir "netwidget_win.py") -Force

$StartupDir = [System.Environment]::GetFolderPath("Startup")
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut((Join-Path $StartupDir "NetWidget.lnk"))
$Shortcut.TargetPath = "pythonw.exe"
$Shortcut.Arguments = "`"$TargetDir\netwidget_win.py`""
$Shortcut.WorkingDirectory = $TargetDir
$Shortcut.Save()

Start-Process -FilePath "pythonw.exe" -ArgumentList "`"$TargetDir\netwidget_win.py`""
Write-Host "NetWidget installed, added to Startup, and launched."
