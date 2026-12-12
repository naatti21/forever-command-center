@echo off
setlocal
if defined FCC_PYTHON goto use_python
for /f "delims=" %%P in ('powershell.exe -NoProfile -Command "foreach ($package in (Get-AppxPackage -Name 'OpenAI.CodexPrimaryRuntime.*')) { $python = Join-Path $package.InstallLocation 'dependencies\python\python.exe'; if (Test-Path -LiteralPath $python -PathType Leaf) { $python; break } }" 2^>nul') do set "FCC_PYTHON=%%P"
if defined FCC_PYTHON goto use_python
for /f "delims=" %%P in ('where.exe python.exe 2^>nul') do (
    if /i not "%%P"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" (
        "%%P" -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
        if not errorlevel 1 (
            set "FCC_PYTHON=%%P"
            goto use_python
        )
    )
)
echo FCC: Python 3.10+ not found.
pause
exit /b 1

:use_python
"%FCC_PYTHON%" "%~dp0FCC-Launcher.py" %*
exit /b %ERRORLEVEL%
