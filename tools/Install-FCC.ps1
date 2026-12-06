[CmdletBinding(SupportsShouldProcess=$true)]
param(
    [switch]$Apply,
    [switch]$StartAtLogin,
    [string]$WowForever,
    [string[]]$RetireShortcut = @()
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$startup = [Environment]::GetFolderPath('Startup')
$target = Join-Path $root 'start-fcc.cmd'
$shortcut = Join-Path $desktop 'Forever Command Center.lnk'
$wsh = New-Object -ComObject WScript.Shell
$legacy = @(Get-ChildItem -LiteralPath $desktop -File | Where-Object { $_.Extension -in '.lnk','.url','.html' -and $_.BaseName -match 'FCC|Forever|Command.Center' })
$legacy | ForEach-Object {
    [PSCustomObject]@{ File=$_.FullName; Target=if($_.Extension -eq '.lnk') { $wsh.CreateShortcut($_.FullName).TargetPath } else { '' } }
} | Format-Table -AutoSize
if ($WowForever) {
    $WowForever = (Resolve-Path -LiteralPath $WowForever).Path
    if ((Split-Path $WowForever -Leaf) -ne '_forever_') { throw 'Select the actual _forever_ directory.' }
    $addons = Join-Path $WowForever 'Interface\AddOns'
    if (!(Test-Path -LiteralPath $addons -PathType Container)) { throw 'Interface\AddOns was not found.' }
    Get-ChildItem -LiteralPath $addons -Directory | Select-Object Name | Format-Table
    if (Get-Process -Name 'Wow*' -ErrorAction SilentlyContinue) {
        Write-Output 'WoW is running. Packages are staged in dist. Addon installation requires a closed client.'
        if ($Apply) { throw 'Close the WoW client before installing.' }
    }
}
if (!$Apply) {
    Write-Output 'Audit only. Run with -Apply to create the shortcut and optionally install the addon.'
    return
}
$selected = foreach ($path in $RetireShortcut) {
    $item = Get-Item -LiteralPath $path
    if ($item.DirectoryName -ne $desktop -or $item.Extension -notin '.lnk','.url' -or
        $item.BaseName -notmatch 'FCC|Forever|Command.Center' -or $item.FullName -eq $shortcut) {
        throw 'Only explicitly selected redundant FCC shortcuts on the desktop can be retired.'
    }
    $item
}
if (!$PSCmdlet.ShouldProcess($shortcut, 'Back up FCC assets and create shortcut')) { return }
$backup = Join-Path $env:LOCALAPPDATA ("FCC\Backups\" + [DateTime]::Now.ToString('yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $backup | Out-Null
foreach ($file in $legacy) { Copy-Item -LiteralPath $file.FullName -Destination $backup }
$db = Join-Path $env:LOCALAPPDATA 'FCC\anywhere.sqlite3'
if (Test-Path -LiteralPath $db) {
    $interpreter = Get-Command py.exe -ErrorAction SilentlyContinue
    Push-Location $root
    try {
        $databaseCopy = Join-Path $backup 'anywhere.sqlite3'
        if ($interpreter) { & $interpreter.Source -3 -m local_bridge.db_tools $db backup $databaseCopy }
        elseif ($env:FCC_PYTHON) { & $env:FCC_PYTHON -m local_bridge.db_tools $db backup $databaseCopy }
        else { & python.exe -m local_bridge.db_tools $db backup $databaseCopy }
        if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $databaseCopy)) { throw 'Could not back up the shared database.' }
    } finally { Pop-Location }
}
if ($WowForever) {
    $account = Join-Path $WowForever 'WTF\Account'
    if (Test-Path -LiteralPath $account) {
        Get-ChildItem -LiteralPath $account -Recurse -File -Filter 'ForeverCommandCenter.lua*' | Where-Object {
            $_.DirectoryName -like '*\SavedVariables'
        } | ForEach-Object {
            $relative = $_.FullName.Substring($WowForever.Length + 1)
            $copy = Join-Path $backup $relative
            New-Item -ItemType Directory -Force -Path (Split-Path $copy) | Out-Null
            Copy-Item -LiteralPath $_.FullName -Destination $copy
        }
    }
    $names = 'ForeverCommandCenter','FCCResearchPack'
    foreach ($name in $names) {
        $location = Join-Path $addons $name
        if (Test-Path -LiteralPath $location) { Copy-Item -LiteralPath $location -Destination $backup -Recurse }
    }
    if (Get-Process -Name 'Wow*' -ErrorAction SilentlyContinue) { throw 'WoW opened while backing up. The installation was skipped.' }
    try {
        foreach ($name in $names) {
            $source = Join-Path $root ('addon\' + $name)
            $location = Join-Path $addons $name
            New-Item -ItemType Directory -Force -Path $location | Out-Null
            Copy-Item -Path (Join-Path $source '*') -Destination $location -Force
        }
    } catch {
        foreach ($name in $names) {
            $previous = Join-Path $backup $name
            if (Test-Path -LiteralPath $previous) {
                Copy-Item -Path (Join-Path $previous '*') -Destination (Join-Path $addons $name) -Force
            }
        }
        throw
    }
}
$link = $wsh.CreateShortcut($shortcut)
$link.TargetPath = $target
$link.WorkingDirectory = $root
$link.Description = 'Forever Command Center'
$link.Save()
if ($StartAtLogin) {
    $startupLink = $wsh.CreateShortcut((Join-Path $startup 'Forever Command Center.lnk'))
    $startupLink.TargetPath = Join-Path $root 'start-bridge.cmd'
    $startupLink.WorkingDirectory = $root
    $startupLink.Save()
}
if ($selected) {
    $retired = New-Item -ItemType Directory -Path (Join-Path $backup 'Retired shortcuts')
    foreach ($item in $selected) { Move-Item -LiteralPath $item.FullName -Destination $retired.FullName }
}
Write-Output "FCC shortcut created. Backup: $backup"
