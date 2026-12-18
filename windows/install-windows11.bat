@echo off
setlocal
echo Installing / Updating NetWidget v1.4.2 for Windows 11...
set "DEST=%LOCALAPPDATA%\NetWidget"
mkdir "%DEST%" >nul 2>&1
copy /Y "%~dp0netwidget_win.py" "%DEST%\netwidget_win.py" >nul
if exist "%~dp0NetWidget.exe" copy /Y "%~dp0NetWidget.exe" "%DEST%\NetWidget.exe" >nul
taskkill /F /IM NetWidget.exe >nul 2>&1
taskkill /F /IM pythonw.exe >nul 2>&1

set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
if exist "%DEST%\NetWidget.exe" (
    powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%STARTUP_DIR%\NetWidget.lnk'); $s.TargetPath='%DEST%\NetWidget.exe'; $s.WorkingDirectory='%DEST%'; $s.Save()"
    start "" "%DEST%\NetWidget.exe"
) else (
    set "PYW_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\pythonw.exe"
    if not exist "%PYW_EXE%" set "PYW_EXE=%LOCALAPPDATA%\Programs\Python\Python314\pythonw.exe"
    powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%STARTUP_DIR%\NetWidget.lnk'); $s.TargetPath='%PYW_EXE%'; $s.Arguments='"%DEST%\netwidget_win.py"'; $s.WorkingDirectory='%DEST%'; $s.Save()"
    start "" "%PYW_EXE%" "%DEST%\netwidget_win.py"
)
echo NetWidget v1.4.2 installed and launched.
pause
