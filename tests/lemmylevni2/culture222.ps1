# Windows PowerShell 5.1 and PowerShell 7. Exercise the real parsers in this thread.
param([string]$Package)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../..").ProviderPath
$base = Join-Path ([IO.Path]::GetTempPath()) ('lm222-' + [guid]::NewGuid().ToString('N'))
$game = Join-Path $base ('Oyun ' + [char]0x0130 + [char]0x0131)
[void][IO.Directory]::CreateDirectory((Join-Path $game 'dlssnr-amd'))
$kept = New-Object System.Collections.Generic.List[string]
$dependencyPaths = @('D3D12Core.dll')
$path = Join-Path $game 'dlssnr-amd/MIXi.spv'
[IO.File]::WriteAllText($path, 'shader')
$legacy = Join-Path $game 'OPTISCALER/D3D12Core.dll'
[void][IO.Directory]::CreateDirectory((Split-Path $legacy))
[IO.File]::WriteAllText($legacy,'shader')
$mark = Join-Path $game 'Mochizuki-install.sha256'
$scriptPath = Join-Path $repo 'tools/uninstall-amd-presr.ps1'
$tree = [Management.Automation.Language.Parser]::ParseFile($scriptPath, [ref]$null, [ref]$null)
foreach ($name in 'Test-UninstallPath','Get-MochizukiPackageFiles') {
    $node = $tree.Find({ param($a) $a -is [Management.Automation.Language.FunctionDefinitionAst] -and $a.Name -eq $name }, $true)
    . ([scriptblock]::Create($node.Extent.Text))
}
. (Join-Path $repo 'lemmylevni/Recovery.ps1')
$pin = Get-LmDigest 'dlssnr-amd/MIXi.spv'
$idx = Join-Path $game 'SHA256SUMS.txt'
$hash = Get-LmHash $path
$utf = [Text.UTF8Encoding]::new($true)
$thread = [Threading.Thread]::CurrentThread
$before = $thread.CurrentCulture
$ui = $thread.CurrentUICulture
try {
    foreach ($culture in 'tr-TR','en-US') {
        $thread.CurrentCulture = [Globalization.CultureInfo]::GetCultureInfo($culture)
        $thread.CurrentUICulture = $thread.CurrentCulture
        if ([cultureinfo]::CurrentCulture.Name -cne $culture -or [cultureinfo]::CurrentUICulture.Name -cne $culture) { throw 'Culture not set' }
        if ($Package) {
            $full = Get-LmPackageIndex (Resolve-Path -LiteralPath $Package).ProviderPath
            if ($full.Count -ne 1336) { throw "Wrong 2.1.23 file count $($full.Count)" }
        }
        # Only this disposable one-file fixture uses a different pin.
        . ([scriptblock]::Create([IO.File]::ReadAllText((Join-Path $repo 'lemmylevni/Recovery.ps1')).Replace('d68d7971059346bb1c280c311a6a7ef7092786e9b884007a9cc89ff1a586bfba',$pin)))
        foreach ($h in $hash,$hash.ToLowerInvariant()) {
            $row = "$h *dlssnr-amd/MIXi.spv"
            [IO.File]::WriteAllText($idx, "$row`r`n",$utf)
            if ((Get-LmPackageIndex $game).Count -ne 1) { throw "I/i $culture" }
            [IO.File]::WriteAllText($mark, "# Lemmylevni-owned-v1`r`n$h *OPTISCALER/D3D12Core.dll`r`n$row`r`n$h *dlssnr-amd/../MIXi.spv`r`n",$utf)
            $listed = @(Get-MochizukiPackageFiles $game)
            if ($listed.Count -ne 3 -or $listed -notcontains $legacy -or $listed -notcontains $path) { throw "Uninstall $culture" }
        }
        foreach ($bad in ("$row`r`n$row","$row`r`n$h *dlssnr-amd/mixi.spv","$row`r`n?","$h *../outside",
            "$h *dlssnr-amd/bad:stream","$h *dlssnr-amd/missing.spv","$h *dlssnr-amd/../escape",
            "$h *dlssnr-amd/$([char]0x0130).spv",('0'*64+' *dlssnr-amd/MIXi.spv'),'broken','')) {
            [IO.File]::WriteAllText($idx,$bad,$utf)
            $failed = $false
            try { $null = Get-LmPackageIndex $game } catch {
                $failed = $true
                if ($bad.EndsWith('?') -and $_.Exception.Message -notmatch '2$') { throw }
            }
            if (!$failed -or (Get-LmHash $path) -ne $hash) { throw "Invalid manifest accepted or source changed $bad" }
        }
        Write-Host "PASS $culture $($PSVersionTable.PSVersion) manifest, BOM, paths, duplicate, hashes, uninstall"
        . (Join-Path $repo 'lemmylevni/Recovery.ps1')
    }
} finally {
    $thread.CurrentCulture = $before
    $thread.CurrentUICulture = $ui
    Remove-Item -LiteralPath $base -Recurse -Force
}
