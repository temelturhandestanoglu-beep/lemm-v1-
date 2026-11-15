# Lemmylevni 1.6.1 — tam ana paket

Bu ZIP tam kurulum paketidir. Mevcut 1.6.0 kurulumu yükseltilebilir; yeni kurulum da desteklenir.

1. Oyunu ve ona bağlı OptiScaler işlemlerini kapat. ZIP'in tamamını bir klasöre çıkar.
2. `KUR.bat` dosyasını çalıştır ve oyunun ana EXE dosyasını seç. Black Flag için oyun klasöründeki `AC4BFSP.exe` dosyasını kullan. Mevcut kurulumda aynı modla devam et.
3. Oyunu aç. ANR ve XeMFG seçimi mevcut menüden yapılır. Önceki kurulum sürümüne dönmek için oyunu kapatıp `GERI-AL.bat` dosyasını kullan. Tam kaldırma `KALDIR.bat` ile yapılır.

Komut satırından aynı ana kurucu:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target "D:\Oyunlar\Black Flag\AC4BFSP.exe" -Action install -Mode auto
```

Kurucu oyun EXE'sini ve mimarisini doğrular; 32 bit oyunun x86 proxy dosyası oyun köküne, 64 bit host ve çekirdek `OptiScaler64` klasörüne kurulur. Gerekli önkoşullar ve bileşenler tam paketteki doğrulanmış kurucu tarafından yönetilir. Yükseltme geçmişi önceki dosyaları geri almayı sağlar. Mevcut INI ve model dosyaları korunur.

1.6.1'de pipelined DXGI hostundaki gereksiz XeLL beklemesi ile kare kaydı birlikte düzeltilir; açık FPS sınırları korunur. ANR, geçici kılavuz kaybında eski kareyi kullanmadan duraklar ve güncel veri kabul edildiğinde devam eder. F5 yeniden başlatma/ölçüm düzeltmeleri de bu kaynak ağacındadır. x86 DXGI proxy, MSAA derinlik örneklerinin en yakın örtülü örneğini seçen mevcut kaynaktan yeniden derlenir.

V-Sync, FlipQueue, F5/NR seçenekleri, model ve çarpan kullanıcı ayarları kurulum sırasında yeniden seçilmez. Tanı kaydı için menüde MFG telemetrisini açabilir veya mevcut INI'de `[Menu] MfgTelemetryEnabled=true` kullanabilirsin; kurucu yükseltmede bu değeri zorla değiştirmez. Paket varsayılan INI'si de korunmuştur.

Bu sürüm için fiziksel RX 9070 XT üzerinde oyun/ekran FPS artışı, giriş gecikmesi veya ghosting başarısı burada doğrulanmadı. CPU, derleme ve kurulum testleri oyun performansı garantisi değildir. `OLCUM.md` sınırları; `BUILD-INFO.json`, `TEST-SONUCLARI.json` ve `installer/release-manifest.json` gerçek kaynak/derleme ve dosya kimliklerini kaydeder.
