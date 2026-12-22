# Tek NR çağrısıyla ikinci geçişi tahmin etmek

> **Dönüşümlü A/B deneyi** için [sonuç raporunu](alternating/README.md) ve [yalnız NumPy kullanan tahminciyi](alternating/tahmin.py) açın. Bu deney otomatik maskeli büyük ağı ve iki bağımsız referans tohumunu kullanır. Bu sayfadaki tek kare çalışmasından ayrı değerlendirildi.

> **Eski büyük model için [Silver FP8 çalışmasını](large/README.md) kullanın.** Aşağıdaki ilk deney Small FP8 içindir. Büyük ağla yeniden eğitilen dört çıktıyı almak için `python apply.py pair.npz predictions.npz --silver` çalıştırın.

22 Aralık 2026 · Lemmylevni 2.1.17 Ekstrapolasyon · Temel [470134b9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/470134b9f015f512f67a7b077c7961140f268a57)

**Karar**  
Tek ana ağ çağrısı ve piksel başına birkaç işlemle ikinci geçişe yaklaşmak mümkün. Tam eşleşme ve RX 9070 XT'de tek geçiş hızı henüz gösterilmedi. İlk karşılaştırmaya hem tek katsayıyı hem de piksel başına ortak RGB kazancını öğrenen 57 parametreli ağı alın. Modun varsayılanlarını değiştirmeyin.

Bu dal yalnızca araştırma içerir. Kaynak görüntüler, Mochi ağırlıkları ve eğitim çiftleri eklenmedi. JSON dosyaları sayısal sonuçları ve burada eğitilen küçük modellerin parametrelerini taşır. Ürün kodu, menü, XeFG, sunum sırası, VSync, gecikme ayarları, kurulum ve yayınlar değişmedi.

## Claude ile aynı sınav

Witcher 3, World at War, satranç, uzay istasyonu ve karlı dağ eğitimde veya seçimde kullanılmadı. Buradaki sayılar kendi deneyimizden geliyor. Ortak beş kaynak için sonuç açıklamıyoruz. Claude'un hazırladığı bağımsız öğretmen ve puanlamayla karşılaştırma için yeniden eğitim gerekmiyor.

Bu klasörde yalnız NumPy ile çalışır. Aynı kaynaktan hizalanmış iki dizi verin. `src` ilk ağın gördüğü SDR girdi, `p1` bu ağın birinci sonucu. İkisi de 0–1 aralığında float32 RGB, H×W×3 veya T×H×W×3. P1 ve P2'yi kayıt sırasında farklı zamanlardan veya farklı aktarım uzaylarından almayın. Ekrana çizilen menüyü ve kare üretimini ağın çıkışına katmayın.

```bash
python apply.py pair.npz predictions.npz
```

Girdi NPZ dosyasındaki `src` ve `p1` yeterli. `apply.py` hedef P2'yi okumaz. Çıktı anahtarları aşağıdadır. Her sahneye aynı adayları verin. Sahne başına en iyi yöntemi seçip birleşik bir başarı oranı üretmeyin.

| Anahtar | Aynı kare üzerinde yapılan işlem | Hesap |
|---|---|---|
| `scalar` | P1 + 0,785145819 × (P1 − src), ardından 0–1 sınırı | Eğitimden tek katsayı |
| `adaptive` | Her pikselde üç kanala aynı kazanç, 0,45–1,10 ile sınırlı | 5 → 8 ReLU → 1, 57 parametre, 48 çarp-topla |
| `student` | P1 ve ilk değişimden üç kanallı ek düzeltme | 6 → 12 ReLU → 3, 123 parametre, 108 çarp-topla |
| `double_delta` | P1 + (P1 − src), ardından 0–1 sınırı | Eğitimsiz kontrol |

```python
from score import candidates
methods = candidates()
estimate = methods["adaptive"](src, p1)  # H,W,3
```

İstenirse `score.py` kendi ölçütlerimizi de çalıştırır. Her örnek için `test/*.npz` altında aynı biçimde `src`, `p1`, `p2` ve isteğe bağlı mantıksal `mask` verin. Özel `motion` dizinini yalnız aşağıdaki deneyle kullanın. Eğitim ve testte tek bir sürüm, aynı maske ve eşit geçmiş ısınması kullanın. Mod adlarını ayrı raporlayın.

## Ne öğrendik?

İlk düzeltmeye **D = P1 − src** diyelim. İkinci ağın eklediği P2 − P1 farkını doğrudan tahmin ettik. Birinci geçiş kendi geçmişini kullanabilir. Bu küçük modeller ikinci bir geçmiş saklamaz. Tahmini P1'in geçmişine geri beslemeyin.

- Sabit kazanç, eğitimde sıfır olmayan D kanalları üzerinden (P2 − P1) / D oranının |D| ağırlıklı medyanı. Kırpma öncesi mutlak hatayı en aza indiren tek katsayıdır. Menüdeki 2,00 güç ayarıyla aynı şey değildir. Mevcut Ekstrapolasyon OKLab ve ince bant işlemleri yapar.
- `student` üç ayrı renk düzeltmesi üretir. Her kanaldaki ek düzeltmenin mutlak değeri 1,5 × max(|D|) ile sınırlı. D sıfırsa P1 aynen kalır. Bu sınır tüm renk hatalarını önlemez.
- `adaptive` P1'in RGB ortalaması ve kanal aralığını, D'nin RGB ortalaması, en büyük mutlak değeri ve kanal aralığını kullanır. D yönünü son kırpmaya kadar korur. Çıkışın kırpılması veya P1'deki hatanın büyümesi yine renk değişimine yol açabilir.
- 307 ve 611 parametreli iki ek ağ, bir ve dört piksel uzaklıktaki yatay ve düşey komşulardan da yararlanır. Sonuçlarda `m15x16` ve `m15x32` adlarıyla bulunur. Aynı girişlerden öğrenen küçük görüntü dönüşümleri için ilgili çalışma [Gharbi vd., Deep Bilateral Learning for Real-Time Image Enhancement](https://arxiv.org/abs/1707.02880). Burada bilateral ızgara veya bu makalenin ağırlıkları kullanılmadı.

## Öğretmen ve sınırlar

Öğretmen `dlssnr-small.bin` içindeki **gerçek Small FP8 ağırlıklarını** çalıştıran yerel PyTorch CPU uyarlamasıdır. `weights.py` beklenen dosya özetini zorunlu tutar. `outer.py` blok 0–8 ve 22–30'u, `middle.py` blok 9–21'i hesaplar. Model 2.1.17 tam kurulumundaki Small dosyasıdır. Büyük model sınanmadı.

Ağ uzayında standart stil, yoğunluk 1, yerel ton ve yapı 1, otomatik maske kapalı, SDR 1:1. Her gerçek geçiş kendi geçmişini taşır. Hareket deneylerinde her geçişin tohumu sıfırdan başlar ve her karede ilerler. Small FP8 geçmiş katsayısı 0,76708984375. Tamsayılı hareket nedeniyle geçmiş örneklemesi doğrudan hizalı pikselden yapılır. Ön tanıdaki sabit tohum ve birim geçmiş katsayısıyla alınan hareket puanları kullanılmadı.

E4M3 ağırlıklar ve bazı ara değerler, FP32 toplamalar, yaklaşık yarı duyarlık yuvarlaması ve küçük boyutlarda dolgu kullanılır. 320×320 minimum boyutta sınır dolgusu ve ağın geniş bağlamı sonucu etkileyebilir. Girdi ve iki ağ çıkışı doğrudan karşılaştırılır. Windows'un gerçek kodlama ve birleştirme zinciri, donanım FP8 sıralaması, HDR, dinamik çözünürlük, gerçek hareket vektörleri ve kare üretimi bu sınava dahil edilmedi. Windows ve RX 9070 XT çıktısıyla sayısal eşitlik henüz sınanmadı. **P2 bu sayfadaki CPU referansıdır.**

## Deney sırası ve veriler

1. Sekiz scikit-image kaynağından dörder varyant ve sekiz yapay geometri görüntüsü ile 40 adet 320×320 eğitim görüntüsü üretildi. Görüntü başına 768 rastgele 4×4 yama, çakışmalar dahil 491.520 piksel örneği kullanıldı. Kaynaklar [dataset.py](dataset.py) içinde izin listesinde. Eğitim tohumu 2171222.
2. Ayrı iki kaynakta dört doğrulama görüntüsü kullanıldı. Puan = MAE + 0,30 × gradyan hatası + 0,25 × mutlak RGB sapması + 0,10 × P95. En iyi puanın %1'i içinde en ucuz ağ seçildi. 123 parametreli model 1,0721, diğerleri 1,1317 ve 1,1343 aldı. [İlk kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2c35a412b9d33ea67dca12e29fb65bdf8a9ec082) model ve sabit katsayıyı ilk testten önce sabitledi.
3. İlk bağımsız testte dört kaynağın ikişer varyantı kullanıldı. İkisi ayar paneli içeren depo ekran görüntüleri, ikisi retina ve metin örneği. Aynı kaynaktan iki kırpma, iki bağımsız oyun sayılmaz.
4. İlk sonuçları gördükten sonra ortak RGB kazancı modeli tasarlandı. Bu aday için ilk test keşif niteliğindedir. [İkinci kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7667ea74469c5b1fb89a89ed1d7347b535bab58f) bu modeli ek sınavdan önce sabitledi. Ek sınavda dört yeni kaynak kullanıldı. Portre, Ay, at silüeti ve renk örneği aynı kadrajla 320 ve 640 piksel kareler olarak işlendi.
5. Hareketli testlerde görüntülerden üretilmiş diziler kullanıldı. Üç yöntem için de derlenmiş GLSL ile NumPy karşılaştırıldı. Tüm eğitim aynı ortamda yeniden çalıştırıldığında yedi çıktı dosyası bayt düzeyinde aynı kaldı.

## Durağan görüntü sonuçları

Tüm değerler 0–255 düzeyinde, küçük hata daha iyi. MAE kanalların mutlak hatasının ortalamasıdır. P95 her görüntünün kanal hatası yüzdeliğinin görüntüler arası ortalamasıdır. RGB sapması her kare örneğinde üç kanalın imzalı ortalama hatalarının mutlak değerlerini ortalar. Dosyalar eşit ağırlıktadır.

| Yöntem | İlk 8 MAE | İlk 8 P95 | İlk 8 RGB sapması | Ek 4 MAE 320 | Ek 4 MAE 640 |
|---|---:|---:|---:|---:|---:|
| Tek geçiş | 3,165 | 8,317 | 2,207 | 2,952 | 4,197 |
| Ekstrapolasyon 2,00 | 1,569 | 4,071 | 0,953 | 2,301 | 2,962 |
| Edit Strength 2,00 | 1,599 | 4,528 | 1,070 | 1,764 | 3,009 |
| Doğrudan iki kat | 1,049 | 2,754 | 0,681 | 1,280 | 2,669 |
| **Tek katsayı** | **0,888** | **2,595** | **0,445** | **1,068** | 2,240 |
| Ortak RGB kazancı | 1,086 | 2,922 | 0,664 | 1,168 | 2,281 |
| 123 parametre | 1,172 | 3,187 | 0,756 | 1,242 | 2,324 |
| 307 parametre | 1,081 | 3,058 | 0,592 | 1,236 | **2,209** |
| 611 parametre | 1,066 | 3,022 | 0,584 | 1,253 | 2,272 |

Tek katsayı ilk sekiz örneğin dördünde en düşük MAE'yi verdi. Sonuç tek bir mor menü görüntüsüne duyarlı. `banishers_0` çıkarıldığında doğrudan iki kat 0,854, sabit katsayı 0,877 alıyor. 640'taki renk örneğinde sabit katsayı 4,127 ile P1'in 3,738 hatasını aşıyor. Dört yeni görüntüyle genel bir sıralama çıkarılamaz.

## Hareket ve iz

Nesneli ve nesnesiz iki dizinin aynı pikseli gösterdiği bölgelerde, önce tahminler arasındaki imzalı farktan referanslar arasındaki imzalı fark çıkarılır. Sonra mutlak değer alınır. Bu değer geçmişe ve nesnenin sahnedeki etkisine verilen tepkinin P2 ile uyuşmazlığıdır. Doğrudan görülebilir ghosting yüzdesi vermez.

| Yöntem | Duvar açılırken MAE | Kaybolduktan sonra eşli fark | Yavaş açılan bölge MAE | Yavaş eşli fark | Ters dönüş MAE, açılan bölge | Ters dönüş eşli fark |
|---|---:|---:|---:|---:|---:|---:|
| Tek geçiş | 1,165 | 0,233 | 2,689 | 3,153 | 1,521 | 0,956 |
| Ekstrapolasyon 2,00 | 0,488 | 0,262 | 1,918 | 2,427 | 1,095 | 0,730 |
| Tek katsayı | 0,367 | 0,273 | 2,080 | 2,209 | 0,549 | **0,564** |
| Ortak RGB kazancı | 0,309 | 0,283 | **1,365** | **1,567** | 0,599 | 0,583 |
| 123 parametre | 0,296 | 0,292 | 1,960 | 2,082 | 0,610 | 0,585 |
| Doğrudan iki kat | 0,259 | 0,295 | 2,887 | 2,968 | **0,545** | 0,612 |

İlk dizi çifti 14'er kare, 15 piksel/kare hareket eden bir nesne ve ardından sekiz eş girdi içerir. İlk sütunda yeni açılan yüzey ve nesne kaybolduktan sonraki izi kapsayan maske kullanılır. İlk dizide eşli fark bazı modellerde P1'den daha kötü. Sabit duvarda P2'ye göre zamansal fark hatası P1 için 0,2825, sabit katsayı için 0,3054, ortak kazanç için 0,3220. Tek başına daha düşük MAE titreşimin azaldığını göstermez.

Ek testlerin her biri 12 kare. `upsidedown.png` görüntüsünün menü dışındaki ağaçlı bölgesinin üstüne çizgili silüet ve sabit nişangâh kondu. Yavaş hareket 1 piksel/kare, dönüş 24 piksel/kare ve yön değişimi. Açılan yüzeyler sırasıyla 1.639 ve 35.630 piksel-zaman örneği. Yavaş harekette eşli farkın en az bir kanalda 2 kodu aştığı örnek payı Ekstrapolasyonda %58,8, sabit katsayıda %52,6, ortak kazançta %42,4. Ters dönüşte aynı oranlar %8,9, %4,5 ve %5,0. Bu eşik görsel algı ölçümü değildir. Sahnenin tamamındaki geniş ton değişimi bu bölgesel ölçüme de girebilir.

### Tam eşleşmenin sınırı

Bir müdahale deneyinde aynı P1, aynı giriş ve aynı tohum korundu. P2'nin geçmişi birinde boş duvardan, diğerinde önceki nesneli kareden alındı. Referanslar açılan alanda ortalama 0,703, en kötü kanalda 2,739 kod ayrıldı. Aynı girdiden hep aynı cevabı veren bir tahminci bu iki hedefin ikisini de tutturamaz. Bu özel ikilide ortalama mutlak hatanın alt sınırı 0,351 koddur. Yapay durum değişimi doğal oynanıştaki genel hata sınırını belirlemez.

## Performans ve karar

İki tam ağ değerlendirmesi yerine bir ağ ve küçük bir piksel işlemi çalışır. CPU'da 320×320, altı Torch iş parçacığı ve tek OpenBLAS iş parçacığıyla 16 örneğin medyanı ilk geçişte 908,50 ms, ikinci tam değerlendirmede 867,24 ms. İlk geçişin üstüne sabit katsayı 0,47 ms, 123 parametreli ağ 10,21 ms, ortak kazanç 25,40 ms ekledi. NumPy'daki kanal indirgemeleri bu son yöntemi yavaşlatıyor. Sıralamayı GPU'ya taşımayın.

Üç bağımsız GLSL hesaplama shader'ı, her biri 1×1, 135×77, 320×320, 2560×1440 ve 3840×2160 boyutlarında SwiftShader'da sayısal olarak sınandı. En büyük CPU–GLSL kanal farkı 0,000046 kodun altında, alfa aynı. Bunlar rastgele girdilerde doğruluk testidir. **4K görüntü kalitesi ve fiziksel GPU süresi ölçülmedi.**

Ürün denemesi için aynı karede zaten elde edilen girdi ile ilk yanıtın bulunduğu noktada, geçmiş yazımından ayrı bir çıktı oluşturulmalı. Tek katsayı ve ortak kazancı aynı sahnelerde ayrı ayrı çalıştırın. Girdi ile P1 zaten bir aradaysa işlem son shader içine alınabilir. Ayrı bir ekran boyu kopya eklemeden önce gerçek bellek maliyetini ölçün. Araştırma çalıştırıcısındaki kuyruk beklemesi yalnız test içindir. Oyunda 30 kaynak FPS ×2, kare üretimi kapalı kontrol, GPU zaman damgaları, P95/P99 kare süresi, renk ve hareket dizisi sonuçları olmadan varsayılan seçim yapmayın. Bu deney Ortak Hızlı ile doğrudan bir karşılaştırma içermiyor.

## Yeniden çalıştırma

[Çalıştırma ve kaynak dosyaları](REPRODUCE.md) · [İlk test ve duvar](results.json) · [Ek test ve geçmiş müdahalesi](extra.json) · [Yavaş hareket ve dönüş](stress.json) · [CPU süreleri](cpu.json) · [Vulkan sayısal kontrol](vulkan.json) · [Eğitim kaydı](fit.json)
