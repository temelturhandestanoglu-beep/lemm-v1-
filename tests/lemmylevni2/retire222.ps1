# The live map is optional for source-only checks. Exercise both receipt formats
# and the actual installer journal without requiring an old distribution.
param([string]$RetiredList = '')
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot '../../lemmylevni/Recovery.ps1')
function Check($ok, $why) { if (!$ok) { throw $why } }
$temp = Join-Path ([IO.Path]::GetTempPath()) ('retire222-' + [guid]::NewGuid().ToString('N'))
try {
    [void][IO.Directory]::CreateDirectory((Join-Path $temp 'kurulum'))
    $key = 'kurulum/nr-retired.txt'
    $map = Join-Path $temp $key
    $rel = 'dlssnr-amd/int4/old.bin'
    $hash = Get-LmDigest 'stock'
    [IO.File]::WriteAllText($map, "$hash *$rel")
    $blocked = $false
    try { [void](Get-LmRetired $temp @{ $key=(Get-LmHash $map) }) } catch { $blocked = $true }
    Check $blocked 'A replacement list and its matching manifest passed'
    Check ((Get-LmRetired $temp @{}).Count -eq 0) 'Unlisted map was used'
    if ($RetiredList) {
        [IO.File]::Copy((Resolve-Path -LiteralPath $RetiredList).ProviderPath, $map, $true)
        $index = @{ $key=(Get-LmHash $map) }
        $real = Get-LmRetired $temp $index
        Check ($real.Count -eq 1531) 'Unexpected retirement list'
        $index[@($real.Keys)[0]] = $hash
        $blocked = $false
        try { [void](Get-LmRetired $temp $index) } catch { $blocked = $true }
        Check $blocked 'Live package overlap was accepted'
    }
    $pins = @{ $rel=@{ Name=$rel; Hash=$hash } }
    foreach ($arch in 'x64','x86') {
        $x86 = $arch -eq 'x86'
        $game = Join-Path $temp $arch
        $prefix = if ($x86) { 'OptiScaler64\' } else { '' }
        $name = $prefix + $rel.Replace('/','\')
        $target = Join-Path $game $name
        $folder = [IO.Path]::GetDirectoryName($target)
        [void][IO.Directory]::CreateDirectory($folder)
        $extra = Join-Path $folder 'custom.bin'
        [IO.File]::WriteAllText($extra, 'stock')
        if ($x86) {
            $receipt = Join-Path $game 'OptiScaler64/Lemmylevni-kurulum.txt'
            $rows = @('# Lemmylevni 2.1.21 kurulumu, son: 20260601-101010-001',"dosya=$name","ozet=$hash *$name")
        } else {
            $receipt = Join-Path $game 'Mochizuki-install.sha256'
            $rows = @('# Lemmylevni-owned-v1',"$hash *$name")
        }
        [IO.File]::WriteAllLines($receipt, [string[]]$rows)
        $original = Get-LmHash $receipt
        Open-LmRecovery $game
        [IO.File]::WriteAllText($target, 'modified')
        Remove-LmRetired $pins $rows -X86:$x86
        Check ([IO.File]::ReadAllText($target) -ceq 'modified') 'Modified file removed'
        [IO.File]::WriteAllText($target, 'stock')
        Remove-LmRetired $pins ($rows[1..($rows.Length-1)]) -X86:$x86
        Remove-LmRetired $pins ($rows + $rows[0]) -X86:$x86
        Remove-LmRetired $pins ($rows + $rows[-1].ToUpperInvariant()) -X86:$x86
        Remove-LmRetired $pins ($rows -replace 'old.bin','OLD.bin') -X86:$x86
        Remove-LmRetired $pins ($rows -replace $hash,('0' * 64)) -X86:$x86
        Remove-LmRetired $pins ($rows -replace 'old.bin','custom.bin') -X86:$x86
        Remove-LmRetired $pins ($rows -replace 'old.bin','../int4/old.bin') -X86:$x86
        if ($x86) {
            Remove-LmRetired $pins @($rows[0],$rows[2]) -X86
            Remove-LmRetired $pins @($rows[0],$rows[1]) -X86
            Remove-LmRetired $pins ($rows + $rows[1]) -X86
        }
        Check ($null -eq $lmTx.Stream -and [IO.File]::Exists($target)) 'Unverified ownership initiated a mutation'
        foreach ($step in 'rollback','crash','commit') {
            $prior = [IO.File]::ReadAllLines($receipt)
            if ($x86 -and $step -eq 'rollback') { $prior[0] = $prior[0].Replace('2.1.21','2.1.19') }
            if ($x86 -and $step -eq 'crash') { $prior[0] = $prior[0].Replace('2.1.21','2.1.20') }
            Remove-LmRetired $pins $prior -X86:$x86
            Check (![IO.File]::Exists($target)) "Retirement failed on $arch $step"
            [IO.File]::WriteAllText((New-LmStage),'updated')
            Set-LmTarget $receipt -Previous $original
            if ($step -eq 'rollback') { Undo-LmChanges }
            elseif ($step -eq 'crash') {
                $lmTx.Stream.Dispose()
                Close-LmRecovery
                Open-LmRecovery $game
            } else {
                Complete-LmChanges
                Check (![IO.File]::Exists($target) -and [IO.File]::ReadAllText($receipt) -ceq 'updated') 'Commit lost'
                break
            }
            Check ((Get-LmHash $receipt) -eq $original -and (Get-LmHash $target) -eq $hash) 'Incomplete rollback'
        }
        Check ((Get-LmHash $extra) -eq $hash -and ![IO.Directory]::Exists($lmTx.Stage)) 'Unexpected collateral change'
        Close-LmRecovery
    }
    Write-Host 'PASS retire222 (x86, x64, pin, ownership, rollback, crash, commit)'
} finally {
    Undo-LmChanges
    Close-LmRecovery
    if ([IO.Directory]::Exists($temp)) { [IO.Directory]::Delete($temp,$true) }
}
