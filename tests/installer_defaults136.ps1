param([string]$Source,[string]$Output)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
[IO.Directory]::CreateDirectory($Output)|Out-Null
$p=Join-Path $Output 'dlssnr-amd.ini'
[IO.File]::WriteAllText($p,"[Network]`nOptimized = 0`n",[Text.UTF8Encoding]::new($false))
H024-OptimizedDefault $Output
$t=[IO.File]::ReadAllText($p)
if(-not $t.Contains('Optimized = 1') -or -not $t.Contains('; Optimized varsayilani: 1')){throw 'İlk yükseltme varsayılanı korunmadı.'}
[IO.File]::WriteAllText($p,$t.Replace('Optimized = 1','Optimized = 0'),[Text.UTF8Encoding]::new($false))
H024-OptimizedDefault $Output
if(-not ([IO.File]::ReadAllText($p)).Contains('Optimized = 0')){throw 'Kullanıcının sonraki tercihi değiştirildi.'}
[IO.File]::WriteAllBytes($p,[byte[]]@(255,254,128))
H024-OptimizedDefault $Output
if(([IO.File]::ReadAllBytes($p) -join ',') -ne '255,254,128'){throw 'Geçersiz kodlama değiştirildi.'}
Remove-Item -LiteralPath $p
H024-OptimizedDefault $Output
if(Test-Path -LiteralPath $p){throw 'Olmayan ayar dosyası oluşturuldu.'}
Write-Host 'PASS: 1.3.5 Optimized ilk yükseltme, kullanıcı seçimi, bozuk kodlama ve eksik dosya korundu.'
