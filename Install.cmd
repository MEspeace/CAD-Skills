@echo off
setlocal
set "CAD_SETUP_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not "%~1"=="" goto explicit
if exist "%~dp0offline\packages.json" goto offline
"%CAD_SETUP_POWERSHELL%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install.ps1"
goto result
:offline
"%CAD_SETUP_POWERSHELL%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install.ps1" -PortablePython -Offline -Wheelhouse "%~dp0offline"
goto result
:explicit
"%CAD_SETUP_POWERSHELL%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install.ps1" %*
exit /b %errorlevel%
:result
set "rc=%errorlevel%"
if not "%rc%"=="3" goto done
echo.
echo Existing skills found. Back them up and install this version for both clients?
"%SystemRoot%\System32\choice.exe" /C YN /N /M "[Y] Back up and install   [N] Cancel "
if errorlevel 2 goto done
if not errorlevel 1 goto done
if exist "%~dp0offline\packages.json" goto migrateoffline
"%CAD_SETUP_POWERSHELL%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install.ps1" -Migrate
set "rc=%errorlevel%"
goto done
:migrateoffline
"%CAD_SETUP_POWERSHELL%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install.ps1" -Migrate -PortablePython -Offline -Wheelhouse "%~dp0offline"
set "rc=%errorlevel%"
:done
pause
exit /b %rc%
