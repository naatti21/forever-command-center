$ErrorActionPreference = 'Stop'
$app = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$config = Join-Path $env:LOCALAPPDATA 'FCC\private-access.json'
if (Test-Path -LiteralPath $config -PathType Leaf) {
    $value = Get-Content -LiteralPath $config -Raw | ConvertFrom-Json
    if ($value.host -notmatch '^[a-z0-9][a-z0-9.-]{2,130}\.ts\.net$' -or
        $value.login -notmatch '^[A-Za-z0-9_.+@-]{1,160}$') {
        throw 'FCC private-access settings are invalid. Run the setup again.'
    }
    & (Join-Path $app 'start-bridge.cmd') --open --tailscale-host $value.host --tailscale-login $value.login
} else {
    & (Join-Path $app 'start-bridge.cmd') --open
}
exit $LASTEXITCODE
