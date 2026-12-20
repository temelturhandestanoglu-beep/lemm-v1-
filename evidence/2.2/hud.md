# XeFG’de HUD doğrulaması ve hareket izleri

## 8. Siyah HUD’suz görüntü

`[XeFG] HudlessProbe=true` yalnızca gözlem yapar. Varsayılan kapalıdır. Görüntüyü kesmez, etiket silmez, sağlayıcı veya kare çarpanı değiştirmez.

- Uygun karede son renk ile HUD’suz renk aynı anda örneklenir. Görüntü boyutu, 8 bit RGBA/BGRA UNORM biçimi, cihaz, geçerlilik süresi ve tam ekran dikdörtgeni eşleşmelidir. Derinlik ve hareket hazır olmalıdır. Başlangıç, atlanan kare, bekleyen işlem, sıfırlama, kilit çakışması, biçim değişimi ve kırpılmış girdide geçmiş kullanılmaz.
- 8 × 5 bölgenin her birinden 8 bitişik piksel incelenir. Örnek konumları değişir. Her yedi uygun karede bir, yüzey başına 320 piksel ve 40 küçük kopyalama komutu kullanılır. İki veya üç yüzeyi taşıyan tek okuma tamponunun talep edilen boyutu 61.440 bayttır. Bu sayı sürücünün ayırdığı toplam bellek değildir.
- Önceki GPU işlemi tamamlanmadıysa `Map` yapılmaz. Meşgul komut ayırıcısı veya açık komut listesi varsa yeni örnek kaydedilmez. Yeni bir bekleme veya ikinci kuyruk yoktur. Tanı açıkken mevcut UI komut listesinin kullanılması ek GPU ve CPU işi oluşturur. Fiziksel gecikme ölçülmedi.
- Son renkte 40 bölgenin en az 20’sinde yeterli parlaklık ve örnekler arasında en az 28 kod değeri farkı aranır. HUD’suz renkte hiçbir RGB örneği 1’i aşmazsa `suspect-empty`, ardışık ikinci gözlemde `repeated-empty` yazılır. İki karanlık görüntü, düz renk, küçük yükleme logosu ve gece örneklerinde `inconclusive` beklenir. Büyük, ayrıntılı bir yükleme ekranı hâlâ yanlış alarm üretebilir. Örnekleme tek başına tam yüzeyin boş olduğunu kanıtlamaz.

## 9. Yarı saydam HUD

Mevcut `UIComposition` ayarı açıkken bile `UntilPresent` ömürlü bir UI dokusu kaydedilip sonradan XeFG’ye iletilmeden kalabiliyordu. Yeni seçenek, güvenilir olduğunda bu dokunun gerçek alfa kanalını XeFG’ye iletir. Normal yolda zaten iletilen `ValidNow` girdilerini tekrarlamaz. Kullanım için şu ayarlar birlikte gerekir.

```ini
[XeFG]
UIComposition=true
TranslucentHud=true

[FrameGen]
DrawUIOverFG=false
UIPremultipliedAlpha=true
```

Alfa ile çarpılmamış renk veren oyunlarda son anahtar `false` olmalıdır. Alfa türü XeFG oluşturulurken belirlenir. `TranslucentHud` varsayılan olarak kapalıdır. Açıldığında tanıyı da çalıştırır. Ayrı HUD katmanı bulunmayan eski oyun köprüsü, HDR, DX11 ve Vulkan için yeni bir birleştirme yolu eklenmedi.

- [Intel’in tanımladığı alfa eşitliği](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md#ui-composition-modes) üç giriş üzerinde sınanır. Önceden alfa ile çarpılmış UI için beklenen renk `UI.rgb + (1 − UI.a) × HUDsuz.rgb` olur. Diğer biçimde ilk terim de alfa ile çarpılır.
- Her kanalda üç kod değerinden büyük hata, geçersiz ön çarpım veya tüm ekranı kaplayan yarı saydam katman, kanıtı geçersiz kılar. İki ayrı bölgede en az ikişer pikselde ara alfa ve görünür renk farkı aranır. İki başarılı gözlemden sonra yalnız yakın geçmişte doğrulanmış doku çifti kullanılabilir. Önceki kareden doku tutulmaz. Gecikmeli örnekler her karenin doğru olduğunu garanti edemez.
- Yalnız XeFG’nin birleştirme isteğini başarılı kabul ettiği, HUD’suz kaynağın aynı gerçek kare için etiketlendiği ve ayrı UI’nın henüz etiketlenmediği durumda [geçerli UI kaynağı](https://github.com/intel/xess/blob/main/doc/xess_fg_developer_guide_english.md#resource-tagging) verilir. Geçmişi sıfırlayan durumlarda yeni kanıt beklenir. SDK reddederse ek UI etiketi oturum boyunca durur. Dalın çalıştığı `first deferred UI tag` kaydından anlaşılır.

## 14. Anti-Ghost ve parlak kenar

[Arşivlenmiş sentetik XeFG geçişlerini](../../arastirma/akis/gecisler-213.csv) dört sahne ve dört kamera evresi için yeniden topladık. İz sayısı eşik üstü piksel örneğidir. İnce şerit sütunu, hatanın ham F5’e göre yükseldiği geçişleri gösterir. Bu bölüm yeni sürümün oyun performansını ölçmez.

| Boyut ve yöntem | Hızlı dönüş | Ters dönüş | Dört evrenin toplamı | İnce şerit kaybı |
|---|---:|---:|---:|---:|
| 1440p F5 | 130.009 | 41.069 | 172.107 | 0/16 |
| 1440p derinlik | 132.190 | 42.207 | 177.483 | 8/16 |
| 1440p kamera | 129.887 | 39.631 | 170.554 | 8/16 |
| 4K F5 | 286.419 | 255.096 | 562.795 | 0/16 |
| 4K derinlik | 300.819 | 228.517 | 564.346 | 10/16 |
| 4K kamera | 286.750 | 254.730 | 562.807 | 6/16 |

4K ters dönüşte derinlik 26.579 iz örneğini giderirken diğer evrelerde toplam 28.130 örnek ekledi. Sabit opak HUD’un önceki XeFG uygulaması iki çözünürlükte de her evrede ham F5 ile aynı iz sayısını verdi. Bu bulgular genel derinlik zorlamasını veya HUD yolunu hareket izi çözümü olarak kullanmayı desteklemiyor.

İki uç karenin aynı olduğu 18 sentetik piksel çiftinde, yalnız uç renk aralığına sıkıştırmak hem istenmeyen parlak taşmayı hem de ara anda beliren bir veya iki piksellik geçerli parlamayı sildi. Bu basit karşı örnek, hareket ve örtülme verisinden bağımsız düzeltmenin riskini gösterir. Üçüncü taraf Anti-Ghost veya Halo algoritmasının başarısını ölçmez. XeFG’nin iç çift yönlü akışı ve örtülme maskesi elimizde olmadığı için üretim yoluna bu tip bir filtre eklenmedi. NR parlak kenar koruması değişmedi.

## Doğrulama

`python3 tests/lemmylevni2/hud22.py` üretim sınıflandırıcısını, komut kaydını ve XeFG etiketleme işlevlerini C++20 ile çalıştırır. D3D12 ve sağlayıcı nesneleri taklittir. Yakın siyah, logo, düz sahne, alfa biçimleri, bayat kare, yanlış boyut ve cihaz, HDR, eski giriş, meşgul tampon, GPU tamamlanması, başarısız okuma, SDK reddi ve durum geri alma yolları denetlendi. Eski `fg213.py`, `xefg_rejection.py`, `projection217.py` ve `xefg_al2_217.py` denetimleri de geçti. Bu Linux ortamında ptrace ile uyumsuz LeakSanitizer kapatıldı. AddressSanitizer ve UBSan testleri çalıştı.

Gerçek kart ve Windows deneyi için önce tanı tek başına açılmalı. Aynı kayıt ve aynı ayarlarda `UIComposition=true` sabit tutularak `TranslucentHud` kapalı ve açık karşılaştırılmalı. Kararma, duraklatma, altyazı, yarı saydam harita, hızlı pan ve menüden dönüş örneklerinde gerçek ve ara kareler ayrı kaydedilmeli. Yalnız logdan görsel kalite veya tıklama gecikmesi sonucu çıkarılamaz.
