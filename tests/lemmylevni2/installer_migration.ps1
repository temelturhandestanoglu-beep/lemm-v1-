# Run against source, with disposable marker files and no model downloads.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$src = Join-Path $root 'lemmylevni/Kur.ps1'
$errList = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($src, [ref]$null, [ref]$errList)
if ($errList.Count) { throw $errList[0] }
# Exercise the actual x86 migration functions without starting the interactive installer.
foreach ($fn in $ast.FindAll({param($n)
    $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
    $n.Name -in @('MotorSec', 'IniOku', 'IniYaz', 'AktifDosya', 'Sha256', 'Kopyala')
}, $true)) { . ([scriptblock]::Create($fn.Extent.Text)) }
$Motor = 'koru'
$exe = (Get-Process -Id $PID).Path
$temp = Join-Path ([IO.Path]::GetTempPath()) ('nr-migration-' + [guid]::NewGuid().ToString('N'))
function Put([string]$rel, [string]$data) {
    $dest = Join-Path $temp $rel
    [void][IO.Directory]::CreateDirectory((Split-Path $dest -Parent))
    [IO.File]::WriteAllText($dest, $data)
}
try {
    $inputDir = Join-Path $temp 'input'
    Put 'input/OptiScaler.dll' 'core'
    Put 'input/MochizukiNrRuntime.dll' 'runtime'
    Put 'input/dlssnr-amd/dlssnr.bin' 'test model'
    Put 'input/OptiScaler/libxess_fg.dll' 'FG'
    Put 'input/OptiScaler/Daniel010/neuralhub_host.dll' 'stale'
    Put 'input/OptiScaler/LmxxfNrRuntime.dll' 'stale'
    Put 'input/OptiScaler.ini' "[DlssNr]`nEnabled=auto`nNrBackend=mochizuki`nPresentWithoutUpscaler=auto"
    $i = 0
    foreach ($old in @('fresh','daniel','daniel010','lmxxf','NeuralHub010','auto','off','None ; disabled','mochizuki')) {
        $i++
        $game = Join-Path $temp "game-$i"
        $ini = Join-Path $game 'OptiScaler.ini'
        $expected = if ($old -in @('off','None ; disabled')) { 'off' } else { 'mochizuki' }
        $original = "[FrameGen]`nEnabled=true`nFGOutput=xefg`n[XeFG]`nInterpolationCount=3`n[DlssNr] ; prefs`nEnabled=false`nPresentWithoutUpscaler=false`nNrBackend=$old"
        Put "game-$i/dlssnr_amd_host/keep.txt" 'untouched'
        if ($old -ne 'fresh') { Put "game-$i/OptiScaler.ini" $original }
        $engine = MotorSec (IniOku $ini 'DlssNr' 'NrBackend')
        if ($engine -ne $expected) { throw "x86 mapping failed for $old" }
        $testIni = Join-Path $temp 'x86.ini'
        Put 'x86.ini' $original
        IniYaz $testIni 'DlssNr' ([ordered]@{NrBackend=$engine})
        if ((IniOku $testIni 'DlssNr' 'NrBackend') -ne $expected -or (IniOku $testIni 'DlssNr' 'Enabled') -ne 'false' -or
            (IniOku $testIni 'XeFG' 'InterpolationCount') -ne '3') { throw "x86 settings failed for $old" }
        $setup = Join-Path $root 'tools/install-amd-presr.ps1'
        $output = & $exe -NoProfile -ExecutionPolicy Bypass -File $setup -Root $inputDir -GameDir $game -NonInteractive -NoPause
        if ($LASTEXITCODE -ne 0) { throw ($output -join "`n") }
        foreach ($rel in @('OptiScaler/Daniel010/neuralhub_host.dll','OptiScaler/LmxxfNrRuntime.dll')) {
            if ((AktifDosya $rel) -or (Test-Path (Join-Path $game $rel))) { throw "obsolete file installed: $rel" }
        }
        foreach ($rel in @('OptiScaler/libxess_fg.dll','MochizukiNrRuntime.dll','dlssnr-amd/dlssnr.bin','dlssnr_amd_host/keep.txt')) {
            if (!(Test-Path (Join-Path $game $rel))) { throw "missing: $rel" }
        }
        if ((IniOku $ini 'DlssNr' 'NrBackend') -ne $expected) { throw "x64 mapping failed for $old" }
        $on = if ($old -eq 'fresh') { 'true' } else { 'false' }
        if ((IniOku $ini 'DlssNr' 'Enabled') -ne $on -or (IniOku $ini 'DlssNr' 'PresentWithoutUpscaler') -ne $on) {
            throw "x64 NR state changed for $old"
        }
        if ($old -ne 'fresh' -and ((IniOku $ini 'FrameGen' 'FGOutput') -ne 'xefg' -or
            (IniOku $ini 'XeFG' 'InterpolationCount') -ne '3')) { throw "x64 FG changed for $old" }
        Write-Host "PASS migration $old -> $expected"
    }

    # Exercise the x86 copy and removal scripts with tiny stand-ins. One backup
    # contains both a user file and a replaced mod file; only the former returns.
    $oyun = Join-Path $temp 'upgrade'
    $yedekAdi = 'Lemmylevni-yedek-20261216-011000-001'
    $yedek = Join-Path $oyun $yedekAdi
    $kurulanlar = [System.Collections.Generic.List[string]]::new()
    $guncellemeler = [System.Collections.Generic.List[string]]::new()
    $onceki = @{ 'd3d9.dll' = $true }
    $ozetler = @{}
    Put 'upgrade/d3d9.dll' 'old mod'
    Put 'upgrade/dxgi.dll' 'before mod'
    Put 'upgrade/opengl32.dll' 'other mod'
    foreach ($dll in 'd3d9.dll','dxgi.dll','opengl32.dll') {
        Kopyala (Join-Path $inputDir 'OptiScaler.dll') $dll
    }
    Put 'upgrade/opengl32.dll' 'user edit'
    $lines = @('ini=korundu', "yedek=$yedekAdi") +
        ($kurulanlar | ForEach-Object { "dosya=$_" }) +
        ($guncellemeler | ForEach-Object { "guncelleme=$_" }) +
        ($ozetler.Keys | ForEach-Object { "ozet=$($ozetler[$_]) *$_" })
    Put 'upgrade/OptiScaler64/Lemmylevni-kurulum.txt' ($lines -join [Environment]::NewLine)
    $remove = Join-Path $root 'lemmylevni/Kaldir.ps1'
    $output = & $exe -NoProfile -ExecutionPolicy Bypass -File $remove -OyunKlasoru $oyun -Sessiz
    if ($LASTEXITCODE -ne 0) { throw ($output -join "`n") }
    if ((Test-Path -LiteralPath (Join-Path $oyun 'd3d9.dll')) -or
        [IO.File]::ReadAllText((Join-Path $oyun 'dxgi.dll')) -ne 'before mod' -or
        [IO.File]::ReadAllText((Join-Path $oyun 'opengl32.dll')) -ne 'user edit' -or
        [IO.File]::ReadAllText((Join-Path $yedek 'd3d9.dll')) -ne 'old mod') {
        throw 'x86 upgrade removal left a stale proxy or lost user data'
    }
    Write-Host 'PASS x86 upgrade removal, user changes and backup retention'
} finally {
    if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Recurse -Force }
}
