# 1.6.1 doğrulama kapsamı

Bu tam paket 1.6.0'ın doğrulanmış bağımlılıklarını korur. Yeni x64 çekirdek ve x86 DXGI proxy ayrı derleme raporlarıyla tanımlanır. Host, D3D9/OpenGL proxy, NR runtime, ANR/XeFG/XeLL, Streamline, önkoşullar ve model/şader varlıklarının devralınan hashleri ve kaynak kökenleri korunur.

XeLL testi hedef hostta 1200 kare boyunca 0 SDK sleep ve 2400 korunmuş marker doğrular; 17 hedef dışı koşul, etkin legacy FPS sınırı, wrap ve normal beklemeye dönüş ayrıca sınanır. ANR testleri geçici/uzun kılavuz kaybı, güncel veri kabulü ve SDK/fence hatalarını kapsar. Gerçek sonuç sayıları `TEST-SONUCLARI.json` içindedir.

Ana PowerShell kurucusu gerçek paket baytlarıyla, çalıştırılmayan sahte x64/x86 oyunlarda sınanır: yeni kurulum, yükseltme, tekrar kurulum, yükseltmeyi geri alma, kaldırma ve bozuk/eksik core/runtime/SR/host/DXGI proxy reddi. Model dosyaları ve kullanıcı INI değişiklikleri yükseltme/geri alma sırasında korunmalıdır.

Fiziksel oyun, GPU veya ekran FPS ölçümü yapılmadı. SDK kuyruğuna giren kare sayısı ekran FPS'si değildir; CPU kayıt süresi GPU maliyeti değildir. Kaynak FPS artışı ya da görüntü sorununun bütünüyle çözüldüğü iddia edilmez. Önceki ölçüm/kurulum kayıtları `Tarihsel/1.6.0` altında saklanır.
