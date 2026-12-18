@echo off
setlocal
echo Installing / Updating NetWidget prerequisites for Windows 11...
set "PY_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
set "PYW_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\pythonw.exe"
if not exist "%PY_EXE%" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
if not exist "%PYW_EXE%" set "PYW_EXE=%LOCALAPPDATA%\Programs\Python\Python314\pythonw.exe"
if not exist "%PY_EXE%" (
    where python >nul 2>&1
    if errorlevel 1 (
        echo Python not found. Install Python 3.14 first.
        pause
        exit /b 1
    )
    for /f "delims=" %%P in ('where python') do (
        set "PY_EXE=%%P"
        goto :found_py
    )
)
:found_py
"%PY_EXE%" -m pip install --upgrade pip psutil
taskkill /F /IM pythonw.exe >nul 2>&1
mkdir "%LOCALAPPDATA%\NetWidget" >nul 2>&1
copy /Y "%~dp0netwidget_win.py" "%LOCALAPPDATA%\NetWidget\netwidget_win.py" >nul
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%STARTUP_DIR%\NetWidget.lnk'); $s.TargetPath='%PYW_EXE%'; $s.Arguments='"%LOCALAPPDATA%\NetWidget\netwidget_win.py"'; $s.WorkingDirectory='%LOCALAPPDATA%\NetWidget'; $s.Save()"
start "" "%PYW_EXE%" "%LOCALAPPDATA%\NetWidget\netwidget_win.py"
echo NetWidget v1.4.0 installed/updated, Startup shortcut refreshed, and launched.
pause
