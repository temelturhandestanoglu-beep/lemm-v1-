# Sade'de eski kenar çizgisi: neden, kural, sınav (23 Aralık 2026)

## Oyunda görülen
Mustafa'nın Cronos videoları (22 Aralık 23:31 ve 23:32, ikisi de 3,00 güç, XeFG 2x). Sade'de hızlı kamera dönüşünde kaskın bir kare önceki dış çizgisi karanlık duvarda kalıyor. Ekstrapolasyon videosunda görülmedi. Çizginin uzaklığı kamera hızıyla büyüyüp küçülüyor, yani birikmiyor, her karede yeniden oluşuyor. "Bunun dışında görüntü çok güzel."

Günlükler (Cronos, CoD2, WaW): hata yok. Cronos NR GPU ortalaması Sade 5,14 ms, Ekstrapolasyon 4,65 ms.

## Neden
- `il.comp` adım 0'da ekranda sabit yazılar için bir istisna var: görüntü yerinde aynı kaldıysa eski artış yerinde kullanılır, hareket ve kutu sınavları atlanır. Kaskın arkasından çıkan düz duvar da yerinde aynı görünür. Kask sahnelerinde açılan şeridin %69–96'sı bu istisnaya girdi. Hareket sınavı tek başına %96–100'ünü reddederdi.
- İstisnanın başladığı ve bittiği yer, kaskın bir önceki yeri. Çizgi o sınır. Yalnız taşınan öteki geçişte var, bu karenin kendi ölçümünde yok.
- 3,00 güçte derinlik sınırı (`boost_depth`) aynı şekli ikinci kez çiziyor.
- Ortak Hızlı'da da var, Sade'den biraz güçlü.

## Denenen ve bırakılanlar
| Aday | Sonuç |
|---|---|
| Açılan şeridi hareketle bulup orada başka hesap (üç türü) | Çizgi 0,69 → 0,44 en iyisinde. Şeridin sınırında yeni bir kenar oluşturuyor. |
| İnce ayrıntıyı sınırlamak | 0,69 → 0,32–0,65 |
| Renk ağırlıksız ortalama | Çizgi gidiyor, Gerçek 2'ye uzaklık ve ayrıntı bozuluyor (4,43 → 4,60–4,69, ayrıntı 0,979) |
| Tek adımda komşu okuma | **Hatalı tasarım.** Adım 1 aynı görüntünün üstüne yazıyor, komşular gerçek ekran kartında karışırdı. Adım 7 ile ayrıldı, bütün ölçümler ayrılmış halle yeniden yapıldı. |

## Kural
Önceki kareden gelen her şey ekrana yalnız benzer renkli dokuz noktanın ortalamasıyla girer. İnce ayrıntı bu karenin ölçümünden gelir, öteki geçişe uydurulmuş bir eğimle. Hareketsiz yerde iki ölçüm de olduğu gibi kalır. Ağın girdisi, geçmişi, Ortak Hızlı ve Ekstrapolasyon değişmez. Ek ağ çağrısı, bekleme, yeni arabellek yok. Ekran kartındaki süresi ölçülmedi.

Kod: dal `work/lemmylevni-2.1.17-sade-test`, kayıt `543836c3`.

## Ayar sahneleri (kask, ani ışık)
Çizgi 2,00'da 0,69 → 0,02, 3,00'da 0,91 → 0,00. Gerçek 2'ye uzaklık 4,43 → 4,33. Tek/çift kare farkı 0,88 → 0,73. Ayrıntı 0,990 → 0,989.

## Sınav (10 görülmemiş sahne, sınırlar `ON-KAYIT.md`, kayıt `67736779`)
**Kaldı.** Sınırların bir kısmı aşıldı.

| | 2,00 Sade | 2,00 yeni | sınır | 3,00 Sade | 3,00 yeni | sınır |
|---|---:|---:|---|---:|---:|---|
| Eski kenar çizgisi | 0,304 | 0,094 | geçti | 0,157 | 0,105 | kaldı (−%33, sınır −%50) |
| Eski resmin baskısı | 0,121 | 0,103 | kaldı (−%15, sınır −%40) | 0,162 | 0,114 | kaldı (−%30) |
| Gerçek 2'ye uzaklık | 2,915 | 2,864 | geçti | – | – | – |
| Ayrıntı gücü | 0,995 | 0,992 | geçti | 1,007 | 1,005 | geçti |
| Oynama | 1,176 | 1,181 | kaldı (+%0,4) | 1,278 | 1,263 | geçti |
| Tek/çift kare farkı | 0,646 | 0,640 | geçti | 0,684 | 0,697 | kaldı (+%2) |

Sahne sınırı: 2,00'da kalan yok. 3,00'da `hizli-cit` tek/çift 2,17 → 2,44 (Ortak Hızlı 3,36) ve `ileri` oynama 0,75 → 0,87 (Ortak Hızlı 0,82).

Gerçek 2'nin kendi değerleri: çizgi 0,096, baskı 0,108. Baskı sınırı bu taban düşünülmeden konmuş, yine de kaldı sayıldı.

3,00'daki titremenin olası nedeni: derinlik ve güven sınırı kalkınca ek kazanç çitte ve yürüyüşte de tam veriliyor. Denenmemiş aday: kazancı güvenin yerel ortalamasıyla yumuşakça kısmak. Yeni kural sayılır, yeni sahnelerle sınav ister.

Hepsi yazılımsal Vulkan, 640×384, Mochi'nin gerçek büyük ağı. Oyun ve RX 9070 XT değil.
