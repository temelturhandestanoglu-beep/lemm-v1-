# Yeni çapraz açılma deneyi • ön kayıt

Amaç, bilinen çizgi ve yatay hareket örneklerinde geliştirilen 3,00 düzeltmelerini yeni bir nesne ve üç yeni duvar üzerinde sınamak. İlk koşu yalnız V3 ve Shield ile yapılır. Adaylar çalıştırılmadan önce sahne, ölçüler ve kontrol çıktısı sabitlenir. Sonuçları görüldükten sonra bu örneklerle ayarlanmış bir yöntem için bu deney bağımsız doğrulama sayılmaz. [Asıl kabul koşulları](../ON-KAYIT.md) korunur.

## Sahne

- Duvar 88 × 46 piksel ve sabit. NumPy PCG64 üretecinin tohumu 924176. Aynı küçük parlaklık değişimlerini taşıyan üç farklı zemin kullanılır. Birincisi belli belirsiz desenli koyu yüzey, ikincisi ince ve sert dokulu yüzey, üçüncüsü çapraz renk şeritleridir. Görüntüye veya çıktıya yumuşatma uygulanmaz.
- Opak, iki renkli bir elipsin merkezi 0,4 saniyede (−9,125, 7,375) konumundan (97,125, 38,625) konumuna gider. Merkeze göre yatay uzaklık x, düşey uzaklık y için iç bölge `(x/8,25)² + ((y−x/4)/4,75)² < 1`. Her pikselde 8 × 8 eş aralıklı alt örnek üzerinden renk ve örtülme hesaplanır. En az bir alt örnek elips içindeyse piksel örtülmüştür.
- 30, 45, 60, 90 Hz × iki başlangıç fazı × iki vekil model × üç zemin toplam 48 eşli koşul. Her koşulda nesnesiz ve nesneli akışlar aynı sabit duvarla başlar. Hareketin önünde dört, sonunda altı ek boş kare vardır. Hareket vektörü sıfır, geçmişe güven tamdır. Nesne için doğru hareket veya derinlik bilgisi verilmez. Böylece sabit duvar açıldığında eski nesne katkısının etkisi sınanır.
- Her akışta yalnız iki ara katkı geçmişe girer. İlk karede iki katkı başlatılır, her karede sırayla A veya B yenilenir. Adayın dördüncü girdisi boştur. V3 çıktısı yalnız ölçüm için hesaplanır. Denetimde V3 yerine ilgisiz bir dizi verilmesi sonucu değiştirmemelidir.

## Ölçüm

Beş piksellik dış çerçeve atılır. Her merkez için son örtülmeyi izleyen altı kare yaş 1–6 olarak numaralanır. Ölçülen karede 5 × 5 çevresinde nesne kalmışsa piksel çıkarılır. Önceki karede bir komşunun nesneye değmesi, merkezin o karede açık olması koşuluyla zaman farkı ölçümüne engel değildir. Her yaşın ve geçişin örnek sayısı kaydedilir. Hiç örtülmeyen merkezler için ayrı kontrol kullanılır.

Her yöntem için hata e, aynı kare ve pikselde nesneli eksi nesnesiz RGB çıktısıdır. Ham sonuç 255 ile ölçeklenir. İkinci ölçümde önce FP16'ya sonra en yakın 8 bit koda yuvarlanır. Karşılaştırmalarda tolerans 10⁻¹⁰ koddur.

| Ölçü | Tanım |
| --- | --- |
| İz, alan, tepe | Yaş 1–3 ortalama mutlak RGB hatası, bir kanalda iki kodu aşan piksel oranı ve en büyük mutlak hata |
| Renk | Aynı örneklerde R−G ve B−G hata bileşenlerinin mutlak ortalaması |
| Kalıntı | Yaş 4–6 ortalama mutlak RGB hatası |
| Kontrol | Hiç örtülmeyen merkezlerin koruma alanı dışında kaldığı hareket karelerindeki ortalama mutlak RGB hatası |
| Değişim | 1→2 ve 2→3 geçişlerinde kanal başına mutlak hata farkı, yani `abs(e₂−e₁)` ortalaması |
| Büyüme, sönme | `abs(e₂)−abs(e₁)` değerinin pozitif ve negatif kısımlarının ayrı mutlak ortalamaları |
| İşaret değişimi | İşaretler zıtsa `2 × min(abs(e₁), abs(e₂))`, diğer durumlarda sıfır |
| Yeni alan, yeni adım | V3 iki kodu aşmazken adayın iki kodu aşması ve ayrıca V3'ün RGB hata adımı sıfırken adayın bir kodu aşması. İki olay ayrı sayılır |

Büyüme, sönme ve işaret değişiminin toplamı mutlak değişimi vermelidir. Hızlı sönme de toplamı artırabildiğinden tek başına olumsuz sayılmaz. Her koşul ayrı karşılaştırılır. Ortalamada koşulların ağırlıkları eşittir. Bir ölçünün artış sayısı ve en büyük farkın hangi koşulda oluştuğu saklanır. Yeni alan ve adım sayıları ek tanı amaçlıdır. Bu işlemci deneyi gerçek ağ davranışını, algılanan titreşimi veya oyun performansını ölçmez.

## Kontrol koşusu

Her hızda aynı geometri 12 koşulda tekrarlanıyor. Örtülü merkezler kesintisiz tek bir zaman aralığında kapalı kalıyor. Sayılar tek koşul içindir. Açılan sütununda ayrı merkezler, yaş sütunlarında ölçüme giren merkezler, son iki sütunda geçişler ve piksel-kareler sayılır.

| Hz | Kare | Açılan | Yaş 1 | Yaş 2 | Yaş 3 | Yaş 4, 5, 6 ayrı ayrı | Geçiş | Kontrol |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 | 23 | 774 | 496 | 774 | 774 | 774 | 1.548 | 24.925 |
| 45 | 29 | 792 | 363 | 792 | 792 | 792 | 1.584 | 36.125 |
| 60 | 35 | 800 | 249 | 763 | 800 | 800 | 1.563 | 47.351 |
| 90 | 47 | 806 | 96 | 622 | 791 | 806 | 1.413 | 69.868 |

Toplam 1.608 kare çifti, 87.744 iz örneği, 73.296 geçiş ve 2.139.228 kontrol örneği var. Nesne yüksek kare hızlarında bir karede daha az ilerlediği için koruma alanı özellikle ilk yaşta daha fazla örneği eliyor. Hızlar arasındaki ortalama farkın bir bölümü bu örneklem farkından kaynaklanabilir.

| FP16 → RGB8 | V3 | Shield | Shield artışı / 48 |
| --- | ---: | ---: | ---: |
| İz | 0,900585 | 0,420377 | 0 |
| Alan (%) | 21,6174 | 8,4638 | 0 |
| Renk | 1,411516 | 0,472813 | 0 |
| Toplam değişim | 2,480754 | 1,092825 | 0 |
| Büyüme | 0,036488 | 0,035254 | 17 |
| Sönme | 2,081835 | 0,973986 | 0 |
| İşaret değişimi | 0,362430 | 0,083585 | 0 |
| Kontrol | 0,002445 | 0,001961 | 13 |
| Kalıntı | 0,000281 | 0,000221 | 4 |

Shield'ın büyüme bileşeni düz yüzeyde hiçbir koşulda artmadı. Sert dokuda 8, renk şeritlerinde 9 koşulda V3'ü aştı. V3'ün iki kodu aşmadığı 217 örnekte Shield bu sınırı geçti. V3 adımı sabitken 19 yeni adım vardı. Ham ölçümde V3 ve Shield için iz ortalamaları sırasıyla 0,901267 ve 0,422351 oldu. Ham izde Shield'ın gerilediği iki koşul da şeritli zemindeydi. İki yöntemin de boş duvarda son iki kare arasında ölçülen ortalama mutlak farkı sıfırdı.

## Tekrar

Odak dizininde Python 3 ve NumPy ile çalıştırın. İlk komut [kontrol kaydını](evidence/blind-controls.json) yeniden üretir. İkinci komut bir veya daha fazla Python dosyasındaki `batch(t)` işlevini değerlendirir. İşlev benzersiz yöntem adlarını RGB görüntülerine eşlemelidir.

```sh
python3 -B blind.py
python3 -B blind.py --candidate model.py fitmodel.py gradmodel.py mixmodel.py --out evidence/blind.json
```

Betik her karede ara durumları bağımsız hesapla doğrular. Sabit duvarda bir fazın çıktısını yalnız o fazın tüm girdileri birebir eşleştiğinde tekrar kullanır. Uzak köşe, ilk boş kareler ve son kare iki akışta aynı kalmalıdır. Aday koşusunda V3 ve Shield değerleri her ölçü ve koşulda önceden üretilmiş kontrol kaydıyla karşılaştırılır. `cases` içindeki anahtar sırası zemin, vekil, başlangıç fazı, kare hızıdır. Ölçü dizilerinin sırası `names` alanında yer alır. `groups` zeminleri ayrı tutar. `overall` tüm koşulları içerir. `worst` ve `where`, V3'e göre en büyük işaretli farkı ve koşulunu saklar. Fark negatifse o ölçüde hiçbir koşul V3'ü aşmamıştır.
