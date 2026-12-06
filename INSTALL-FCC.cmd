@echo off
powershell.exe -NoProfile -File "%~dp0tools\windows\Setup-FCC.ps1"
set "FCC_RESULT=%ERRORLEVEL%"
if not "%FCC_RESULT%"=="0" echo Setup stopped. Check the message above before retrying.
pause
exit /b %FCC_RESULT%
