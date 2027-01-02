@echo off
rem Start FCC through FCC-Launcher.py (automatic updates). Usage: FCC-Launch.cmd alt|connected|update|stop [--no-browser]
setlocal
if defined FCC_PYTHON goto use_python
rem The launcher remembers its interpreter here, so the slow search below runs only once.
if exist "%~dp0runtime\python.txt" set /p FCC_PYTHON=<"%~dp0runtime\python.txt"
if defined FCC_PYTHON if exist "%FCC_PYTHON%" goto use_python
set "FCC_PYTHON="
echo FCC: looking for Python, this can take a moment...
for /f "delims=" %%P in ('where.exe py.exe 2^>nul') do (
    if /i not "%%P"=="%LOCALAPPDATA%\Microsoft\WindowsApps\py.exe" (
        "%%P" -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
        if not errorlevel 1 (
            set "FCC_PY=%%P"
            goto use_py
        )
    )
)
for /f "delims=" %%P in ('where.exe python.exe 2^>nul') do (
    if /i not "%%P"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" (
        "%%P" -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
        if not errorlevel 1 (
            set "FCC_PYTHON=%%P"
            goto use_python
        )
    )
)
rem Reuse Codex's preinstalled interpreter when no standalone Python is available.
for /f "delims=" %%P in ('powershell.exe -NoProfile -Command "foreach ($package in (Get-AppxPackage -Name 'OpenAI.CodexPrimaryRuntime.*')) { $python = Join-Path $package.InstallLocation 'dependencies\python\python.exe'; if (Test-Path -LiteralPath $python -PathType Leaf) { $python; break } }" 2^>nul') do set "FCC_PYTHON=%%P"
if defined FCC_PYTHON goto use_python
echo FCC: Python 3.10+ not found. Set FCC_PYTHON to the full executable path.
pause
exit /b 1

rem One line each: an update may replace this file while it runs, and cmd reads it line by line.
:use_py
"%FCC_PY%" -3 "%~dp0FCC-Launcher.py" %* && exit /b 0 || exit /b 1

:use_python
"%FCC_PYTHON%" "%~dp0FCC-Launcher.py" %* && exit /b 0 || exit /b 1
