# Bant · 3,00 · İki artışın yönü ve renk değişimi

**Ellipse, koyu düz yüzeyin ortalama izini %48,54 ve dalgalanmasını %21,32 azalttı.** Alt vekilin 90 Hz akışında ikinci ve üçüncü karelerde iz yeniden büyüdü. Ani ışık hatası %10,75 arttı. İnce çizgilerde 474 yeni renk adımı var. 3,00 geçmedi. V3 kullanımda.

## Yerel model nasıl değişti?

[Önceki deneyde](FLOW.md) zeminin rengi değiştiğinde iki artıştan çıkarılan renk yanıtı yetersiz kaldı. [Yeni tanıda](CALIBRATION.md), küçük ikinci artışlar ile NVIDIA üçüncü görüntüsüne gereken değişim arasında sıkça ters yön görüldü. Renkten bağımsız tek bir doğrultu yerine iki artışın ortak ve farklı bileşenlerini ayrı öğrenmeyi denedik.

X girdisi, P birinci ve Q ikinci geçiştir. a = P − X, b = Q − P, s = a + b ve t = b − a. Ortak yönden sapma t − s(sᵀt)/(sᵀs + ε), bağıl yön değişimi (sᵀt)/(sᵀs + tᵀt + ε). Burada ε = 12/255². İki özellik de aynı merkezde hesaplanır. [22 vektörün](bandbasis.py) her biri için kanallara özgü ve üç kanalın ortalamasına bağlı iki katsayı var. Katsayılar dahil tüm şekil ve renk girdileri tek piksele aittir. Ölçülen değişimin geçmiş düzeltmesi Flow ile aynı tutuldu. Yalnız geçici düzeltmeden önceki renk kestirimi değişti.

[15 eğitim çözümünün](evidence/bandfit.json) her birinde aynı 96 bölgede hem sınırlama öncesi hem sonrasında X uzaklığı en az 14,03, Q uzaklığı en az 1,94 ve N1 hatası en çok 7,46. Bunlar eğitim koşullarıdır. Ayrı sahne başarısı göstermez. Sector ve Canal doğrusal birleşimi tek başına kullanır. Ellipse küçük ve uyumlu değişimlerde renk bileşeni zayıfsa yön kestirimine ek ağırlık verir. Quartz küçük ve uyumlu değişimlerde ortalama artışa ağırlık verir. Canal ve Quartz için eğitim sırasında N1 üst sınırı ayrıca 7,40’a indirildi. [Dört model](bandplan.py) son sınavların sonuçlarını görmeden sabitlendi.

## Yazılımsal Vulkan

Sütunlar hata ortalamasıdır. Işık sütunu 18 koşuldaki ilk altı karenin hatasıdır. Duvar, eş parlaklıkta renkli yüzeydir. Son iki sütunda sırasıyla 192 ve 2.304 koşullu işlemci çizgi sınavlarında, eş parlak iki çizgi arasında V3 rengi sabitken gözlenen yeni adımlar var. Tüm sütunlarda düşük değer daha iyi.

| Yöntem | Düz koyu iz | Dalga | Koyu doku iz | Dalga | Duvar iz | Dalga | Işık | Çizgi | Geniş |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 | 0 | 0 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 | 196 | 2.862 |
| Axial | 0,05918 | 0,06492 | 0,64509 | 0,67376 | 0,34377 | 0,44459 | 0,71720 | 496 | 6.898 |
| Sector | 0,07273 | 0,07895 | 0,52457 | 0,56098 | 0,32604 | 0,41080 | 0,72990 | 492 | 7.326 |
| Canal | 0,07930 | 0,07983 | 0,52589 | 0,55507 | 0,32352 | 0,41129 | 0,72193 | 482 | 7.262 |
| Ellipse | 0,04964 | 0,05868 | 0,52098 | 0,54260 | 0,31539 | 0,40766 | 0,79133 | 474 | 6.928 |
| Quartz | 0,11909 | 0,08379 | 0,54180 | 0,56188 | 0,34179 | 0,41736 | 0,74406 | 482 | 7.272 |

Ellipse düz koyu zeminde sekiz koşulun yedisinde hem izi hem dalgalanmayı azalttı. Koyu dokudaki iz ve dalgalanma ortalamaları %36,48 ve %16,43 azaldı. Renkli duvarda iz %22,64, dalgalanma %5,74 azaldı ama dalgalanma sekiz koşulun dördünde arttı. Işık sınavında 18 koşulun onunda kayıp var. En büyük artış orta parlaklıkta alt vekilin beşinci kare parlamasında +0,75383. [Özetler](evidence/band_summary.json) ve [kayıp dökümü](evidence/band_regressions.json).

## 90 Hz koşulunda ilk kazanım neden kayboluyor?

[On ham kaydı okuyan betik](bandtail.py), her vekili ve kare hızını ayrı ele alır. Düz koyu yüzeyde en büyük iz kaybının görüldüğü alt vekilin 90 Hz kaydı aşağıda. Son iki sütun ardışık hata değişiminin büyüme ve sönme bileşenleridir. İkisi de dalgalanma ölçüsüne pozitif eklenir. İşaret değişimi bu üç yöntemde sıfır.

| Yöntem | 1. kare | 2. kare | 3. kare | Kuyruk | Büyüme | Sönme |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,09719 | 0,06998 | 0,05493 | 0,02474 | 0,00356 | 0,06278 |
| Axial | 0,07674 | 0,06961 | 0,07444 | 0,04581 | 0,00838 | 0,04423 |
| Ellipse | 0,05788 | 0,09725 | 0,11184 | 0,05593 | 0,03430 | 0,03302 |

Toplam dalgalanma farkı yalnız +0,00098. Büyüme tek başına +0,03074. Sönmenin azalması bu artışın büyük bölümünü gizliyor. Büyüme katkısı iç bölgede 0,00113’ten 0,02536’ya, kenarda 0,00243’ten 0,00894’e çıktı. [Bütün koşullar](evidence/bandtail.json). Fiziksel neden konusunda ayrı müdahale deneyi gerekiyor.

## İşlemci, sabit görüntüler ve sayısal denetim

- [43.200 kare](evidence/long_band.json), 48 × 27 ve 80 × 45, 30, 45, 60, 90 kare/sn, iki başlangıç ve iki vekil. İlk ve ikinci 12 saniyede aynı yol doğru ve bozuk hareket vektörleriyle izlendi. Ellipse’in zamansal hatası doğru vektörle 5,4283’ten 3,6811’e, bozuk vektörle 5,7813’ten 4,0969’a indi. Bozuk vektörle duruşta RGB hatası 32 koşulda da yükseldi. Genel tepe kare hatası 18,2694 (48 × 27, 60 Hz, ince doku, faz 1, kare 1300), piksel hatası 97,3296 (48 × 27, 45 Hz, ince doku, faz 0, kare 927). En büyük 5 × 5 hata 15,0364 (80 × 45, 90 Hz, ince doku, faz 1, kare 1746, sol üst 34 ve 19). Bunlar farklı gözlemler.
- [48 yeni yarı saydam hareket akışı](VEIL.md). Dört yöntemin hiçbiri zamansal hata bakımından 48 koşulda gerilemedi. Buna rağmen son sabit görüntüde 36–48 kayıp, hareket sırasında açılan boş alanlarda 202–303 yeni renk adımı var. Sabit sahne ile hareketli karşılaşmanın ayrı raporları korunuyor.
- [Bir kodluk değişim ve eşik integrali](BANDSTEPS.md). İki geçiş ters yönde değişince yerel renk hatası artabiliyor. P’yi değiştirip Q’yu sabit tutunca Ellipse 5.260 yeni renk adımı üretti. Eşikleri sürekli gezdirirken ortalama 6.296,18 oldu.
- [Tek Witcher 3 sahnesi](BANDENERGY.md). Ellipse için N3 RMS 4,05875’ten 3,97546’ya düştü. 288 bölgenin 215’inde N3 geriledi. N1 RMS 7,61032’den 7,67830’a çıktı. Aynı sahnedeki üç stil, gerçek NVIDIA hareket kaydı sayılmaz.
- [Sayısal ret](BANDPARITY.md) ve [toplama sırası deneyi](BANDORDER.md). Dört bankada tekrarlanan aynı gri örnek Ellipse’te 12 kanal karşılaştırmasında sınırı aştı. Alternatif sıralama ilk sonucu değiştirmedi. İlave koyu hareket bankasında ihlal yok. Derlenmiş Ellipse’te 674 okuma, 131 yazma, 15 bariyer aynı, statik aritmetik sayısı 10.754’ten 10.992’ye çıktı. Bunlardan gerçek FPS hesabı yapılamaz.

[Doğrulama ve tekrar](BAND-REPLAY.md). Tüm adaylar reddedildi. 2,00 ve 1,00 bağımsız değerlendirme için bekliyor. Ürün ayarları korunuyor. RX 9070 XT oyun kaydı, kare süreleri, düşük yüzdelik FPS, gecikme ve uzun süreli kararlılık doğrulanmadı.
