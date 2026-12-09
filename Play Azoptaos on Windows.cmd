@echo off
setlocal
set "PACKAGE=%~dp0"
if not exist "%PACKAGE%windows\python\python.exe" (
    echo Extract every file from the Windows launcher ZIP into the full game folder.
    pause
    exit /b 1
)
"%PACKAGE%windows\python\python.exe" -B "%PACKAGE%windows\support\windows.py" "%PACKAGE%."
if errorlevel 1 (
    pause
    exit /b 1
)
exit /b 0
