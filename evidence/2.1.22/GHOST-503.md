# Silver Optimized için hareket izi azaltma (#503)

## Kullanım ve kapsam

**NR → Gelişmiş → Mochizuki → Zamansal → Hareket izi azaltma (#503)** varsayılan olarak kapalıdır. Kaydedildiğinde `[DlssNr]` altında `MochizukiGhost503=true` yazılır. Kapatarak kaydetmek anahtarı siler. Kurulum INI dosyası, Sade 2,00, gecikme seçenekleri ve model seçimi değişmez. Kapalıyken bu işlem için GPU gönderimi ve ilk doku tahsisi yoktur.

[Janblade değişikliğinin](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/commit/10308579f256f39e4fc735828cc4c8f4e40c5567) hareket ve yüzey sürekliliği testi OptiScaler'ın D3D12 aşamasına uyarlandı. [İlk araştırma](DENEYLER.md) Superior işaretleyicisini ölçmüştü. Silver kendi geçmişini ve ağırlıklarını korur. Superior motoru, #502 yaş değişikliği ve ilave model dosyası eklenmedi.

## Kare seçimi

- Ana uygulama x64 çalışma zamanından yalnızca uygun karede model doğrulaması ister. Eski sürümlerde kullanılmayan dört baytın anlamı özellik bitiyle belirlenir. Önceki adres alanlarının konumları ve toplam boyut aynıdır. Yetenek biti olmayan DLL ile işlem atlanır.
- Çalışan ağın isteğe uyması, gerçekten Silver Optimized olması, NR ve modelin uygulanması, zamansal geçmiş, hareket ve gerçek derinlik gerekir. Standart modele geri dönüşte veya eski ağ kullanılarak yeni model hazırlanırken çalışmaz.
- Doğrulanmamış hareket ölçeği, sahne kesimi, sentetik Present derinliği, uyumsuz kılavuz, değişken merkez çözünürlüğü ve geçmişten kırpılmış kareler elenir. Kesintiden sonraki ilk uygun kare yalnızca geçmişi kurar.
- Present yolunda istek, kare seçimi öncesinde sabitlenir. Güncel görüntü gerektirdiğinden uygun istek gecikmeli Frame Reuse kullanımını sınırlayabilir. Yeni x64 çalışma zamanında Silver onayı verilmezse yalnız bu ek istek yüzünden kaybedilecek son görüntü uygunluğu aynı iş içinde, yeniden kullanımdan önce geri verilir. Eski çalışma zamanında bu ek yetenek beklenmez. Sade sırasında Frame Reuse zaten bekler. [Maliyet ölçümleri](GHOST-HIZ.md) ve [birleşik deney](GHOST-LAB.md) ayrı tutulur. Gecikme seçeneklerine ve kuyruk bekleme kurallarına yazılmaz.

## İşlem ve maliyet

Geçerli pikselin eski konumunda farklı hareket görülürse oradaki önceki yüzeyin bugünkü konumu ve iki noktanın ortası denetlenir. Derinlik sırası tek başına belirleyici değildir. Doğrusal hareketli düzgün yüzey, okunamayan ara örnek ve yakın derinlikte kanıtsız ilk hareket reddedilir. Eski hareket ve derinlik iki ayrı kare dokusunda tutulur. Aynı yüzey boyunca sayaç azalır.

İşlem, açıksa Boiling Filter sonrasında, diğer isteğe bağlı yumuşatmalardan önce çalışır. İlk işarette RGB, özgün oyun rengine %62,5 yaklaşır. Yeni işaret yoksa oran %46,875, %31,25 ve %15,625 üzerinden sıfıra iner. Alfa korunur. Düzeltilmiş renk Silver veya Boiling Filter geçmişine yazılmaz. Yanlış işaretler yerel ayrıntı kaybına veya parıldamaya yol açabilir.

Bir hesaplama geçişi, iki R32G32_UINT ve bir RGBA16F doku gerekir. Eş boyutlarda toplam 24 bayt/piksel, 2560×1440 için yaklaşık 84,4 MiB eder. Boiling Filter ile toplam yaklaşık 239,1 MiB olur. Tahmin hizalama ve sürücü maliyetini içermez. Filtreler aynı gönderim işaretini ve mevcut tamamlanma kontrolünü kullanır. Boştaki kaynaklar güvenli olduğunda bırakılır. #503 kurulumu başarısız olursa Boiling Filter çalışmayı sürdürebilir.

## Doğrulama

- `ghost503_runtime.py` üretim kodundan iki giriş yolunu, model kararını ve eski/yeni x64 uyumluluğunu derler. Menü, INI, sıfırlama, devre dışı bırakma, hata ve gecikmeli kuyruk testleri ayrı çalışır.
- `tests/lab222/ghost503.cpp` D3D12 WARP üzerinde gerçek filtreleri sentetik FP16 giriş ve NR çıktısıyla sınar. İki derinlik yönü, üç derinlik ilişkisi, kare başına 4 ve 16 piksel hareket için kapalı, yalnız Boiling 0,20, yalnız #503 ve ikisi birlikte karşılaştırılır. Kontrol alanı, alfa, süre dolumu, okunamayan orta örnek, eksik veri, ilk hareket, kesim ve sabit duvar da denetlenir.
- Bu laboratuvar gerçek bir oyunda Silver çıkarımı yapmaz. Fiziksel GPU süresi, gecikme, görüntü kazancı ve gerçek oyunda yanlış işaret oranı için kullanıcı donanımında karşılaştırma gerekir.
