param([string]$Kayit,[string]$EskiRuntime,[string]$EskiVarliklar,[string]$YeniRuntime,[string]$YeniVarliklar)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
try {
 Write-Host 'Lemmylevni 1.4.1 — aynı girdilerle NR karşılaştırması'
 Write-Host 'Bu araç oyuna dosya kurmaz. Sekiz kareyi iki ayrı süreçte çalıştırır. Oyun FPS veya XeMFG testi değildir.'
 if(-not $Kayit){$Kayit=Read-Host 'manifest.json içeren kayıt klasörü'}
 if(-not $EskiRuntime){$EskiRuntime=Read-Host 'A çalışma zamanı DLL tam yolu'}
 if(-not $EskiVarliklar){$EskiVarliklar=Read-Host 'A model/varlık klasörü (dlssnr-amd klasörünün üstü)'}
 if(-not $YeniRuntime){$YeniRuntime=Read-Host 'B çalışma zamanı DLL tam yolu'}
 if(-not $YeniVarliklar){$YeniVarliklar=Read-Host 'B model/varlık klasörü (dlssnr-amd klasörünün üstü)'}
 foreach($v in @($Kayit,$EskiRuntime,$EskiVarliklar,$YeniRuntime,$YeniVarliklar)){if(-not(Test-Path -LiteralPath $v)){throw 'Seçilen yollardan biri bulunamadı.'}}
 $out=Join-Path $Kayit ('karsilastirma-'+[guid]::NewGuid().ToString('N'))
 New-Item -ItemType Directory -Path $out | Out-Null
 $a=Join-Path $out 'A';$b=Join-Path $out 'B';$exe=Join-Path $PSScriptRoot 'NR-TEKRAR.exe'
 & $exe $EskiRuntime $EskiVarliklar $Kayit $a
 if($LASTEXITCODE -ne 0){throw 'A tekrarı tamamlanmadı. Karşılaştırma sonucu üretilmedi.'}
 & $exe $YeniRuntime $YeniVarliklar $Kayit $b
 if($LASTEXITCODE -ne 0){throw 'B tekrarı tamamlanmadı. Karşılaştırma sonucu üretilmedi.'}
 $ra=Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $a 'sonuc.json') | ConvertFrom-Json
 $rb=Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $b 'sonuc.json') | ConvertFrom-Json
 if(-not $ra.gpu_executed -or -not $rb.gpu_executed -or $ra.capture_sha256 -cne $rb.capture_sha256 -or $ra.frames.Count -ne 8 -or $rb.frames.Count -ne 8){throw 'İki gerçek GPU tekrarı ve aynı girdi kimliği doğrulanamadı.'}
 $rows=@()
 for($i=0;$i -lt 8;$i++){
  $x=$ra.frames[$i];$y=$rb.frames[$i]
  if($x.input_sha256 -cne $y.input_sha256){throw 'Tekrarların girdileri farklı.'}
  $pa=Join-Path $a "cikti-$i.bin";$pb=Join-Path $b "cikti-$i.bin"
  if((Get-FileHash -Algorithm SHA256 -LiteralPath $pa).Hash.ToLowerInvariant() -cne $x.output_sha256 -or (Get-FileHash -Algorithm SHA256 -LiteralPath $pb).Hash.ToLowerInvariant() -cne $y.output_sha256){throw 'Çıktı özeti eşleşmiyor.'}
  if(($x.texture | ConvertTo-Json -Compress) -cne ($y.texture | ConvertTo-Json -Compress)){throw 'Çıktı biçimleri farklı.'}
  $rows += [ordered]@{kare=$i;bayt_esligi=($x.output_sha256 -ceq $y.output_sha256);A_islem_ms=$x.cpu_wall_ms;B_islem_ms=$y.cpu_wall_ms;A_Fast_istegi=$(if($x.fast_requested_settings){$x.fast_requested_settings}else{'bilinmiyor'});B_Fast_istegi=$(if($y.fast_requested_settings){$y.fast_requested_settings}else{'bilinmiyor'})}
 }
 $report=[ordered]@{kapsam='Aynı NR girdileri; son kompozisyon, oyun FPS ve XeMFG ölçülmedi. CPU süreleri gönderim ve GPU beklemesini birlikte içerir. Sekiz kare hız kıyası için yeterli değildir. A_Fast_istegi ve B_Fast_istegi, her tekrarın istenen Fast ayar anahtarını kayıtla karşılaştırır. Eşleşme aynı işlemenin kanıtı değildir.';ayni_girdiler=$true;kareler=$rows;tum_ciktilar_birebir=(@($rows | Where-Object {-not $_.bayt_esligi}).Count -eq 0)}
 $path=Join-Path $out 'KARSILASTIRMA.json';[IO.File]::WriteAllText($path,($report|ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
 Write-Host "Karşılaştırma tamamlandı: $path"
 Write-Host 'Bayt farkı tek başına görüntünün daha iyi veya daha kötü olduğunu söylemez.'
} catch {Write-Host ('İşlem tamamlanamadı: '+$_.Exception.Message);exit 1}
