$ErrorActionPreference = 'Stop'
$source = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$base = Join-Path $env:LOCALAPPDATA 'FCC'
$version = (Get-Content -LiteralPath (Join-Path $source 'VERSION') -Raw).Trim()
$app = Join-Path $base ('Apps\Anywhere-' + $version)
$address = 'http://127.0.0.1:8765'
$privateConfig = Join-Path $base 'private-access.json'

function Confirm-Setup([string]$Question) {
    (Read-Host "$Question [y/N]") -in 'y','yes'
}

function Find-Tailscale {
    $cmd = Get-Command tailscale.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $program = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
    if (Test-Path -LiteralPath $program -PathType Leaf) { return $program }
}

function Install-WithWinget([string]$Id) {
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (!$winget) { throw 'Windows Package Manager is unavailable. Install the dependency from its official site and retry.' }
    & $winget.Source install --id $Id --exact --source winget
    if ($LASTEXITCODE -ne 0) { throw "Windows Package Manager did not finish installing $Id." }
}

function Test-Python {
    foreach ($name in 'py.exe','python.exe') {
        $command = Get-Command $name -ErrorAction SilentlyContinue
        if (!$command -or $command.Source -like '*\Microsoft\WindowsApps\*') { continue }
        $pythonArgs = @('-c','import sys; sys.exit(sys.version_info < (3, 10))')
        if ($name -eq 'py.exe') { $pythonArgs = @('-3') + $pythonArgs }
        & $command.Source @pythonArgs 2>$null
        if ($LASTEXITCODE -eq 0) { return $true }
    }
    $python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
    if (Test-Path -LiteralPath $python -PathType Leaf) {
        $env:FCC_PYTHON = $python
        return $true
    }
    if (Get-Command Get-AppxPackage -ErrorAction SilentlyContinue) {
        foreach ($package in (Get-AppxPackage -Name 'OpenAI.CodexPrimaryRuntime.*')) {
            $candidate = Join-Path $package.InstallLocation 'dependencies\python\python.exe'
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                & $candidate -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>$null
                if ($LASTEXITCODE -eq 0) { $env:FCC_PYTHON = $candidate; return $true }
            }
        }
    }
    return $false
}

function Get-ForeverDirectory {
    $candidates = @(
        (Join-Path $env:ProgramFiles 'World of Warcraft\_forever_'),
        (Join-Path ${env:ProgramFiles(x86)} 'World of Warcraft\_forever_')
    )
    $found = @($candidates | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'Interface\AddOns') -PathType Container } | Select-Object -Unique)
    if ($found.Count -eq 1 -and (Confirm-Setup "Use $($found[0]) for the addon?")) { return $found[0] }
    $answer = (Read-Host 'Paste the path to the WoW _forever_ directory, or press Enter for app-only setup').Trim().Trim('"')
    if (!$answer) { return }
    if ((Split-Path $answer -Leaf) -ne '_forever_') { $answer = Join-Path $answer '_forever_' }
    if (!(Test-Path -LiteralPath (Join-Path $answer 'Interface\AddOns') -PathType Container)) {
        throw 'The selected directory does not contain _forever_\Interface\AddOns.'
    }
    return (Resolve-Path -LiteralPath $answer).Path
}

function Get-ServeStatus([string]$Exe) {
    $json = & $Exe serve status --json
    if ($LASTEXITCODE -ne 0) { throw 'Could not verify existing Tailscale Serve and Funnel settings.' }
    if ($json) { return ($json -join "`n") | ConvertFrom-Json }
}

Write-Host 'Forever Command Center 0.4 – Windows setup'
$game = Get-ForeverDirectory
if ($game -and (Get-Process -Name 'Wow*' -ErrorAction SilentlyContinue)) {
    throw 'Close WoW completely, then rerun the setup to install the addon and preserve your saved data.'
}
if (!(Test-Python)) {
    if (!(Confirm-Setup 'Install Python 3.12 using Windows Package Manager?')) { throw 'FCC needs Python 3.10 or later.' }
    Install-WithWinget 'Python.Python.3.12'
    if (!(Test-Python)) { throw 'Open a new setup window after Python installation and retry.' }
}
New-Item -ItemType Directory -Force -Path $app | Out-Null
if ($source -ne $app) {
    foreach ($name in 'VERSION','addon','dist','local_bridge','research','tools','README.md','MOBILE_SETUP.md','ADDON_USER_GUIDE.md','INSTALL-FCC.cmd','start-bridge.cmd','start-fcc.cmd') {
        Copy-Item -LiteralPath (Join-Path $source $name) -Destination $app -Recurse -Force
    }
}
# The launcher lives outside the versioned app folders so the shortcut keeps working across updates;
# it picks the app from Apps\current.json and installs new releases (tools\windows\FCC-Launcher.py).
$launcher = Join-Path $base 'Launcher'
New-Item -ItemType Directory -Force -Path $launcher | Out-Null
foreach ($name in 'FCC-Launcher.py','FCC-Launch.cmd','FCC-Stop.cmd') {
    Copy-Item -LiteralPath (Join-Path $app ('tools\windows\' + $name)) -Destination $launcher -Force
}
@'
@echo off
if not "%~1"=="" (
  call "%~dp0start-bridge.cmd" --open %*
  exit /b
)
call "%LOCALAPPDATA%\FCC\Launcher\FCC-Launch.cmd" alt
'@ | Set-Content -LiteralPath (Join-Path $app 'start-fcc.cmd') -Encoding Ascii

# Automatic updates: the updater and tools\windows\FCC-Launcher.py read these two files.
@{version=$version; app=('Anywhere-' + $version)} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $base 'Apps\current.json') -Encoding Ascii
$launcherSettings = Join-Path $base 'launcher.json'
if ($game) {
    # Keep other settings (autoUpdate) and take the folder chosen in this run.
    $settings = [ordered]@{autoUpdate=$true}
    if (Test-Path -LiteralPath $launcherSettings) {
        try {
            $old = Get-Content -LiteralPath $launcherSettings -Raw | ConvertFrom-Json
            foreach ($property in $old.PSObject.Properties) { $settings[$property.Name] = $property.Value }
        } catch { Write-Host 'launcher.json was unreadable; writing a new one.' }
    }
    $settings['wowRoot'] = $game
    $settings | ConvertTo-Json | Set-Content -LiteralPath $launcherSettings -Encoding UTF8
}

$install = @{Apply=$true}
if ($game) { $install.WowForever = $game }
& (Join-Path $app 'tools\Install-FCC.ps1') @install
if (!(Confirm-Setup 'Set up private access from your phone with Tailscale?')) {
    Start-Process -FilePath (Join-Path $app 'start-fcc.cmd')
    return
}

# Do not configure a new proxy over another service on this port.
if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Port 8765 is already in use. Close the prior FCC Bridge from its own window, then rerun setup.'
}
$tailscale = Find-Tailscale
if (!$tailscale) {
    if (!(Confirm-Setup 'Install Tailscale using Windows Package Manager?')) { return }
    Install-WithWinget 'Tailscale.Tailscale'
    $tailscale = Find-Tailscale
    if (!$tailscale) { throw 'Open a new setup window after Tailscale installation and retry.' }
}
$state = (& $tailscale status --json) | ConvertFrom-Json
if ($state.BackendState -ne 'Running') {
    Write-Host 'Sign in to Tailscale in the browser when prompted.'
    & $tailscale up
    if ($LASTEXITCODE -ne 0) { throw 'Tailscale sign-in did not finish.' }
    $state = (& $tailscale status --json) | ConvertFrom-Json
}
if ($state.BackendState -ne 'Running' -or !$state.Self -or !$state.User) {
    throw 'Tailscale is not signed in on this PC.'
}
$hostName = ([string]$state.Self.DNSName).TrimEnd('.').ToLowerInvariant()
$userEntry = $state.User.PSObject.Properties.Item([string]$state.Self.UserID)
$login = if ($userEntry) { [string]$userEntry.Value.LoginName } else { '' }
if ($hostName -notmatch '^[a-z0-9][a-z0-9.-]{2,130}\.ts\.net$' -or
    $login -notmatch '^[A-Za-z0-9_.+@-]{1,160}$') {
    throw 'Could not verify the private MagicDNS name and authorized login. See MOBILE_SETUP.md.'
}
$served = Get-ServeStatus $tailscale
if ($served -and @($served.PSObject.Properties | Where-Object { $_.Name }).Count -gt 0) {
    throw 'Existing Tailscale Serve or Funnel configuration detected. It was left intact. See MOBILE_SETUP.md.'
}
if (!(Confirm-Setup "Enable private HTTPS at https://$hostName for the login $login?")) { return }
@{host=$hostName; login=$login} | ConvertTo-Json | Set-Content -LiteralPath $privateConfig -Encoding Ascii
Start-Process -FilePath (Join-Path $app 'start-fcc.cmd')
$ready = $false
# The launcher installs a newer release before it starts the bridge, which can take a few minutes.
for ($i=0; $i -lt 600; $i++) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri "$address/api/v1/sync" -TimeoutSec 2
        if ($response.Headers['Server'] -like 'FCCBridge/*' -and ($response.Content | ConvertFrom-Json).version -eq 1) {
            $ready = $true
            break
        }
    } catch { Start-Sleep -Milliseconds 500 }
}
if (!$ready) { throw 'The FCC Bridge did not confirm loopback readiness. Private forwarding was not enabled.' }
$served = Get-ServeStatus $tailscale
if ($served -and @($served.PSObject.Properties | Where-Object { $_.Name }).Count -gt 0) {
    throw 'Tailscale configuration changed during setup. It was left intact.'
}
$serve = Start-Process -FilePath $tailscale -ArgumentList @('serve','--bg','8765') -Verb RunAs -Wait -PassThru
if ($serve.ExitCode -ne 0) { throw 'Tailscale did not enable private Serve. Review MOBILE_SETUP.md.' }
& $tailscale serve status
Write-Host "On your phone, sign into Tailscale with the same account and open https://$hostName/connected"
Write-Host 'On Android use Chrome > Install app. On iPhone use Safari > Share > Add to Home Screen.'
Write-Host 'FCC needs to be running and this PC awake when synchronizing.'
