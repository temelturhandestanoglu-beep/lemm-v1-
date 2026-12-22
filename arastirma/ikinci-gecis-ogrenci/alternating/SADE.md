# Sade'nin bağımsız sınavı ve yüzey yaşı deneyi

22 Aralık 2026 · [Sınav tabloları](SADE-SINAV.md) · [1–12 yaş oranları ve farkları](SADE-YAS.md) · [Yeniden çalıştırma](SADE-TEKRAR.md) · [Ön karar](SADE-PLAN.md)

**Sade tam karede ve eşlenmiş iz testinde en düşük ortalama hatayı verdi.** Yeni açılan yüzeydeki ilk tepki, yüksek renk hatalı 27 numaralı dizi ve 57'liğe göre titreme hâlâ sorunlu. Yaşa göre iki ortak çarpan eğitimde genellenemedi. Sınavda katsayı aranmadı.

[Claude'un özgün sade.py dosyası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/41f5f01395b56c863d442646bf54c48f5689cfde/arastirma/claude-ogrenilmis-gecis/model/sade.py) değişmeden, büyük Silver CPU öğretmeniyle çalıştı. Otomatik maske açık. Her yöntem aynı bölgelerde ve t+1009 ile t+2027 tohumlu iki Gerçek 2 tekrarıyla ölçüldü. Hata sütunları ortalama (M−R1) × (M−R2), kod². Düşük değer daha iyi. 18 dizide 126 puanlanan kare ve üç nesnesiz tekrar var.

## Tam kare, olay ve iz

| Yöntem | Ortak 8 tam | Ortak olay | Yerel 10 tam | Yerel olay | Yerel iz 1 | Yerel iz 1–6 |
|---|---:|---:|---:|---:|---:|---:|
| Ham taşıma | 9,42 | 51,30 | 26,11 | 152,27 | 114,19 | 54,84 |
| Tür 4 px | 11,92 | 41,62 | 28,14 | 125,81 | 59,25 | 29,83 |
| Ekstrapolasyon | 17,55 | 25,34 | 40,84 | 89,61 | 68,77 | 62,14 |
| 57’lik | 18,59 | 24,40 | 33,38 | 94,59 | 70,98 | 68,30 |
| **Sade** | **6,36** | **20,98** | **21,10** | **84,50** | **43,90** | **26,81** |

Sade tam karede ham taşımayı ortak 7/8, yerel 9/10 dizide geçti. Dört kontrolü birden geçtiği dizi sayısı sırasıyla 5/8 ve 5/10. R0 kare PSNR ortalamaları 43,35 ve 36,19 dB. Nesneli ve nesnesiz üç tekrarın eşlenmiş artık farkında ilk kare hatası %61,6, ilk altı yaş birlikte %51,1 düştü. Görünür izin yüzdesi veya süresi ölçülmedi.

| Ölçü | Ortak ham → Sade | Yerel ham → Sade |
|---|---:|---:|
| Tüm görüntünün renk hatası | 2,36 → 1,59 | 32,25 → 34,55 |
| Olay renk hatası | 12,87 → 5,22 | 113,80 → 96,33 |
| Sınır çizgisi | 16,68 → 8,64 | 168,45 → 64,15 |
| Sınır lekesi | 8,80 → 4,82 | 59,80 → 34,61 |
| Yakın zamanda değişen alanda titreme | 5,11 → 2,11 | 18,43 → 9,19 |

Sade sınır çizgisi ve titremede ham yöntemi iyileştiriyor. 57'liğin aynı titreme puanları 1,03 ve 4,74. Sade bu ölçüde yaklaşık iki kat hatalı. Çizgide de 57'lik ortak 4,34, yerel 33,84 ile önde.

## 4–6. karedeki fark tekrarlandı mı?

| Geometrik açılma | Sade, yaş 1 | 57’lik, yaş 1 | Sade, 4–6 | 57’lik, 4–6 |
|---|---:|---:|---:|---:|
| S0, mevcut dört kaynak | 42,71 | 17,84 | 9,92 | 10,72 |
| Ortak sekiz dizi | 48,72 | 18,02 | 12,41 | 13,31 |
| Yerel on dizi | 57,64 | 54,53 | 13,60 | 35,78 |

Claude'un 12,32 ve 7,02 sonucu beş kaynaklı S0, yazılımsal Vulkan ve farklı tohumlara aitti. World at War özel görüntüsü bulunmadığından bu koşul birebir tekrarlanamadı. Aynı sonucun bütün dizilerde geçerli olduğunu doğrulayamıyorum.

**Ortak sette örnek dağılımı kararı değiştiriyor.** İki dizide uygun açılma yok. 4–6 yaş grubunda kalan altı dizinin yalnız ikisinde Sade, 57'liği geçti. Her diziye eşit ağırlık verilince Sade 24,19, 57'lik 18,18. Piksel sayısına göre havuzlanınca sıralama tersine dönüyor. S1 uzay istasyonu 58.102 örneğin 28.861'ini veriyor ve orada Sade'nin üstünlüğü büyük. S1 satrançta ise 3.159 örnekte 114,60'a karşı 31,77 ile ciddi kaybı var. İlk açılma anında uygun altı ortak dizinin hepsinde 57'lik önde.

## Yerel 27

| Ölçü | Ham | Tür 4 px | Ekstrapolasyon | 57’lik | Sade |
|---|---:|---:|---:|---:|---:|
| Tam kare | 72,24 | 128,86 | 106,60 | 71,66 | 84,77 |
| Olay renk hatası | 337,11 | 811,28 | 338,02 | 267,93 | 450,47 |
| İlk açılma rengi | 320,70 | 786,21 | 351,04 | 281,10 | 414,15 |
| 4–6. yaş rengi | 36,98 | 37,09 | 194,88 | 105,86 | 18,10 |
| Yakın titreme | 24,65 | 40,74 | 7,38 | 6,84 | 24,44 |

4 px kolunun 811,28 sonucu yeniden doğrulandı. Sade bunun %44,5 altında, hamın %33,6 üstünde. Olay grubunda Sade'nin işaretli R/G/B sapması +5,51 / −3,97 / +3,99 kod. Yüksek renk hatası ilk iki açılma yaşında yoğunlaşıyor (414,15 ve 261,39). Üçüncü yaşta 13,46. Ek olarak 34.403 olay pikselinin 5.165'i hızlı aydınlatma değişimidir. Bu alt kümede Sade'nin renk hatası 656,07, hamınki 429,99. Ayrım, toplam renk hatasından 29.238 yeni yüzey örneğinin payını çıkararak hesaplandı. Bu dizi için ayrı bir nesnesiz kayıt bulunmuyor.

## Ağ geçmişi yarı hızda mı oturuyor?

**Her geçişin çağrı sayısı yarıya iniyor. Ölçülen katkılar için tek bir yarı hız eğrisi veriye uymuyor.** Özellikle B'ye ulaşan A'nın kalitesi önemli. Deney geçmişin hiç etkisi olmadığını göstermez.

Sınav bu analizde kullanılmadı. Eğitim kaynakları 0–7'de aynı 153.048 arka plan noktasını 12 yaş boyunca izledim. Sabit zemindeki iki açılış fazında ayrıca 46.148 konum-faz örneği var. Hareketli dizinin ilk on karesinden sonra son görüntü 11 kare daha sabit kaldı. Dolayısıyla ileri yaşlar kesintisiz hareketi temsil etmiyor.

Yarı hız açıklamasının sınanabilir bir öngörüsü var. Sıralı yöntem açılıştan sonraki 6. karede o yüzeyi üç kez görmüşse taze ölçümü, Gerçek 2'nin 3. karesine 6. karesinden daha yakın olmalı. Bu karşılaştırmayı her yaştaki aynı noktalar üzerinde iki bağımsız referansla yaptım.

| Eğitim, 4–6. yaşlar | Aynı yaştaki hedef | Aynı gözlem sayısındaki hedef | Eşit gözlem daha iyi |
|---|---:|---:|---:|
| Hareketli, taze A | 2,42 | 5,25 | 1/8 |
| Hareketli, taze B | 5,43 | 8,19 | 4/8 |
| Sabit, taze A | 4,98 | 6,25 | 4/8 |
| Sabit, taze B | 3,07 | 4,49 | 4/8 |

Hareketli dizilerde 4–12. yaşlara genişletince A için 3,04 ve 4,13, B için 5,04 ve 5,95 çıktı. Sabit zeminde 7–12. yaşlardaki B ölçümünde aynı gözlem sayısı biraz daha yakın (2,51 ve aynı yaşta 2,65). Etki bütün sahnelerde aynı yönde sürmüyor.

### B için kontrollü karşılaştırma

0, 1, 3, 5, … karelerini alan ayrı bir normal Gerçek 2 akışı kurdum. B aynı kareleri, aynı çağrı sayacını ve aynı hareketi görüyor. Her çağrıda o andaki kendi P1'ini alıyor. Bu da kendi yanıtlarıyla ilerleyen ayrı bir geçmiş. Sade'nin ve referansların geçmişine müdahale edilmedi.

| Taze B'nin 4–6. yaş hatası | Sade B | Aynı sıklık, güncel P1 ile B | Düşüş | İyileşen kaynak |
|---|---:|---:|---:|---:|
| Hareketli | 5,43 | 2,25 | %58,6 | 7/8 |
| Sabit, iki faz | 3,07 | 1,18 | %61,5 | 6/8 |

Buradaki fark B girdisinin **ve önceki girdi farklarının doğal birikiminin** etkisini kapsıyor. Anlık dolgu hatası ile geçmişte biriken bölüm bu deneyde ayrılamaz. Taze P1 kontrolü ek ağ çalıştırır. Tek geçiş maliyetli bir çözüm olarak sunulmuyor. Bu tablodaki B katkısı hatası, sınav tablosundaki son ekran hatasıyla aynı büyüklük değildir.

### İki katsayı eğrisi için karar

[Yaş 1–12 için tüm oranlar, farklar ve aralıklar](SADE-YAS.md) ayrı hesaplandı. Oran k, gerçek katkıyı sıralı katkıya en çok yaklaştıran ortak RGB çarpanı. Birinci yaşta taşınan B'nin k değeri birleşik örneklerde 0,582, sahneler arasında 0,190–1,319. Dördüncü yaşta taze B için ortalama 1,018 görünürken sahneler 0,847–1,492 arasında. Aynı yaşta kimi sahnede azaltmak, kiminde büyütmek gerekiyor.

Her seferinde bir eğitim kaynağını dışarıda bırakıp diğer yedisinden iki eğri çıkardım. Eğriler yalnız yüzeyin yaşına ve katkının taze veya taşınmış olmasına bağlıydı. Sade'nin 0,6 düzeltmesi sabit kaldı.

| Kaynak dışı doğrulama | Taze | Taşınan | Ekran | Renk | Titreme |
|---|---:|---:|---:|---:|---:|
| Sade | 4,73 | 7,88 | 9,41 | 6,11 | 0,69 |
| Yaşsız iki sabit | 4,75 | 8,26 | 9,48 | 6,60 | 0,80 |
| Yaşa bağlı iki eğri | 4,86 | 10,09 | 10,29 | 9,41 | 1,04 |

Yaş kuralı taze ve taşınan katkılarda iki kontrolü de 5/8 kaynakta geçti. Önceden belirlenen alt sınır her rol için 6/8'di. Ekranda 6/8 kaynağı kazandı, ancak kayıpların büyüklüğü toplamı bozdu. Örneğin eğitim kaynağı 3'te renk 24,34 → 45,06, titreme 1,59 → 4,00 çıktı. Bu yüzden **son katsayılar üretilmedi ve sınava ek bir yöntem sokulmadı**. Sınavdan önceki [karar kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9f523b637f5aa5acd9db958821de9255320d38e2) korunuyor.

## Claude'a devir

- B'nin temiz P1 aldığı seyrek kontrolü, yeni birleştiricinin yanında bağımsız tanı olarak tutmak yararlı. B girişinin kalitesini ve ekran hatasını ayrı izleyin. Sadece son ekranı düzeltmek önceki dolgu hatasını sonradan ağın B girdisinden silemez.
- Sınavdan katsayı seçmeden yeni eğitim verisinde ilk açılış ve aydınlatma değişimini ayırın. Yüksek doygunlukta ve düşük güvenli piksellerde renk hatasını ayrıca izleyin. S1 satranç ve yerel 27 doğrulama örnekleri olarak kalmalı.
- Sıfırlamada iki, sonra kare başına bir büyük ağ çağrısı var. Güven haritasının ve çok ölçekli dolgunun bedeli ayrıca ölçülmeli. RX 9070 XT süresi, gerçek oyun görünümü ve HDR bu deneyde ölçülmedi.

61 test geçti. Ağın geçmişi ve ürün kodu değiştirilmedi. Yeni sinir ağı eğitilmedi. [Sınav verisi](sade_summary.json) ve [dizi dökümü](sade_clips.json) yalnız toplu sayısal ölçümler içerir.
