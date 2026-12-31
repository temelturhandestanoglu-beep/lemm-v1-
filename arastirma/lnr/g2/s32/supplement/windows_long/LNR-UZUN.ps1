#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Kok,
    [ValidateSet('Iki','Surekli','Dongu')][string]$Mod='Iki'
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or
    -not [Environment]::Is64BitProcess) { throw 'Windows AMD64 PowerShell required' }
function Confirm-LnrFile([string]$Path, [string]$Expected) {
    $item=Get-Item -LiteralPath $Path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {throw 'Unexpected link'}
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash -ne $Expected) {
        throw "Wrong G32 archive or damaged file: $Path"
    }
}
$core=(Resolve-Path -LiteralPath $Kok).Path
$helper=Join-Path $PSScriptRoot 'uzun.py'
$launcher=Join-Path $core 'LNR.ps1'
Confirm-LnrFile $helper '138710dea9269e92f068964419e6dc1d99761663c7dd6491497afbf0cce3f85f'
Confirm-LnrFile $launcher '84e18cabde05a11e65a28ac9b9b422649ba43100331801bbc2ba77dc46f7bdcb'
Confirm-LnrFile (Join-Path $core 'package.json') '9209c7f897ac714fc4e7d64eff99b56882423b420528a432d6b05f7c26259da6'
& $launcher -Action Dogrula -Offline
if ($LASTEXITCODE -ne 0) { throw 'Run Kur first in the separate G32 package' }
$python=Join-Path $core 'local\python314\python.exe'
& $python -I -B -X utf8 $helper $core ($Mod.ToLowerInvariant())
if ($LASTEXITCODE -ne 0) { throw 'Incomplete LNR stability trial. See local/long-*' }
