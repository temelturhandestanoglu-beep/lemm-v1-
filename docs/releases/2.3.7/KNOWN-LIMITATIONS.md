# 2.3.7 doğrulama ve sağlayıcı sınırları

Paketin `final` etiketi sürüm kimliğidir. Fiziksel RX 9070 XT, oyun motoru,
sürücü, görüntü kalitesi, FPS ve gecikme için ayrı ölçüm gerekir. CPU
regresyonları, sanal aygıtlar ve PowerShell kurulum matrisi yalnız çalıştırılan
yolları kapsar.

Eski oyun FSR final-image yolu yakalanan renk, gerçek sahne derinliği ve
görüntüden tahmin edilen hareketi kullanır. Gerçek derinlik yoksa FSR dispatch
yapılmaz. Hareket vektörleri oyun motorundan alınmış nesne hareketi değildir;
kamera değerleri yapılandırılmıştır, jitter uygulanmaz ve HUD son görüntünün
içindedir. Bu sınırlamalar ghosting ve ayrıntı kararlılığını etkileyebilir.

Etkin legacy FSR yolu D3D11→D3D12 interop ve bu yola gelen 32-bit köprü
kareleridir. Doğrudan 64-bit D3D9, native D3D12 ve Vulkan için aynı genel
FSR yolunun uygulandığı iddia edilmez. Ayrı native yükseltici ve NR/FG yolları
korunur. FSR seçeneği ve oyun/çıktı çözünürlüğü kendiliğinden değiştirilmez.

FSR 4.1.2 sağlayıcısı uygun runtime'da bulunmalı ve girdi kaynakları kabul
edilmelidir. Girdi/sorgu reddinde mevcut görüntü veya seçilmiş düz ölçekleme
korunur. Kısmi dispatch hatasında FSR, seçenek kapatılıp açılana kadar kilitli
kalır; yarım GPU komutları gönderilmez. Temiz sonraki NR/FG yolu korunur.

Native Windows WARP, yazılımsal D3D12 doğrulama sağlar. 2.3.7 legacy FSR
fixture'ı tam Stage/runtime kaynaklarını, gerçek shader çizimini, kaynak
geçişlerini, GPU readback'i ve debug layer'ı çalıştırır. AMD SDK sınırındaki
kontrollü test sağlayıcısı model çıkarımı yapmaz. Fiziksel RX 9070 XT/oyun,
zamansal görüntü kalitesi veya FPS kazanımı bu sonuçtan çıkarılmaz.

Önceki Daniel ilk Present denemesi host'un başlangıç ve kuyruk keşfi yolunu
sınamıştı. Kullanıcı 24 Kasım 2026'da Daniel NR'nin çalıştığını bildirdi;
sonraki sorun Opti'deki ayar değişikliklerinin iletilmemesidir. Bu düzeltme
o iletimi ele alır. Eksik ağ telemetrisi modelin çalışmadığı sonucunu vermez.
F5/FG performans sorunlarının tümü bu ayar düzeltmesiyle kapanmış sayılmaz.
Mochizuki ve Daniel sonuçları birbirinin model başarı kanıtı olarak kullanılmaz.

Daniel'in exact 0.10.0-pre.1 hostunda INI değişikliklerini sunum döngüsünden
okuyan ve dört ayarı NR parametrelerine taşıyan yol statik olarak doğrulandı.
Normal sayaç her 121 uygun girişte yeniler; bu 121 üretilmiş kare veya sabit
süre garantisi değildir. Canlı iletim başarısı, fiziksel GPU'nun yeni ayarı
uyguladığının ölçümü değildir. Kaliteye bağlı pipeline hazırlığı NR'yi geçici
olarak durdurabilir. Mevcut renk koruması ve diğer dış görüntü kontrolleri kendi
yol/renk/kılavuz koşullarına tabidir; dört iç model ayarıyla eşdeğer değildir.

Kurucu, NVIDIA NR model kaynağını ithalat için arşivde tutar. Mevcut Daniel model
ve runtime dizinleri kullanıcı tarafından yönetilir. İçe aktarma ve etkin
motor seçimi için `DANIEL-KURULUM.md` dosyasına bakın.
