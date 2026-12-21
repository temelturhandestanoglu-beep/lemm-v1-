# Ortak Hızlı 2 ve 3 için iz ve görüntü karşılaştırması

21 Aralık 2026 · Deney dalı · **Yayın koşulları sağlanmadı**

Temel [2.2 ana paketinin kaynağı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/0aecc09b881b8f6affc7eed37ff85fecc9399431). Ölçümdeki başlangıç değeri bu sürüme aittir. [Ana sürümün karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/evidence/2.2-ana/README.md) farklı bir referans ve sahne kümesi kullanır. Yüzdeler birbiriyle toplanamaz.

## İz nereden geliyor?

[2.1.17’deki yöntem değişimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/11040b225f85fcdbd77bfaad5394466226b853b8) eski kayıtlı yöntemleri ortak dönüşümlü işleme yöneltiyor. Ekstrapolasyon o karedeki model düzeltmesini güçlendiriyor. Ortak Hızlı, normal karede bir geçişi hesaplıyor ve diğer geçişin renk düzeltmesini hareket vektörüyle önceki kareden taşıyor. İki farklı yüzey sırayla aynı ekran noktasını kapladığında eşleşme hatalı olabiliyor. Örneğin bir karakter yürüyünce arkasından sabit duvar görünüyor. Duvarın hareket vektörü sıfır olsa bile o noktadaki eski düzeltme karaktere ait olabiliyor.

Yanlış düzeltme hem modelin girişine hem birleşik görüntüye ulaşabiliyor. 8 × 8 bloklarda yapılan dengeleme de kısa süreli kalıntıyı yayabiliyor. 3,00 gücü, ikili sonucu ayrıca güçlendiriyor. Gerçek 2 ve 3 her geçişi güncel karede yeniden hesaplıyor. Eğitimli bir modelin kendi geçmişi bunlardan bağımsız olarak etkili olabilir.

## Denenen değişiklik

[İki geçişli gölgelendirici](../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp) yalnız mevcut onarım yolunda, hareket vektörü bulunan ve tam sahne derinliği kullanılmayan karelerde yüzeyin çevresindeki hareketi denetler. Kadraja yeni giren noktayı kamera kaydırmasından ayırır. Yanlış eşleşme riski varsa önce o karede güvenilir bir eş aranır. Eş yoksa eksik geçiş güncel ölçümden ve yerel kenarlardan tahmin edilir. Dengeleme eski hatayı geri eklemesin diye onarılan bölgenin etkisi geçici olarak sınırlandırılır.

Yeni model çağrısı, menü, oyun profili, çarpan veya gecikme ayarı eklenmedi. Daha fazla komşu piksel okunduğu için gerçek GPU maliyeti ölçülmeden performans eşitliği söylenemez.

## Ölçüm düzeni

İki görüntü dizisi başta farklı bir ön plan rengine sahip. Belirlenen karede tüm girişler aynı oluyor. Çıktılar arasındaki mutlak fark, eski rengin sonuç üzerindeki etkisini gösteriyor. Kare üretimi kapalı. Gerçek RenoDX aşaması, yazılımsal Vulkan ve geçmiş tutmayan iki doğrusal olmayan deneme filtresi kullanıldı. Gerçek geçişler ve Ekstrapolasyon denetimlerinde bu fark sıfırdı.

- Yeni görünen yüzeyler için ilk dört karenin arka planı izlenir. Her güçte 12 standart sahnede 316.998, 12 zor sahnede 531.780 RGB kanal örneği ölçülür.
- Tüm ekran için girdilerin eşitlendiği andan klibin sonuna kadar her grup ve güçte 4.976.640 kanal örneği sayılır. Azalma, bu örneklerin ortalama mutlak farkının 2.2’ye göre oransal düşüşüdür. Birkaç yüksek yerel hata ortalamada kaybolabilir.
- Görüntü için tüm klipte aynı güçteki Gerçek geçişe ortalama mutlak uzaklık ayrıca ölçülür. Küçük değer daha yakındır. Bu ölçü algısal kalite puanı vermez. SDR ve doğrusal FP16 kendi içinde karşılaştırılır.

## Tüm ekranda eski renk etkisi

| Grup | Güç | 2.2 | Aday | Azalma | Adayda en yüksek fark |
|---|---:|---:|---:|---:|---:|
| SDR standart | 2,00 | 0,134050 | 0,002990 | %97,77 | 10,00 |
| SDR standart | 3,00 | 0,149407 | 0,001205 | %99,19 | 11,00 |
| SDR zor | 2,00 | 0,113124 | 0,004601 | %95,93 | 1,00 |
| SDR zor | 3,00 | 0,113349 | 0,002533 | %97,77 | 1,00 |
| FP16 standart | 2,00 | 0,094134 | 0,001642 | %98,26 | 8,71 |
| FP16 standart | 3,00 | 0,108912 | 0,001437 | %98,68 | 9,81 |
| FP16 zor | 2,00 | 0,096937 | 0,003049 | %96,85 | 0,69 |
| FP16 zor | 3,00 | 0,096419 | 0,001693 | %98,24 | 0,74 |

## Yeni görünen yüzeyler ve tüm klibin görüntü hatası

| Grup | Güç | Açılan yüzeyde fark görülen örnekler | Açılan yüzeyde en yüksek fark | Gerçek geçişe uzaklık, 2.2 | Gerçek geçişe uzaklık, aday |
|---|---:|---:|---:|---:|---:|
| SDR standart | 2,00 | 0 / 316.998 | 0,00 | 0,5635 | 1,1025 |
| SDR standart | 3,00 | 0 / 316.998 | 0,00 | 4,8607 | 5,0858 |
| SDR zor | 2,00 | 4.060 / 531.780 | 1,00 | 1,4866 | 1,8405 |
| SDR zor | 3,00 | 6.973 / 531.780 | 1,00 | 6,9317 | 6,8626 |
| FP16 standart | 2,00 | 0 / 316.998 | 0,00 | 0,3674 | 0,8415 |
| FP16 standart | 3,00 | 0 / 316.998 | 0,00 | 4,1875 | 4,3155 |
| FP16 zor | 2,00 | 45.318 / 531.780 | 0,23 | 1,3548 | 1,7224 |
| FP16 zor | 3,00 | 62.906 / 531.780 | 0,34 | 7,0538 | 6,9131 |

Yüzdeler tabloda gösterilen altı basamaklı ortalamalardan hesaplandı. Bu sonuçlar oyun içi görünür iz oranını ölçmez. Ekranın tamamında en yüksek fark sıfır değil. Düşük kontrastlı ve hareket bilgisinin sıfır olduğu gürültülü yüzeyde SDR farkı bir renk seviyesine kadar çıkıyor. Ekstrapolasyonda aynı sahnelerin hiçbirinde önceki rengin etkisi görülmedi.

## Görüntüyü koruma kararı

Daha önce denenen bir sürüm bütün yeni açılan alanlarda eski rengi sıfırladı. Sabit dokulardaki ince renk oynamalarını yanlışlıkla hareket olarak değerlendiriyor ve bazı pikselleri değiştiriyordu. Bu varyant elendi. Son adayda yalnızca düşük kontrast bulunması geçmişi reddetmeye yetmiyor. 13 sabit gradyan ve 13 sabit dokulu görüntüde 2.2 ile bayt düzeyinde eşitlik sağlandı. Bu denetim SDR ve FP16’da, iki güç ve iki filtreyle geçti.

Hızlı 2’de iki sahne bu kararın nedenini gösteriyor. Örgülü yüzeyde (`mesh`) Gerçek 2’ye ortalama uzaklık 2,440’tan 2,276’ya indi. Hareketli nesnenin çizgili bir arka planla kesiştiği sahnede (`collide`) 0,561’den 2,858’e çıktı. Hareketin yönü ve doku yapısı sonuca etki ediyor.

Gerçek 2’ye uzaklık standart SDR sahnelerinde 0,5635’ten 1,1025’e yükseliyor. Gerçek 3’e uzaklık bazı zor sahnelerde azalsa da standart sahnelerde artıyor. Bu, hareketli dokuların algısal olarak kesin bozulduğu anlamına gelmez. Aynı görüntü kalitesinin korunduğunu da doğrulamıyor. Tam ekran eşitliği ve görüntü hatası için ayrı ayrı tanımlanmış sıkı testler başarısız. Bu nedenle sürüm numarası, ana paket, kurulum ve yayın etiketi değiştirilmedi.

## Doğrulama ve kapsam

- [Tekrarlanabilir SDR ve FP16 testi](../../tests/fast_surface/README.md) 128 × 72 çözünürlükte çalışır. Her iki komut da kalan sorunları raporlar ve sıfırdan farklı çıkış kodu üretir.
- [Duvar, duruş ve yön değiştirme testi](../../tests/fast_reveal.inl) iki filtrede de geçti. Duvarın yeni görünen 21.120 kanal örneğinde, filtre ve güç başına önceki rengin etkisi sıfırdı. Hızlı 2 ile 3 ayrı sonuç üretti.
- Soğuk başlangıç ve önceden hazırlanan yol iki filtrede ayrı ayrı 2.654.208 pikselde eşleşti. 1–3 kare boyunca hareket vektörü kesilmesi ve güç ayarını 2,00’a geri alma kontrolleri geçti. Daha önce bazı deneme sürümlerindeki paralel test süreçleri sonlandı. Bu satırda yalnızca kaydedilen adayın tamamlanmış kontrolleri yer alıyor.
- Komşu hız verisinde NaN ve sonsuzluk farklı sonuç üretiyordu. Komşu vektörü de büyüklük karşılaştırmasından önce geçerlilik denetiminden geçirerek düzelttik. İki filtrede de bozuk vektörler, en büyük sonlu FP16 değeri, 8 × 8 bloklar, derinlik bilgisinin kesilmesi, siyah şeritler ve ince çizgi testleri geçti. Düzeltmeden önce ve sonra sonlu girdilerde iki karşılaştırmanın sonuçları aynı kaldı.
- Normal ve kapalı biçimli renk işleme için iki SPIR-V çıktısı derlendi, doğrulandı ve ölçülen ikililerle bayt bayt karşılaştırıldı. Kaynak bütünlüğü, eski profil geçişleri ve paket kuralları denetlendi. 2.240 Gerçek → Hızlı → Gerçek dönüşü ve 67.200 güç değişimi geçti. Adres ve tanımsız davranış denetiminde ortamın izin vermediği LeakSanitizer kapalıydı. Bellek sızıntısı sonucu yok.
- Eğitimli Mochizuki modeli, fiziksel ekran kartı, gerçek oyun, FPS, VRAM ve giriş gecikmesi bu deneyde ölçülmedi. Bu dalda Windows kurulum paketi üretilmedi.

## Tekrar için teknik bilgiler

Ölçüm ortamı Vulkan 1.4, Mesa llvmpipe, LLVM 19.1.7. Standart ve kapalı biçimli renk işleme derlemeleri için Vulkan 1.3 hedeflendi. Aşağıdaki SHA-256 değerleri bu ortamda ölçülen dosyalara aittir.

| Dosya | SHA-256 |
|---|---|
| `renodx_il.spv` | `837b5f2bc7eb647c51b9f09d83ffaa9181db077f6d0e9834e6dbfa9233201602` |
| `renodx_il_ga.spv` | `90704da8bbacf341e688acdf086491918639044eccdd5e227f203dd40b42cbd9` |
