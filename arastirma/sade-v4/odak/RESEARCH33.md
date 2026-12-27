# Açılan yüzeyde değişen ışığı ve renk sızıntısını ayırmak · 3,00

**İki ayrı deney öneriyorum.** Birincisinde güvenilir bir komşunun iki farklı yaşta ölçülen artımlarını aynı zamana getirmeyi denemek mümkün. İkincisinde geçerli eş bulunmadığında, aynı ölçümün iki kere taşınmasından kaynaklanan ek renk değişimi sınırlandırılabilir. İkisi de araştırma hipotezi. Yeni ağ, gölgelendirici veya donanım ölçümü yapılmadı.

## Kaynaklarda doğrulanan ilkeler

[Önceki inceleme](RESEARCH.md) geçmişi doğrulama ve FSR 2.2.1, [26. tur](RESEARCH26.md) ise örneklerin aynı yüzeye ait olup olmadığı üzerinde duruyordu. Bu kez aşağıdaki üç kaynağın belirtilen bölümlerine erişildi.

1. Schied, Peters ve Dachsbacher, [*Gradient Estimation for Real-Time Adaptive Temporal Filtering*](https://cg.ivd.kit.edu/atf.php), 2018. KIT'teki yazar özeti ve örnek açıklamasında önceki yüzey örneklerinin ileri taşındığı, aynı rastgele diziyle aydınlatmanın yeniden değerlendirildiği ve seyrek zamansal değişim ölçümleriyle geçmiş ağırlığının ayarlandığı anlatılıyor. Örnekte hareketli kamera ve yanıp sönen mavi ışık birlikte bulunuyor. Buradaki kayıtlar aynı yüzeyde böyle bir yeniden değerlendirme sağlamıyor. Aşağıdaki yarım adım formülü makaleye ait değil.
2. AMD [*FidelityFX Super Resolution 3.1.4 — Compute Luminance Instability*](https://gpuopen.com/manuals/fidelityfx_sdk/techniques/super-resolution-upscaler/#compute-luminance-instability) parlaklık geçmişini yeniden izdüşürüyor ve güncel pozlamayı uyguluyor. Açılma, yüksek hız, yüksek tepkisellik veya güçlü gölgeleme değişiminde bu geçmişten gelen kararsızlık işaretine güvenilmiyor. [*Accumulate*](https://gpuopen.com/manuals/fidelityfx_sdk/techniques/super-resolution-upscaler/#accumulate) bölümünde hem açılma maskesi hem güncel 3×3 YCoCg kutusundan uzaklık geçmiş renginin etkisini azaltıyor. Burada bu maskeler veya güvenilir bir pozlama verisi varsayılmadı.
3. Epic, [*Temporal Super Resolution*](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-super-resolution-in-unreal-engine#flickeringluminancemeasurement), erişilen Unreal Engine 5.9 belgesi. Titreşim analizinde yalnız parlaklığı izlemenin renk kaynaklı titreşimi kaçırabileceğini belirtiyor. [*History Resurrection*](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-super-resolution-in-unreal-engine#historyresurrection) bölümünde geçmişi güncelleyen adımda doku örnekleme sayısı aynı kalsa da seçim maskesinin kenarında önbellek bant genişliği maliyeti doğabileceği açıklanıyor. Bu gözlemden bizim için bir süre, hız oranı veya ücretsiz erişim sonucu çıkarılamaz.

## 1 · Güvenilir komşuda iki yaş aralığından tek yaş değişimi

**Öneri.** Önce yalnız 0. yuvada, yeni açılmış merkezin kendi geçmişi yetersizken ve [Shuttle](SHUTTLE28-PLAN.md) zaten geçerli bir çift bulmuşken dene. Bu yuvada güncel ilk artım doğrudan merkez X üzerinde ölçülüyor. İkinci yuvadaki yanlış ara girdiyi aynı deneye katma. Tam güvenli merkez, eski alan kısıtları ve temiz eş kontrolü korunsun.

Aynı komşuda güncel ilk artıma A, onun taşınmış eski değerine U, öteki yuvanın taşınmış artımına B diyelim. [Ortak bellekteki alanlar](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L648-L701) sırasıyla `now_at`, `own_at` ve `seen_at` ile okunabiliyor. Kesintisiz dönüşüm ve doğru izleme altında bunlar sırasıyla t, t−2 ve t−1 zamanlarını temsil edebilir. Yaş göstergesi kesin zaman damgası değil. Yeniden örnekleme, geçmişi doldurma veya yanlış hareket bu yorumu bozabilir. Merkezdeki geçersiz U kullanılmamalı.

Her yuvanın sabit bir renk katkısı ve iki yuvanın paylaştığı zamana bağlı bir RGB değişimi L olduğunu varsayalım. A = a + L(t), U = a + L(t−2), B = b + L(t−1). Aranan ikinci katkı b + L(t). Doğrusal değişimde son aralık, iki aralığın toplamının yarısıdır.

```text
h = (A−U)/2
B̂ = B+h
B̂ − (b+L(t)) = −[L(t)−2L(t−1)+L(t−2)]/2
```

Bu eşitlik, yanlış yüzey ve yuvaya özgü farklı ışık tepkileri yokken geçerli. [Spool](SHUTTLE28-PLAN.md) karşı artımların yayılımını, [Satin](HEDDLE32-PLAN.md) uzamsal eğimlerin uyumunu inceliyordu. Burada sınanacak yeni değişken **aynı fazın zamansal eğimi**.

* Mevcut aday taramasında ilk geçerli eşin yanında ekran içinde farklı adreste ikinci bir eş ara. İkisinde de X merkezle aynı, güven ≥0,999, gecikme göstergesi ≤2/3 ve güncel A merkezin taze ölçümüne her kanalda en fazla yarım kod uzak olsun. İki h tahmini veya iki B̂ tahmini kanal başına yarım koddan fazla ayrılırsa özgün kuralı koru. Aksi halde ilk seçilen eşin B̂ değerini yalnız gösterimde dene. Merkezin taze A değeri ve geçmişe yazılan ölçümler değişmesin. Bu tolerans deney için önerildi.
* **Karşı örnek.** Ardışık tek kanal ışık katkıları 0, 4, 4 kod ise asıl son değişim sıfır, tahmin +2. 0, 0, 4 durumunda ise +2 eksik kalır. Aynı parlama altında iki komşu da aynı yanlışı yapabilir. 0, 2, 4 dizisi için tahmin tamdır. Bu üç durum aynı açılma geometrisinde, ayrıca ters renkli ışıkla ve iki yuvanın tepkileri farklıyken ayrı sınanmalı.
* **Erişim.** Tarama zaten iki uygun gözlemi buluyorsa `own_at` yaşla birlikte RGB'yi de tanımlıyor. Yalnız yaş okuyan derlemede RGB'yi istemek ek ortak bellek okuması getirebilir. Tek eşte duran bir yola ikinci eş araması eklemek daha fazla adres, dal ve yazmaç gerektirebilir. Yeni doku, ek ağ çağrısı veya geçmiş tamponu tasarlanmıyor.

## 2 · Tek ölçüm iki kez taşındığında ek renk değişimi

**Öneri.** Yalnız güvenilir karşılığı bulunmayan, düz ve yeni açılmış 1. yuva dalında dene. [İç ölçüm](SPIKE32.md) aynı ölçümün iki kez büyüyebildiğini gösterdi. [Pawl](PAWL33-PLAN.md) kanalın yönünü ve sınır aşımını sınar. Burada sınır, **iki ara görüntünün ve aralarındaki artımın karşıt renklerine birlikte** konuyor.

Aynı X, aynı taze artım F ve aynı iki aşamalı gösterim hesabıyla iki yardımcı çift kur. P ve Q özgün Pinion ara görüntüleri. P₀ ve Q₀ her iki aşamada da taşıma olmadan F kullanılsaydı oluşacak ara görüntüler. Her yolda ikinci işlem kendi ilk sonucundan başlasın. Varsa stil ve yoğunluk işlemlerini, ardından kanal kırpmasını iki yolda da uygula. Başka piksel veya gelecek kare gerekmiyor.

```text
O(z) = (zR−zG, zB−zG)
a = P−P₀                  b = Q−Q₀
M = max(‖O(a)‖∞, ‖O(b)‖∞, ‖O(b−a)‖∞)
λ = 1                       M ≤ ε ise
λ = ε/M                     diğer durumda
P̂ = P₀+λa                  Q̂ = Q₀+λb
```

İlk deney için ε = 1/255, bir RGB kodu. O doğrusaldır. Sınırlanmış üç karşıt renk farkının en büyüğü λM = min(M, ε). Bu doğru parçasında üç koşulu sağlayan en büyük ortak katsayı λ'dır. İki uç RGB kutusundaysa ara çift de kutuda kalır. Ortak katsayı, yardımcı çifte göre her bir farkın doğrultusunu korur. Son görüntünün ton açısını sabit tutmaz. Bu garanti yalnız **F'nin iki kez kullanıldığı yardımcı çifte göre**, son 3,00 hesabından ve gösterim yuvarlamasından önce geçerlidir. İki yöntem arasındaki zamansal sıçramaya, V3'e veya gerçek temiz eşe göre bir kod sınırı vermez.

* **Karşı örnek.** Kod biriminde a = (1,0,0), b = (−1,0,0) iken iki görüntü tek tek bir kod içinde, artımın karşıt renk hatası iki kod. Üçüncü terim λ'yı ½'ye indirir. a = b = (8,8,8) durumunda M sıfır ve parlaklık artışı aynen kalır. Gerçek renkli ışıkta güçlü bir kırmızı etki doğruysa bu kural faydalı etkiyi de bastırabilir. F'nin kendisi yanlış yüzeyden etkilenmişse yardımcı çift de hatalıdır.
* **Erişim.** İki yardımcı aşama mevcut X ve F ile hesaplanır. Yeni görüntü okuması tasarlanmıyor. İki ek `post` hesabı, geçici RGB değerleri, karşıt farklar ve bir oran gerekebilir. Stil açıkken [post işlemi](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L108-L126) basit bir toplamdan daha pahalıdır. Son 3,00 hesabını yalnız seçilmiş tek ara çiftle çalıştırmak yeterli.

## Ne zaman reddedilmeli?

İki değişikliği önce ayrı sınamak gerekir. Açılma tek başına, ışık tek başına ve ikisinin birlikte olduğu eşlenik dizileri karşılaştır. İlk iki yaşın hareket hatası, altı yaşın iz ve renk hatası, temiz eş değişimi, yeni renk adımı, taşma ve ayrıntı kaybını ayrı tut. [Yama incelemesindeki](PATCHRISK32.md) gibi hem tüm pikselleri hem örtüşmesiz 5×5 alanları ölç. Özellikle ilk öneride basamak ışık ve eşit renkli farklı yüzey, ikincide eş parlaklıklı ters renk ve gerçek renkli ışık kayıplarını ara. İlk deneyde şartları sağlayan eş bulunamazsa o bölgeyi kapsama dışında say. İkincide görülen azalma yalnız temiz eş bozulduğunda veya efekt zayıfladığında ortaya çıkıyorsa yarar iddiası kurma. Derlenmiş bellek komutlarını ve yazmaç kullanımını ayrıca doğrula. Gerçek gecikme için fiziksel donanım ölçümü gerekir.
