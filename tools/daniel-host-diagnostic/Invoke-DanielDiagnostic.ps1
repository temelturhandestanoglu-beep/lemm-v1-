#requires -Version 5.1
[CmdletBinding()]
param(
    [string]$HostPath='',
    [string]$ResultRoot='',
    [ValidateRange(1,120)][int]$TimeoutSeconds=120
)

$ErrorActionPreference='Stop'
Set-StrictMode -Version 2.0
Import-Module (Join-Path $PSScriptRoot 'DanielDiagnostic.psm1') -Force

$hostSha='5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b'
$utf8=New-Object Text.UTF8Encoding($false)
if (-not $ResultRoot) { $ResultRoot=Join-Path $PSScriptRoot 'Sonuclar' }
$ResultRoot=[IO.Path]::GetFullPath($ResultRoot)
$runName=[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [Guid]::NewGuid().ToString('N')
$runDirectory=Join-Path $ResultRoot $runName
try { [void][IO.Directory]::CreateDirectory($runDirectory) }
catch { Write-Error ('Sonuç klasörü oluşturulamadı: ' + $_.Exception.Message) -ErrorAction Continue; exit 6 }
$stdoutPath=Join-Path $runDirectory 'stdout.txt'
$stderrPath=Join-Path $runDirectory 'stderr.txt'
[IO.File]::WriteAllText($stdoutPath,'',$utf8)
[IO.File]::WriteAllText($stderrPath,'',$utf8)
$supported=[Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT -and
           [Environment]::Is64BitOperatingSystem -and [Environment]::Is64BitProcess
$assessment=Get-DanielProbeAssessment -StdoutPath $stdoutPath -StderrPath $stderrPath -ExitCode $null -OsSupported $supported
$identity=[ordered]@{
    verified_utc=$null; expected_host_sha256=$hostSha; requested_host_path=$HostPath
    metadata_sha256=$null; host=$null; source_probe=$null; executed_probe=$null
    template_ini_sha256=$null; wrapper_sha256=$null; module_sha256=$null
}
$report=[ordered]@{
    schema_version=1; tool='Lemmylevni Daniel bağımsız ön kontrol'; main_package=$false
    started_utc=[DateTime]::UtcNow.ToString('o'); finished_utc=$null
    run_directory=$runDirectory; probe_started=$false; process=$null; assessment=$assessment
    expected_protocol='LEMMYLEVNI_PROBE_JSONL_V1'
    configuration=[ordered]@{ prepared_path=$null; actual_read_path=$null; actual_read_status='unknown'; hook_isolation='unknown' }
    side_effects=[ordered]@{ wrapper_game_settings_written=$false; wrapper_registry_written=$false; host_side_effects='unknown'; automatic_upload=$false }
}
$wrapperExit=5
if ($supported) {
    $wrapperExit=2
    try {
        $metadataPath=Join-Path $PSScriptRoot 'probe-build.json'
        $metadata=Read-DanielBuildMetadata -Path $metadataPath
        $identity.metadata_sha256=Get-DanielFileSha256 -Path $metadataPath
        $probePath=Join-Path $PSScriptRoot $metadata.probe_filename
        $identity.source_probe=Test-DanielArtifact -Path $probePath -ExpectedSha256 $metadata.probe_sha256 -ImageKind Exe
        if (-not $identity.source_probe.valid) { throw ('Probe doğrulaması başarısız: ' + $identity.source_probe.reason) }

        if (-not $HostPath) {
            $localHost=Join-Path $PSScriptRoot 'neuralhub_host.dll'
            if ([IO.File]::Exists($localHost)) { $HostPath=$localHost }
            else {
                Add-Type -AssemblyName System.Windows.Forms
                $dialog=New-Object Windows.Forms.OpenFileDialog
                try {
                    $dialog.Title='NeuralHub 0.9 pre3 neuralhub_host.dll dosyasını seç'
                    $dialog.Filter='NeuralHub host (neuralhub_host.dll)|neuralhub_host.dll|DLL dosyaları (*.dll)|*.dll'
                    $dialog.CheckFileExists=$true
                    $dialog.Multiselect=$false
                    $dialog.InitialDirectory=$PSScriptRoot
                    if ($dialog.ShowDialog() -ne [Windows.Forms.DialogResult]::OK) { throw 'Host dosyası seçilmedi.' }
                    $HostPath=$dialog.FileName
                } finally { $dialog.Dispose() }
            }
        }
        $HostPath=[IO.Path]::GetFullPath($HostPath)
        $identity.requested_host_path=$HostPath
        $identity.host=Test-DanielHostInput -Path $HostPath
        if (-not $identity.host.valid) { throw ('Host doğrulaması başarısız: ' + $identity.host.reason) }
        $template=Join-Path $PSScriptRoot 'neuralhub.ini'
        if (-not [IO.File]::Exists($template)) { throw 'Paketin neuralhub.ini şablonu eksik.' }

        $probeCopy=Join-Path $runDirectory 'DanielHostProbe.exe'
        Copy-Item -LiteralPath $probePath -Destination $probeCopy -ErrorAction Stop
        $identity.executed_probe=Test-DanielArtifact -Path $probeCopy -ExpectedSha256 $metadata.probe_sha256 -ImageKind Exe
        if (-not $identity.executed_probe.valid) { throw ('Çalıştırılacak probe kopyası doğrulanamadı: ' + $identity.executed_probe.reason) }
        $iniPath=Join-Path $runDirectory 'neuralhub.ini'
        Copy-Item -LiteralPath $template -Destination $iniPath -ErrorAction Stop
        $identity.template_ini_sha256=Get-DanielFileSha256 -Path $iniPath
        $report.configuration.prepared_path=$iniPath
        $logDirectory=Join-Path $runDirectory 'probe-logs'
        [void][IO.Directory]::CreateDirectory($logDirectory)
        $identity.verified_utc=[DateTime]::UtcNow.ToString('o')
        Write-Host ('Dosya kimlikleri doğrulandı. Bağımsız başlangıç kontrolü çalışıyor (probe zaman aşımı: ' + $TimeoutSeconds + ' saniye).')
        $process=Invoke-DanielProbeProcess -ProbePath $probeCopy -HostPath $HostPath -LogDirectory $logDirectory `
            -RunDirectory $runDirectory -StdoutPath $stdoutPath -StderrPath $stderrPath `
            -ExpectedProbeSha256 $metadata.probe_sha256 -ExpectedHostSha256 $hostSha -TimeoutSeconds $TimeoutSeconds
        $report.process=$process
        $report.probe_started=$process.started
        $assessment=Get-DanielProbeAssessment -StdoutPath $stdoutPath -StderrPath $stderrPath -ExitCode $process.exit_code `
            -TimedOut $process.timed_out -StartError $process.start_error -LogsComplete $process.logs_complete `
            -OutputTruncated $process.output_truncated
        $report.assessment=$assessment
        $wrapperExit=3
        if ($assessment.accepted) { $wrapperExit=0 }
        elseif ($assessment.status -eq 'timeout') { $wrapperExit=4 }
    } catch {
        if ($report.probe_started) { $assessment.status='controller_error'; $wrapperExit=6 }
        else { $assessment.status='input_rejected'; $wrapperExit=2 }
        $assessment.accepted=$false
        $assessment.errors=@($_.Exception.Message)
        $report.assessment=$assessment
    }
}
try {
    $identity.wrapper_sha256=Get-DanielFileSha256 -Path $PSCommandPath
    $identity.module_sha256=Get-DanielFileSha256 -Path (Join-Path $PSScriptRoot 'DanielDiagnostic.psm1')
    $report.finished_utc=[DateTime]::UtcNow.ToString('o')
    $systemInfo=Get-DanielSystemInfo
    Write-DanielReportFiles -RunDirectory $runDirectory -Report $report -InputIdentity $identity -SystemInfo $systemInfo
    $zipPath=Join-Path $ResultRoot ('Daniel-On-Kontrol-' + $runName + '.zip')
    $null=Export-DanielReportZip -RunDirectory $runDirectory -Destination $zipPath
    Write-Host ''
    Write-Host ('Durum: ' + $report.assessment.status)
    Write-Host 'Bu sonuç oyun/MFG/FPS testi değildir.'
    Write-Host ''
    Write-Host 'PAYLAŞILABİLİR RAPOR ZIP DOSYASI:'
    Write-Host $zipPath
    Write-Host ('Okunacak rapor: ' + (Join-Path $runDirectory 'SONUC.txt'))
} catch {
    Write-Error ('Rapor paketlenemedi. Ham sonuç klasörü: ' + $runDirectory + '. Hata: ' + $_.Exception.Message) -ErrorAction Continue
    exit 6
}
exit $wrapperExit
