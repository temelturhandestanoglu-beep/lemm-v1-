$ErrorActionPreference='Stop'
python tests/latency-recovery/Log.py
if ($LASTEXITCODE) {exit 1}
$option=Resolve-Path 'tools/latency-release/Ozet.ps1'
# The packaged script carries a UTF-8 BOM for Windows PowerShell 5.1.
[IO.File]::WriteAllText("$PWD\Recorder.ps1",[IO.File]::ReadAllText($option.Path),[Text.UTF8Encoding]::new($true))
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$PWD\Recorder.ps1" -Csv "$PWD\XeFG-pressure.csv"
if ($LASTEXITCODE) {exit 1}
$file=Get-Item 'XeFG-pressure.ozet-*.txt'
$summary=[IO.File]::ReadAllText($file.FullName)
foreach($expected in 'Eşleşmeyen 5000 ','geçersiz 1 ','Eşleşen kare 5120 ','Başarısız 0 ') {
    if (!$summary.Contains($expected)) {throw "Did not recover: $expected"}
}
Write-Host 'Recovered all 5120 pairs after 5000 orphan records and classified one truncated row'
