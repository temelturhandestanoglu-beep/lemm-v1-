# Lemmylevni 1.1 Base R5 · Space Marine ve Black Ops II

28 Kasım 2026 tarihli rapor · Radeon RX 9070 XT · AMD 26.11.2 · 2560 × 1440

**Space Marine’in son oturumunda NR modeli çalıştı ve XeFG ara kareli sunumları doğruladı.** Black Ops II’de iki ayrı sorun görüldü. İlk oturumda hareket ve derinlik verileri zamanında hazır olmadığında XeFG kapanıp açıldı. İkinci oturumda ANR/DLSSG seçiliyken köprü bağlantısı kesildi ve oyun kendi görüntüsüne döndü.

İncelemede günlükler, ayar ve durum kayıtlarından oluşan toplam 18 dosya ile R5 kaynak kodu kullanıldı. Süreler ilgili sürecin başlangıcından itibaren hesaplandı. Bu arşivleme sırasında oyunlar yeniden çalıştırılmadı.

## Sürüm ve beş ayrı oturum

OptiScaler çekirdeği `1.1 base-r5-lemmylevni` sürümüyle ve `7cb87d4125354a22355b99505aa9195dd85d0245` kaynak kaydıyla eşleşti. Köprünün 64 bit yardımcı programında sürüm kaynağı yoktu. Günlükler, yüklü 32 bit aracının, yardımcı programın ve NR çalışma ortamının dosya özetlerini içermiyor. Kurulumun tamamının paketle birebir eşleştiği doğrulanamadı.

| Oyun ve oturum | Başlangıçtan son gözleme | Bulgular |
|---|---:|---|
| Space Marine · 1 | 100,107 sn | Yerel XeFG bağlamı kuruldu. Normal çıkış. |
| Space Marine · 2 | 328,916 sn | AMD bağdaştırıcısı algılandıktan sonra DLSS-G beklemede kaldı. Başarılı XeFG üretimi doğrulanamadı. Normal çıkış. |
| Space Marine · 3 | 79,787 sn | Yerel XeFG ve NR çalıştı. Normal çıkış. |
| Black Ops II · 1 | 132,139 sn | XeFG seçiliydi. Son bölümde kılavuz verilerinin kabulü ve FG sürekliliği sorunluydu. Süre, son NR işine kadar hesaplandı. |
| Black Ops II · 2 | 11,333 sn | DLSSG çıkışı ve Apex Neural Rendering FG seçiliydi. Köprü `HostLost` durumuna geçti. |

İki durum dosyası son Space Marine oturumu ile ikinci Black Ops II oturumuna ait. Ayar dosyalarındaki sağlayıcı farkı aynı oturumda canlı geçiş yapıldığını kanıtlamıyor.

## Space Marine · XeFG 2× ve NR

XeFG, temel kare başına bir ara kareyi kabul etti. SDK’nın beş ara kareye kadar destek bildirmesi bu oturumda 6× kullanıldığı anlamına gelmiyor. Aşağıda son oturumdan seçilen dört rapor penceresi yer alıyor.

| Rapor sonu | Ara kareli sunum | Toplam sunum | SDK hatası |
|---:|---:|---:|---:|
| 62,779 sn | 115 | 115 | 0 |
| 74,798 sn | 114 | 114 | 0 |
| 76,796 sn | 115 | 115 | 0 |
| 78,802 sn | 117 | 118 | 0 |

Son pencerede tek kareli bir sunum ve bir `too few frames` uyarısı vardı. Hazırlık ve SDK etkinliği doğrulandı. Başlangıçta görülen kılavuz reddi daha sonraki bu sonuçlardan ayrı değerlendirildi. [Intel XeFG geliştirici kılavuzundaki](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md) sunum durumu, kuyruğa gönderilen kareleri bildirir. Monitörde görülen FPS bu kayıttan ölçülemez.

- 78,461 saniyedeki NR sayacında toplam 4.351 çağrı vardı. Bunların 4.248’i gerçek model işi, 102’si kapalı durum, biri atlanan işti. En uzun ardışık atlama bir kareydi.
- Son hareket ve derinlik aktarımı hazırdı. Beklenen ve tamamlanan GPU eşitleme sayaçları 4.349 değerinde buluştu.
- 77,294 saniyede tamamlanmış tek GPU örneği NR için **9,670 ms**, kılavuz hazırlığı için **0,777 ms** gösterdi. XeFG’nin GPU süresi ölçülmedi. Yaklaşık 13 ms CPU beklemesi ayrı bir ölçümdür.
- Bu örnekte F5 kapalıydı. Görüntüdeki parlak kenarlar, hareket izleri ve renk doğruluğu günlüklerden değerlendirilemez.

Üç Space Marine oturumunda da normal çıkış ve yakalanmış ilk aşama istisnası bulunmadığı kaydedildi. Kısa oturumlar uzun süreli kararlılığı göstermiyor.

## Black Ops II · XeFG açıkken kılavuz verilerinin teslimi

İlk oturumda 130,785 saniye civarında GPU eşitleme sayacı 6.890’a ulaşmıştı. Aktarım için 6.891 gerekiyordu. Üretici işi henüz tamamlamadığı için hareket verisi `producer-pending` gerekçesiyle reddedildi. Bu gözlem hareket veya derinlik dokularının hiç üretilmediğini göstermiyor.

R5’te `FinishExport` kareyi, kaynağı, nesli ve GPU işinin tamamlandığını denetliyor. Doğrulama başarısız olduğunda hareket ve derinlik verileri birlikte kullanımdan çıkarılıyor. `dx11_with_dx12_sc.cpp` içindeki uygunluk koşulu sağlanmayınca XeFG kapanıyor. Geçerli veri geldiğinde `EvaluateState` yeniden etkinleştiriyor.

| Açma işleminden sonra | Sonuç |
|---:|---|
| 0 ms | `SetEnabled(true)` başarılı. |
| 20,537 ms | Hareket ve derinlik hazır görünmedi. Aşama `LowConfidence` oldu. |
| 20,560 ms | `SetEnabled(false)` başarılı. |

Aynı döngü yaklaşık yarım saniye sonra tekrarlandı. Açma işlemi başarıyla sonuçlandıktan sonra uygunluk kayboldu. Geçerli girdilerle geçmişi sıfırlamak ile FG’yi tümüyle kapatmak farklı sonuçlar doğurabilir. Eksik ya da eski kaynakları SDK’ya teslim etmek güvenli olmaz.

### Sayaçlar nasıl okunmalı?

130,889 saniyede biten 91 sunumluk pencerede üç tek kareli sunum görüldü. Diğer 88 sunum hazırlıksızdı veya sonuçları kareyle eşleştirilemedi. Ara kareli olduğu doğrulanabilen sunum ve SDK hata sayısı sıfırdı. Bu 88 sunumun gerçek üretim sayısı bilinmiyor.

`FG_Hooks.cpp`, gözlem ile sunumu eşleştiremeyince sorgu sonucunun yerine `ERROR_UNINITIALIZED` değerini yazabiliyor. Dolayısıyla `-3` tek başına SDK çağrısının hata verdiğini göstermiyor. Aynı bölümde NR’nin gerçek model iş sayacı 2.920’den 3.005’e yükseldi. Son kare hazırlama sayacı 3.061’e ulaştı.

Kılavuzlu NR yolunda önceki ve güncel GPU işi yaklaşık 16 ms’lik ortak bekleme süresini paylaşabiliyor. Köprü iletişiminin 200 ms sınırı ayrıca uygulanıyor. `LowConfidence` genel uygunluk kaybında da yazılabildiği için bu verilerle F5 kalite eşiği hakkında karar verilemez. Oturumda F5’in etkin olup olmadığı bilinmiyor.

## Black Ops II · ANR/DLSSG ve köprü kaybı

İkinci oturumda sağlayıcı Apex Neural Rendering FG, çıkış DLSSG idi. Aşağıdaki çizelge bu oturumun kendi başlangıcını esas alıyor.

| Geçen süre | Olay |
|---:|---|
| 10,141 sn | Bağlantı hazır duruma geldi. |
| 10,702 sn | İlk görüntü aşaması hazırlandı. İletişim beklemesi 547,954 ms sürdü. |
| 10,875 sn | İlk kare yanıtı geldi. İletişim beklemesi 168,205 ms sürdü. |
| 10,957 sn | Üçüncü kare yanıtını yeni bir yanıtın hazır olmadığı bilgisi izledi. |
| 10,974–10,975 sn | Mochizuki oturumu hazırlandı ve ağ derlemesi başladı. |
| 11,017 sn | Görüntü katmanı FG’yi etkin gösterdi. |
| 11,112 sn | Son OptiScaler kaydı yazıldı. |
| 11,333–11,334 sn | Köprü bağlantısı koptu. Paylaşılan kare karantinaya alındı. Yardımcı sürecin sonlandırılması istendi ve yeniden başlatmaya kadar oyun görüntüsüne dönüldü. |

**İlk arızanın nedeni belirlenemedi.** `dx9_exchange.h` gönderim hatası, bağlantının kapanması, süre aşımı, yanıt biçimi veya kimlik uyuşmazlığı ve geçersiz tamamlanma zamanını aynı sonuca indirgiyor. Köprü bu durumlarda yardımcı süreci kendisi sonlandırabiliyor. Kaydın aniden bitmesi, oyunun ya da yardımcı sürecin kendiliğinden çöktüğünü kanıtlamıyor.

İlk geçerli kare onayına kadar 30 saniye tanınıyor. Sonraki sunumlarda 75 ms erken uyarı ve 200 ms kesin sınır uygulanıyor. Bunlar ilgili çağrıdaki önceki yanıtın alınmasını, görüntü yakalamayı ve yeni gönderimi kapsıyor. Başlangıçtaki iki bekleme süresini toplamak bu sınırın aşıldığını göstermez.

İlk iletişim onayı, NR modelinin hazır olduğunu garanti etmiyor. Vulkan oturumu hazırlandıktan sonra model ayrı iş parçacığı ve kuyrukta derleniyor. İkinci oturumda ilk ACO önbellek kaydına dahi ulaşılamadı. Bu nedenle köprü kaybını derleme süresine bağlamak mümkün değil.

İki FFX Denoiser sağlayıcı hatasından ve Streamline uyarılarından sonra yükleme ilerledi. Kare sayacı sıçramaları da tek başına çökme nedeni göstermiyor.

## NR hazırlığı ve önbellek

Her iki oyunda da `CC_SILVER_AARDWOLD_OPTIMIZED`, Fast düzeyi 2, tek gerçek model geçişi ve sıfır ek ısınma geçişi kaydedildi. İncelenen tek NR ayar dosyasındaki `Layers=0`, Quality/FP8 düzeyine karşılık geliyor. İki kurulumun tüm ayarlarının veya bütün işlemlerin sayı biçiminin aynı olduğu doğrulanamadı.

| Ölçüm | Space Marine | Black Ops II · ilk oturum |
|---|---:|---:|
| İlk ağ hazırlığı | 51,6 sn | 54,2 sn |
| Çekirdek grafik işlem hatlarının hazırlanması | 49,27 sn | 49,80 sn |
| İlk ACO önbellek kaçırma sayısı | 36 | 36 |
| Sonraki hazırlıklar | 1,9 / 1,9 / 1,9 / 2,2 / 1,9 sn | İkinci başlangıç yarım kaldı |
| Sonraki ACO önbellek isabetleri | 5 × 36 = 180 | Bilinmiyor |
| Başlangıçta kullanılabilir bellek | 9.572 MB | 13.113 MB |

Ağ hazırlığı ile grafik işlem hattı zamanlayıcıları örtüşebildiğinden süreler toplanmadı. Space Marine’de sonraki hazırlıklarda önbellek kullanımı doğrulandı. İlk Space Marine hazırlığı için yaklaşık 2.440 MB gerekti. Açık bir bellek tükenmesi, model eksikliği, tahsis ya da Vulkan gönderim hatası görülmedi. Başlangıç örnekleri uzun süreli bellek sızıntısını dışlamıyor.

İki kayıtta da dönüşümlü işleme kapalı olduğundan ilgili hareket ve derinlik sayaçları sıfır göründü. Başka satırlarda tam çözünürlükte hareket vektörlerinin örneklendiği doğrulandı. İş gönderimi ve GPU’da işin tamamlanması ayrı olaylardır.

## Tanı kayıtlarının sınırları

- **Yerel XeFG görünürlüğü.** Space Marine’de 115 sunumun 115’i ara kareliyken RTXMFG durum dosyası aynı süreçte etkin üretim göstermedi. Genel durum dosyası yerel XeFG sayımlarını eksik yansıtabiliyor.
- **Sürüm etiketi.** R5 kaynak ağacında `lemmy_settings.hpp` içinde R2 etiketi kalmıştı. NR başlığında R2 görülmesi eski paketin yüklendiğini tek başına göstermiyor.
- **Dosya yolu uyarısı.** UTF-8 yerel ayar uyarısından sonra model yine hazırlanabildi. Türkçe karakter içeren yollar bu oturumla doğrulanmadı. Uyarı ile köprü kaybı arasında nedensel bağ kurulamadı.

İlk raporda iletişim arızalarını ayrı nedenlerle kaydetmek, ham SDK sonucunu kare eşleştirmesinden ayırmak ve ilk onaydan model hazırlığına geçişi sınamak önerildi. `host_deadline103` testlerinde kısmi aktarım, yanlış kimlik ve bağlantı kaybı kapsanıyordu. İlk kare onayı alındığında hazırlığın sürdüğü birleşik geçiş için 74, 76, 199 ve 201 ms sınır örnekleri ayrıca önerildi. Bu raporda bu testler yeniden çalıştırılmadı.

**Sonuç sınırı.** Kayıtlar R4 ile eş koşullu bir hız karşılaştırması, bütün oyunlarda kararlılık veya F5’in tüm geçişlerde çalıştığı sonucunu desteklemiyor. R5’e ait bu gözlemler daha yeni sürümlerin davranışını belirlemiyor.
