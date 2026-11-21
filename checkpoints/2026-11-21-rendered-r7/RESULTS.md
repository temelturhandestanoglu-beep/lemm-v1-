# R7 sonuç ve karar kaydı — 21 Kasım 2026

## Yeni kanıt

R4 görüntü üreten üretim kodu gövdelerini çalıştırıyordu; R6 art arda kaynak bırakma ve yeniden oluşturmayı sınamıştı. R7 iki davranışı aynı Windows/WARP akışında çalıştırdı. A'nın yalnız swapchain'i değil, bütün sahip olunan kaynakları bırakan C++ nesnesi de yok edildi; B'nin devamı bundan sonra gözlendi.

Son koşu [44894733399](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44894733399) başarılıdır. Kaynak CI `5c387b7cf2886889283a128d6db16fbd41ff0275`, üretim pin'i `0682aaf702b94386e37fbe94720b37cd69c7f7ad`. MSVC 14.52.37029.0, Windows SDK 10.0.26100.0, Windows 2025 koşucusu ve WARP kullanıldı.

Kısa test 582, uzun oturum 82.490 sıralı olay içerir. Uzun oturumun 1.803 döngüsünün tamamı şartnameden bağımsız olarak yeniden sayıldı: A 3154, B 2854 grup; toplam 6008 kaynak ve 17577 sentetik ara görüntü. Görüntü sunumları 23585; 1954 TEST çağrısı ile toplam 25539 native Present. Ayrıca 1954 kilit reddi native Present'e ulaşmadı. A 901, B 601 kez boyut değiştirdi. A 451 ayrı nesne ömrü geçirdi; tek B nesnesi 450 A yıkımından sonra üretime devam etti.

| Çarpan | Uzun oturum grup sayısı |
| --- | ---: |
| 2× | 1.021 |
| 3× | 1.471 |
| 4× | 1.472 |
| 5× | 1.022 |
| 6× | 1.022 |

On tam PPM görüntüsü piksel piksel doğrulandı. Diğer görüntülerde kayıt kimlikleri, örnek pikseller, ara kare indeksi, kaynak/çıktı eşleşmesi, fence tamamlanması ve iki tampon dönüşü sınandı. Bu, bütün 23585 görüntünün bütün piksellerinin tek tek karşılaştırıldığı iddiası değildir.

## Süreler

İlk ve son tamamlanan döngü arası 307,653600 saniyedir. İlk döngüden sonraki grup işlerinin toplamı 300,083856 saniye, bütün grupların toplamı 300,106518 saniyedir. Süreç 307,738 saniyede exit 0 ile kapandı. Önceki döngüde ilk döngü sonrası iş 299,802156 saniyeydi; son döngü ilk uygun durma noktasıdır.

| Uzun oturum ölçümü | Ortanca | p99 | En yüksek |
| --- | ---: | ---: | ---: |
| Kare grubunun işi | 46,662 ms | 139,818 ms | 194,104 ms |
| Ardışık grup tamamlanmaları arası | 47,265 ms | 139,872 ms | 194,130 ms |
| Görüntüye ait native Present çağrısı | 0,135 ms | 0,530 ms | 42,886 ms |

p99, sıralanmış gözlemlerde `ceil(0.99*n)` sırasıdır. Grup aralıkları boyut değişimi ve kaynak ömrü işlemlerini içerebilir. TEST çağrıları son satırdaki süre kümesine dahil edilmedi. Her grupta 50 ms altında kalınmadı. WARP yazılım çizimi, D3D12 kopyaları, geri okumalar ve beklemeler bu ölçümlere dahildir; gerçek AMD oyun performansı değildir.

## Bulunan test sorunları ve düzeltmeler

Yerel inceleme Python yardımcı çağrısının kendi fonksiyonuna dönmesini ve smoke üst zaman sınırının hata kaydını kesebilmesini yakaladı. Windows'a gönderilmeden önce fonksiyon adı ve 180 s çocuk / 5 dk üst adım sınırı düzeltildi. Doğrulayıcıya en az300s doğrulanmış grup işi, canlı zincirler arasında farklı komut listesi/doku kimlikleri ve tek Present'in olay aralığıyla tutarlı süre koşulu eklendi.

| Deneme | CI sonucu | Gözlenen neden |
| --- | --- | --- |
| [44894137586](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44894137586) | Başarısız | İki Python Application sonucu tek komut adı gibi kullanıldı; MSVC/native çalışmadı. İlk Application açıkça seçildi. |
| [44894269227](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44894269227) | Başarısız | Build başarılı, native smoke exit 0 / 2,938 s. Oracle, cihaz sonrası DXGI denied 709 → 0 düşüşünü belgelenmemiş monotonluk varsayımıyla reddetti. |
| [44894733399](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44894733399) | Başarılı | Build, smoke, 300 s ölçülmüş grup işi ve kanıt dışa aktarımı geçti. |

İkinci deneme geçmişte başarısız kalır. Sonraki oracle ile onun değişmemiş smoke kaydı yerelde ayrıca denetlendi; bu, Windows CI sonucunu geriye dönük başarılı yapmaz.

Son sürümde eski R4 oracle 13 test, R6 oracle 14 olumsuz kontrol, R7 oracle 17 test ve kanıt araçları 5 test geçti. Bağımsız inceleme gerçek smoke izinin SHA256 değeri yeniden hesaplanan dört bozulmuş kopyasını reddetti: son gruba 2 s ekleme, B'nin A'nın canlı komut listesini kullanması, önceki nesli gösteren sentetik piksel ve kapanış sonrası discarded=1. Asıl 28 kanıt dosyasının özetleri önce/sonra değişmedi.

## Tanı sınırı

Tüm zincirler yok edildikten sonra ve cihaz hâlâ yaşarken D3D12 canlı ciddi hata sayısı, ciddi depolanmış mesajlar ve kapasite nedeniyle kayıp sıfırdır. DXGI'de aynı sınırda ciddi hata/kayıp sıfırdır. Kısa testte 747, uzun oturumda 95049 filtre dışı ileti sayılmıştır. Son cihaz bırakılmasından sonra DXGI denied 0 görülür.

Microsoft belgeleri D3D12 bilgi kuyruğunun cihazdan alındığını ve DXGI_DEBUG_ALL kapsamının üreticileri kapsadığını açıklar; cihaz ömrü sınırından sonra bu sayaçların geçmişi koruyan monoton bir arşiv olduğunu belirtmez. Düşüşün iç mekanizması ölçülmedi. Bu nedenle cihaz sonrası okuma ayrı bir anlık görüntüdür; son bırakma aralığındaki tüm D3D12 iletilerinin gözlendiği iddia edilmez. Önceki ciddi hata/kayıp koşulları korunmuştur.

Kaynaklar: [ID3D12InfoQueue](https://learn.microsoft.com/en-us/windows/win32/api/d3d12sdklayers/nn-d3d12sdklayers-id3d12infoqueue), [DXGI_DEBUG_ID](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/dxgi-debug-id), [Denied counter](https://learn.microsoft.com/en-us/windows/win32/api/dxgidebug/nf-dxgidebug-idxgiinfoqueue-getnummessagesdeniedbystoragefilter).

## Korunan kapsam

Üretim kodu, Mochi NR, ANR B20, XeMFG, Daniel'in özel host/modeli ve kullanıcı ayarları değiştirilmedi. Eklenenler test, doğrulama, rapor ve kanıt dosyalarıdır. Bu çalışma tam OptiScaler ürününü veya kullanıcının fiziksel oyun sistemini çalıştırmış değildir. Windows 11/RX 9070 XT ve gerçek modelle görüntülenmiş ara kare kabulü tamamlanmadan yeni ürün ZIP'i, release veya final ilanı yoktur.
