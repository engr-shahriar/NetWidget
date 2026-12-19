@echo off
setlocal
echo Installing and building NetWidget v1.4.5 EXE for Windows 11...
set "PY_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
if not exist "%PY_EXE%" (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        set "PY_EXE=%%P"
        goto :found_py
    )
)
:found_py
if "%PY_EXE%"=="" (
    echo Python not found. Install Python 3.14 first.
    pause
    exit /b 1
)
"%PY_EXE%" -m pip install --upgrade pip psutil pyinstaller
"%PY_EXE%" -m PyInstaller --noconfirm --onefile --windowed --name NetWidget "%~dp0netwidget_win.py"
if not exist "%~dp0dist\NetWidget.exe" (
    echo PyInstaller failed to build NetWidget.exe.
    pause
    exit /b 1
)
taskkill /F /IM NetWidget.exe >nul 2>&1
taskkill /F /IM pythonw.exe >nul 2>&1
set "DEST=%LOCALAPPDATA%\NetWidget"
mkdir "%DEST%" >nul 2>&1
copy /Y "%~dp0netwidget_win.py" "%DEST%\netwidget_win.py" >nul
copy /Y "%~dp0dist\NetWidget.exe" "%DEST%\NetWidget.exe" >nul
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%STARTUP_DIR%\NetWidget.lnk'); $s.TargetPath='%DEST%\NetWidget.exe'; $s.WorkingDirectory='%DEST%'; $s.Save()"
start "" "%DEST%\NetWidget.exe"
echo NetWidget.exe built, installed, and launched.
pause
