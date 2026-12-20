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
    $n.Name -in @('MotorSec', 'IniOku', 'IniYaz', 'AktifDosya', 'Sha256', 'Kopyala', 'DosyaYaz', 'NvDosyaBizim', 'Yazilabilir', 'GeriAl', 'Yaz', 'KareAyarla')
}, $true)) { . ([scriptblock]::Create($fn.Extent.Text)) }
$geriAl = [Collections.Stack]::new()
$Motor = 'koru'
$exe = (Get-Process -Id $PID).Path
$temp = Join-Path ([IO.Path]::GetTempPath()) ('nr-migration-' + [guid]::NewGuid().ToString('N'))
function Put([string]$rel, [string]$data) {
    $dest = Join-Path $temp $rel
    [void][IO.Directory]::CreateDirectory((Split-Path $dest -Parent))
    [IO.File]::WriteAllText($dest, $data)
}
try {
    # Exercise the exact same staged edit as both launcher paths. The legacy profile
    # needs the final image, even when the previous choice was native upscaling.
    $profile = Join-Path $temp 'profile.ini'
    Put 'profile.ini' ("[FrameGen]`nFGInput=no`nFGOutput=XeFG`nEnabled=false`n[XeFG]`nExtraPacing=false`nInterpolationCount=4`n" +
        "[DlssNr]`nPresentWithoutUpscaler=false`nRunBeforeSR=false`nNrBackend=off`nEnabled=false`nMochizukiRenoFastStrength=2.00`n" +
        "[Framerate]`nFramerateTarget=90")
    $before = Sha256 $profile
    KareAyarla $profile ''
    if ((Sha256 $profile) -ne $before) { throw 'Default FG selection rewrote an existing profile' }
    $nativeChosen = $false
    foreach ($mode in 'AmdMfgLegacy', 'XeFG', 'AmdMfg', 'AmdMfgLegacy', 'XeFG') {
        KareAyarla $profile $mode
        $expected = if ($mode -eq 'XeFG') { 'XeFG' } else { 'AmdMfg' }
        if ((IniOku $profile 'FrameGen' 'Enabled') -ne 'true' -or (IniOku $profile 'FrameGen' 'FGInput') -ne 'upscaler' -or
            (IniOku $profile 'FrameGen' 'FGOutput') -cne $expected -or
            (IniOku $profile 'DlssNr' 'PresentWithoutUpscaler') -ne ($mode -ne 'AmdMfg').ToString() -or
            (IniOku $profile 'DlssNr' 'RunBeforeSR') -ne ($mode -eq 'AmdMfg' -or $nativeChosen).ToString() -or
            (IniOku $profile 'DlssNr' 'Enabled') -ne 'false' -or (IniOku $profile 'DlssNr' 'NrBackend') -ne 'off' -or
            (IniOku $profile 'DlssNr' 'MochizukiRenoFastStrength') -cne '2.00' -or
            (IniOku $profile 'XeFG' 'ExtraPacing') -ne 'false' -or (IniOku $profile 'XeFG' 'InterpolationCount') -ne '4' -or
            (IniOku $profile 'Framerate' 'FramerateTarget') -ne '90') { throw "FG profile damage: $mode" }
        if ($mode -eq 'AmdMfg') { $nativeChosen = $true }
    }
    Write-Host 'PASS legacy -> XeFG, native -> legacy -> XeFG, no timing or NR overrides'
    # SimpleIni merges repeated sections and reads the last value. A first-key
    # readback alone would miss a stale second FGOutput on the next launch.
    $repeated = Join-Path $temp 'repeated.ini'
    $keep = "[Other]`nEnabled=false`nFGOutput=OpenFG`nFGInput=DLSSG`n; FGOutput=NoFG"
    Put 'repeated.ini' ("[FrameGen]`nFGOutput=auto`nfgoutput=XeFG`nEnabled=false`n$keep`n" +
        "[ FrameGen ] ; imported`n  FGOUTPUT = FSRFG`n FGInput = NoFG`n[XeFG]`nInterpolationCount=4`n" +
        "[DlssNr]`nPresentWithoutUpscaler=false`nEnabled=false`n[dlssnr]`nPresentWithoutUpscaler=auto`nNrBackend=off")
    $before = Sha256 $repeated
    if ((IniOku $repeated 'FrameGen' 'FGOutput') -cne 'FSRFG') { throw 'Duplicate read ignored the last value' }
    KareAyarla $repeated ''
    if ((Sha256 $repeated) -ne $before) { throw 'Keep altered repeated keys' }
    foreach ($mode in 'AmdMfgLegacy', 'XeFG', 'AmdMfg') {
        KareAyarla $repeated $mode
        $outputName = if ($mode -eq 'XeFG') { 'XeFG' } else { 'AmdMfg' }
        $source = if ($mode -eq 'AmdMfg') { 'false' } else { 'true' }
        $added = if ($mode -eq 'AmdMfg') { "`nRunBeforeSR=true" } else { '' }
        $expected = "[FrameGen]`nFGOutput=$outputName`nFGOutput=$outputName`nEnabled=true`n$keep`n" +
            "[ FrameGen ] ; imported`nFGOutput=$outputName`nFGInput=upscaler`n[XeFG]`nInterpolationCount=4`n" +
            "[DlssNr]`nPresentWithoutUpscaler=$source`nEnabled=false`n[dlssnr]`nPresentWithoutUpscaler=$source`nNrBackend=off$added"
        if (([IO.File]::ReadAllLines($repeated) -join "`n") -cne $expected) { throw "Duplicate profile edit: $mode" }
    }
    Write-Host 'PASS duplicate keys, repeated sections, other settings preserved'
    $thread = [System.Threading.Thread]::CurrentThread
    $culture = $thread.CurrentCulture
    try {
        $thread.CurrentCulture = [cultureinfo]'tr-TR'
        Put 'repeated.ini' "[FrameGen]`nfginput=NoFG`nFGOutput=auto`n[framegen]`nfginput=XeFG`nEnabled=false"
        if ((IniOku $repeated 'FrameGen' 'FGInput') -cne 'XeFG') { throw 'Lowercase input key ignored in tr-TR' }
        KareAyarla $repeated 'AmdMfgLegacy'
        $inputs = @([IO.File]::ReadAllLines($repeated) | Where-Object { $_ -ceq 'FGInput=upscaler' })
        if ($inputs.Count -ne 2) { throw 'Lowercase input key not updated in tr-TR' }
    } finally { $thread.CurrentCulture = $culture }
    Write-Host 'PASS Turkish locale and lowercase FGInput'
    $inputDir = Join-Path $temp 'input'
    Put 'input/OptiScaler.dll' 'core'
    Put 'input/MochizukiNrRuntime.dll' 'runtime'
    Put 'input/dlssnr-amd/dlssnr.bin' 'test model'
    Put 'input/OptiScaler/libxess_fg.dll' 'FG'
    Put 'input/OptiScaler/Daniel010/neuralhub_host.dll' 'stale'
    Put 'input/OptiScaler/LmxxfNrRuntime.dll' 'stale'
    Put 'input/OptiScaler.ini' "[DlssNr]`nEnabled=auto`nNrBackend=mochizuki`nPresentWithoutUpscaler=auto"
    # Native DX9 uses the x64 core renamed d3d9.dll. A pre-existing foreign
    # proxy is not ours to replace, even when explicitly requested by name.
    $setup = Join-Path $root 'tools/install-amd-presr.ps1'
    $native = Join-Path $temp 'native'
    $d3d9 = Join-Path $native 'd3d9.dll'
    Put 'native/d3d9.dll' 'unrelated proxy'
    $opts = @('-Root', $inputDir, '-GameDir', $native, '-Proxy', 'd3d9.dll', '-NonInteractive', '-NoPause')
    $output = & $exe -NoProfile -ExecutionPolicy Bypass -File $setup @opts 2>&1
    if ($LASTEXITCODE -eq 0 -or [IO.File]::ReadAllText($d3d9) -ne 'unrelated proxy' -or
        @(Get-ChildItem -LiteralPath $native).Count -ne 1) { throw 'Foreign x64 d3d9.dll overwritten' }
    [IO.File]::Delete($d3d9)
    $output = & $exe -NoProfile -ExecutionPolicy Bypass -File $setup @opts
    if ($LASTEXITCODE -ne 0 -or [IO.File]::ReadAllText($d3d9) -ne 'core' -or
        [IO.File]::Exists((Join-Path $native 'dxgi.dll')) -or
        [IO.File]::ReadAllLines((Join-Path $native 'amd-presr-install.txt')) -notcontains 'proxy=d3d9.dll') {
        throw "Native DX9 activation failed: $output"
    }
    Write-Host 'PASS x64 d3d9.dll preflight, install and marker'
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

    # Force a partial x64 update to fail *after* replacing the runtime and INI creation.
    $partial = Join-Path $temp 'partial'
    Put 'partial/MochizukiNrRuntime.dll' 'previous runtime'
    Put 'partial/dlssnr-amd/dlssnr.bin/block' 'cannot replace directory'
    $output = & $exe -NoProfile -ExecutionPolicy Bypass -File $setup -Root $inputDir -GameDir $partial -NonInteractive -NoPause
    if ($LASTEXITCODE -eq 0 -or [IO.File]::ReadAllText((Join-Path $partial 'MochizukiNrRuntime.dll')) -ne 'previous runtime' -or
        [IO.File]::Exists((Join-Path $partial 'OptiScaler.ini')) -or [IO.File]::Exists((Join-Path $partial 'dxgi.dll'))) {
        throw "x64 rollback failure: $output"
    }
    Write-Host 'PASS x64 rollback of a partial update'

    # Staging cannot replace a working DLL if its hash mismatches or the writer throws.
    Put 'checks/nvngx_dlssg.dll' 'copied by installer'
    $dll = Join-Path $temp 'checks/nvngx_dlssg.dll'
    $known = @{ 'nvngx_dlssg.dll' = Sha256 $dll }
    if (!(NvDosyaBizim $dll 'nvngx_dlssg.dll' $known)) { throw 'owned DLL rejected' }
    Put 'checks/nvngx_dlssg.dll' 'replacement from game'
    if ((NvDosyaBizim $dll 'nvngx_dlssg.dll' $known) -or (NvDosyaBizim $dll 'nvngx_dlssg.dll' @{})) {
        throw 'changed or untracked DLL accepted'
    }
    foreach ($mode in 'partial', 'hash') {
        $failed = $false
        try {
            DosyaYaz $dll {
                param($p)
                [IO.File]::WriteAllText($p, 'partial')
                if ($mode -eq 'partial') { throw 'interrupted' }
            } $known['nvngx_dlssg.dll']
        } catch { $failed = $true }
        if (!$failed -or [IO.File]::ReadAllText($dll) -ne 'replacement from game' -or
            @(Get-ChildItem -LiteralPath (Split-Path -Parent $dll) -File).Count -ne 1) { throw "staging failed: $mode" }
    }
    Write-Host 'PASS changed NVIDIA file, incomplete copy and hash mismatch'

    # The Windows open handle permits hashing, but denies deletion/replacement.
    if ($env:OS -eq 'Windows_NT') {
        $remove64 = Join-Path $root 'tools/uninstall-amd-presr.ps1'
        $runtime = Join-Path $game 'MochizukiNrRuntime.dll'
        $primary = Join-Path $game 'amd-presr-install.txt'
        $manifest = Join-Path $game 'Mochizuki-install.sha256'
        $held = [IO.File]::OpenRead($runtime)
        try {
            $output = & $exe -NoProfile -ExecutionPolicy Bypass -File $remove64 -GameDir $game -NonInteractive -NoPause
            if ($LASTEXITCODE -eq 0 -or ![IO.File]::Exists($primary) -or ![IO.File]::Exists($manifest) -or
                ![IO.File]::Exists($runtime)) { throw "lost retry records: $output" }
        } finally { $held.Dispose() }
        $output = & $exe -NoProfile -ExecutionPolicy Bypass -File $remove64 -GameDir $game -NonInteractive -NoPause
        if ($LASTEXITCODE -ne 0 -or [IO.File]::Exists($primary) -or [IO.File]::Exists($manifest) -or
            [IO.File]::Exists($runtime) -or ![IO.File]::Exists($ini)) { throw "retry failed: $output" }
        Write-Host 'PASS x64 locked file, retry and user INI preservation'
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
    # Simulate a later proxy failure. The previous mod and user files must survive.
    Kopyala (Join-Path $inputDir 'OptiScaler.dll') 'd3d9.dll'
    Kopyala (Join-Path $inputDir 'OptiScaler.dll') 'dxgi.dll'
    Kopyala (Join-Path $inputDir 'OptiScaler.dll') 'new.dll'
    GeriAl
    if ([IO.File]::ReadAllText((Join-Path $oyun 'd3d9.dll')) -ne 'old mod' -or
        [IO.File]::ReadAllText((Join-Path $oyun 'dxgi.dll')) -ne 'before mod' -or
        [IO.File]::Exists((Join-Path $oyun 'new.dll'))) { throw 'x86 rollback failed' }
    $kurulanlar.Clear()
    $guncellemeler.Clear()
    $ozetler.Clear()
    $yedekAdi = 'Lemmylevni-yedek-20261216-011001-002'
    $yedek = Join-Path $oyun $yedekAdi
    Write-Host 'PASS x86 rollback of a partial update'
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
