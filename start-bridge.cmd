@echo off
setlocal
pushd "%~dp0" || exit /b 1
if defined FCC_PYTHON goto use_python

for /f "delims=" %%P in ('where.exe py.exe 2^>nul') do (
    if /i not "%%P"=="%LOCALAPPDATA%\Microsoft\WindowsApps\py.exe" (
        "%%P" -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
        if not errorlevel 1 (
            set "FCC_LAUNCHER=%%P"
            goto use_launcher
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
echo FCC Local Data Bridge needs Python 3.10 or later. Set FCC_PYTHON to the full executable path.
set "FCC_EXIT=1"
goto finish

:use_launcher
"%FCC_LAUNCHER%" -3 -m local_bridge %*
set "FCC_EXIT=%ERRORLEVEL%"
goto finish

:use_python
"%FCC_PYTHON%" -m local_bridge %*
set "FCC_EXIT=%ERRORLEVEL%"

:finish
popd
if not "%FCC_EXIT%"=="0" if "%~1"=="" pause
exit /b %FCC_EXIT%
