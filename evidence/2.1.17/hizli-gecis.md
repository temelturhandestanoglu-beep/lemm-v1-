# Hızlı 2 Geçiş

## Geçiş gücü

Temel ve gelişmiş menülerde Hızlı 2 Geçiş seçildiğinde aynı sürgü görünür. Eski profillerde yeni `[DlssNr] MochizukiRenoFastStrength` anahtarı yoksa değer 2,00 olur. Gerçek geçişler bu değeri kullanmaz.

- **1,00–2,00** arasında birinci aşamadan iki aşamalı sonuca doğru geçiş yapılır. 1,00 konumunda da iki aşamanın geçmişi güncel kalır.
- **2,00** konumunda ek görüntü işlemi atlanır. Aday 2'nin sonucu karşılaştırma referansıdır.
- **2,00–3,00** arasında ikinci aşamanın etkisi kontrollü olarak artar. Hareketin güvenilirliği, karanlık ve parlak tonlar, renk kanallarında kalan pay ve düzeltmenin büyüklüğü artışı sınırlar. Üçüncü model çağrısı yapılmaz. Ek katkı geçmişe yazılmaz.

Hareket hazır değilken yalnız güncel kare kullanılır. Bu durumda 1,00 / 2,00 / 3,00 konumlarındaki ilk tahmin katsayıları sırasıyla 1,00 / 1,90 / 2,10'dur. 2,00 üzerindeki ek katkı, önceki 2,00 sonucuna göre sınırlanır. Tam siyah girişte tanımsız kalan yumuşak eşik hesabı atlanır. [Sayısal deneyin kapsamı ve eski sürümle karşılaştırma](../../tests/fast217.md) gerçek oyun kalitesini ölçmez.

## 2.1.17 ek kontrolleri

- **İnce çizgiler ve derinlik.** Yatay ve dikey tek piksellik ayrıntılarda yalnız ilave güç azaltılır. Derinlik yardımı 2,00 üzerindeki uygun Hızlı 2 Geçiş yoluna ayrılmıştır. Yükseltme öncesinde doğrudan DX12 yolu, güncel kareden uyumlu R32_FLOAT ve geçerli hareket gerekir. Menüdeki durum, kullanım ile yalnızca kaynağın bulunmasını ayırır. [Eski oyunlarda SDR koruması](renk-opt.md) ayrı denetlenir.
- **Canlı değişim.** Model, geometri ve diğer ağ özellikleri eşleştiğinde, önceki iş tamamlanmışsa ve bellek uygunsa hazır aşama kullanılır. Geçmiş sıfırlanır. Koşullar sağlanmıyorsa olağan kurulum yolu korunur. [Aşama testi](../../tests/lemmylevni2/stage217.py) ile [tam ağ testi](../../tests/lemmylevni2/network_switch.cpp.in) farklı durumları sınar.
- **Bellek ve ilk kare.** İlk kurulumda bütçe uygunsa görüntüler arka planda hazırlanır. GPU geçişleri ilk komutta kalır. Varsayılan yolda dört kullanılmayan tam boy doku çıkarıldı. 2128 × 1200 ağ boyutunda ham fark 68,19 MiB'dir. Gerçek tepe VRAM farkı ölçülmedi. [Hazırlık, iptal ve hata testleri](../../tests/lemmylevni2/fast_warm217.py) kullanılır.
- **Süreklilik.** DX12 yükseltme öncesinde uygun RGBA8 ve BGRA8 kaynakları kabul edilir. Boyut küçülürken süre değişimi iki zaman kaynağıyla doğrulanır. GPU maliyeti daha dar süre bütçesine sığmalıdır. Gecikme, VSync, kare çarpanı ve kuyruk ayarları korunur.
- **Ölçüm.** İsteğe bağlı `LEMMY_217_TRACE=1` ile her Vulkan işlem hattı için sürücü çağrısının CPU süresi mikrosaniye olarak yazılır. `step=-1` temel hattı gösterir. Normalde bu ayrıntılı kayıt kapalıdır. [NR ve XeFG eşlemesi](olcum.md), [DX9 aktarımı](dx9-opt.md) ve [FSR 4 önayar doğrulaması](fsr-opt.md) ayrı belgelenmiştir.

## Seçim

Tek hızlı seçenek, iki aşamalı Interleaved düzenini kullanır. Çalışan aşamanın model katkısını o karede ölçer. Diğer aşamayı, hareketin ve görüntünün doğruladığı bölgelerde önceki ölçümden taşır. Hareketli nesnenin arkasında açılan alan gibi eşleşmeyen piksellerde eksik katkıyı güncel ölçümden tahmin eder.

Referans, aynı RenoDX zincirinde iki çağrıyı art arda yapan **Gerçek geçişler → 2** seçeneğidir. NVIDIA DLSS 5 ile eşlenmiş giriş ve çıkış kareleri bulunmadığı için sayısal karşılaştırma bu referansla sınırlıdır. Gerçek ağ yerine iki ayrı sentetik işlev kullanıldı. Kullanıcının 2.1.17 öncesindeki kayıtları problem seçimi için kullanıldı. Oyun günlükleri piksel düzeyinde eşleştirme sağlamaz.

| İncelenen yol | Seçime etkisi |
|---|---|
| Interleaved | Aynı piksel üzerinde iki ayrı aşamanın gerçek katkısını zaman içinde günceller. Geçmiş ilk kullanımda ve kesimlerde iki çağrıyla başlar. |
| Feedback | Güvenilir eski katkı hareketle taşınır. Tahmini katkı tekrar geçmişe yazılırsa birikme riski doğar. Yeni onarım yalnız gösterilen sonuca uygulanır. |
| Hybrid | Yerel güvene göre taşınan ve güncel katkı birleştirilir. İki tam yöntemi aynı anda yürütmek gerekmez. |
| Extrapolation | Veri reddedildiğinde güncel değişimden bir artış daha öngörülür. Güçlü renk ve ışık değişimlerinde tahmin sınırlandırılır. |
| Edit Strength | Hareket bilgisi bütünüyle yoksa yalnız güncel model sonucuna 1,9 katsayısı uygulanır. Hareket geri geldiğinde her iki aşama yeniden başlatılır. |

Bu işlevler ayrı ayrı seri olarak çalıştırılmıyor. Bir aşamayı yenilerken açığa çıkan alanlarda ve hızlı dönüşlerde renk, parlaklık ve hareket uyuşmazlığı değerlendirilir. Oyun derinlik sunarsa ek kontrol kullanılır. DX12 yükseltme öncesi yolunda derinlik yoktur. Bu yüzden [derinliksiz karşılaştırma](../../tests/fast217.md) önemli. Hareket vektörleri hiç yoksa iki aşamalı örnekleme yapılamaz. Güncel kareye uygulanan 1,9 katsayısı ikinci ağ çağrısının doğrusal olmayan sonucunu tam olarak üretemez.

## Hareket hazır olmadan ilk kareler

Yükseltmesiz oyunlarda F5 veya FidelityFX hareketi hazırlanırken sıfırlanmış bir doku bağlı kalabiliyor. Yalnızca dokunun varlığına bakmak, hızlı yöntemin hatalı geçmiş kullanmasına yol açabilir. Hazırlık durumu artık sunumdan RenoDX kaydına kadar her kareyle taşınır. Hareket hazır olana kadar yalnız güncel kare kullanılır. Geçerli hareketle iki aşama birlikte yeniden başlatılır. Foveation yüzünden kare yeniden kullanımına uygun olmayan bir vektör, tek başına bu nedenle geçersiz sayılmaz.

[Bağlantı deneyi](../../tests/lemmylevni2/reuse217.py) hareket dokusu bağlıyken ayrı geçerlilik işaretini ve geçerli hale dönüşü kontrol eder. [Vulkan deneyi](../../tests/fast217.cpp) bağlı fakat geçersiz işaretli giriş ile hiç bağlı olmayan girişin aynı sonucu vermesini sınar.

## Maliyet ve sınırlar

- Sabit hareket verisi ve yedi sıfırlama olan 72 karede 144 yerine 79 model çağrısı yapıldı. Kesintili harekette 96 çağrı gerekti. Diğer GPU işlemleri, geçişlerin anlık tepe yükü ve bellek maliyeti ayrıca ölçülmelidir.
- Hızlı mod seçildiğinde ayrı Frame Reuse aşaması çalışmaz. Eski profilde seyrek model çalıştıran bir oyuncuda maliyet artabilir. İleri yönlü tercih kayıtta kalır. Çift yönlü tercih açık kalırsa [süreklilik](il-cont.md) devreye girmez.
- Eski hızlı yöntemler karşılaştırma ve dosya uyumluluğu için kaynakta korunur. Temel ve gelişmiş menüde tek hızlı seçenek vardır. Mevcut gerçek geçiş sayısı ve eski yöntem anahtarları menü görüntülendiğinde veya yöntem değiştirildiğinde silinmez.
- İlk normal tek geçişten aynı ağda ilk hızlı kullanıma geçerken derleme maliyeti kalabilir. [Hazırlık ve kaynakların ömrü](vulkan-opt.md) ayrı ölçülür. Kuyruk, VSync, kare çarpanı ve düşük gecikme ayarları korunur.
- Gerçek oyun karşılaştırmasında aynı model, çözünürlük ve kaynak kare dizisiyle hareketli nesne kenarı, HUD, karanlık geçiş ve ani dönüşler ayrı incelenmelidir. Bir oyun oturumunda görüntü kalitesi, RX 9070 XT zamanı ve VRAM farkı henüz ölçülmedi.
