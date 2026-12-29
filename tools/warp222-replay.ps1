# Only for the isolated W3 process. No system or product DLL is changed.
$ErrorActionPreference = 'Stop'
$zip = Join-Path $env:RUNNER_TEMP 'ghost-warp.zip'
$path = Join-Path $env:RUNNER_TEMP 'ghost-warp'
curl.exe --fail --silent --show-error --location --retry 4 --output $zip https://www.nuget.org/api/v2/package/Microsoft.Direct3D.WARP/1.0.23
if ($LASTEXITCODE -ne 0) { throw 'WARP download' }
Expand-Archive -LiteralPath $zip -DestinationPath $path
$file = Join-Path $path 'build/native/bin/x64/d3d10warp.dll'
$sig = Get-AuthenticodeSignature -LiteralPath $file
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { throw 'WARP signature' }
$hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
if ($hash -cne '8B8B327D7C8AFAD4B0AF38A0720B218194947E861D3BF2853BFB79C45D40377D') { throw 'WARP digest' }
Write-Host "Microsoft WARP $hash"
"GHOST_WARP=$file" | Out-File $env:GITHUB_ENV -Encoding utf8 -Append
foreach ($dll in @("$env:WINDIR\System32\d3d10warp.dll", $file)) {
    Write-Host "W3 $dll version $((Get-Item $dll).VersionInfo.FileVersion) SHA256 $((Get-FileHash $dll).Hash)"
}
