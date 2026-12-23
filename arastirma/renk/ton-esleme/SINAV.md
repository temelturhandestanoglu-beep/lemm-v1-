# Ton ve renk eşleme: yeni yöntem, geçme sınırları

**Yazıldığı an:** 23 Aralık 2026. Bu sayfa, aşağıdaki sahnelerin sonucu görülmeden önce depoya konur. Sahneler bir kez puanlanır.
Sonuç bu sayfanın altına eklenir; sınırlar sonradan değişmez.

## Neden

Menüdeki **Ton ve renk eşleme** ayarı %100'de bile NR'nin yaptığı ışık ve renk kaymasının çok azını geri alıyor. 22 Aralık World at
War kaydında (3,00 güç, %100) parlak yerler 210,3 → 173,5 → 176,8, koyu yerler 21,9 → 31,9 → 31,9 (oyun → NR → ekran).

## Yöntem

NR'nin bir renge o bölgede **ortalama** ne yaptığı ölçülür ve yalnız o geri alınır. Düzeltme, oyunun kendi yüzey renginin
fonksiyonudur. NR'nin o ortalamadan ayrılan her şeyi (doku, çizgi, küçük gölge) olduğu gibi kalır. Önceki kareden hiçbir şey okunmaz.
Sayısal karşılığı [`ton_esleme.py`](ton_esleme.py), ölçüler [`olculer.py`](olculer.py). İkisi de bu sayfayla birlikte donduruldu.

Kullanıcının şartı: **NR'nin ayrıntısı kısılmayacak.** Bu, ayrı ve zorunlu bir sınırdır (A).

## Ayar sahnelerinde (görülmüş, 10 sahne × 4 yöntem = 40 kayıt)

Büyük Mochizuki modelinin gerçek cevabı, 640×384, kendi piksel ölçüsünde kesitler; Sade ve Ekstrapolasyon, 2,00 ve 3,00.

| | NR | bugünkü ayar %100 | yeni yöntem %100 |
|---|---|---|---|
| Işık sapması (geniş ton, kod) | 12,97 | 11,01 | **4,55** |
| Renk sapması (en kötü kanal, kod) | 18,38 | 15,66 | **5,88** |
| Koyu yerin kayması | +10,7 | +8,8 | **−0,4** |
| Parlak yerin kayması | −30,1 | −16,6 | **−4,0** |
| Doygunluk (oyun = 1) | 0,83 | 0,85 | **1,02** |
| NR ayrıntısının kalan payı, inceden iriye altı ölçek | 1 | 0,980 0,983 0,983 0,982 0,982 0,986 | 0,991 0,992 0,992 0,990 0,984 0,980 |
| Titreme (kod) | 0,43 | 0,43 | **0,34** |

## Sınırlar

Hepsi görülmemiş sahnelerde, kaydırıcı %100'de, 8 bite yuvarlanmış çıktıda. "Ortalama" bütün kayıtların ortalamasıdır.

**A. Ayrıntı (zorunlu)**
1. İnce ve orta ölçeklerin (1–4) her birinde ortalama pay ≥ 0,980 ve aynı kayıtlarda bugünkü ayarınkinden düşük değil.
2. İri ölçeklerde (5–6) ortalama pay ≥ 0,970.
3. Hiçbir kayıtta 1–4. ölçeklerin payı 0,950'nin altında değil.

**B. Işık ve renk**
4. Işık sapması NR'ye göre en az %50, bugünkü ayara göre en az %40 azalır.
5. Renk sapması NR'ye göre en az %50 azalır.
6. Doygunluk oyunun 0,95–1,08 katı.
7. Koyu yerde ortalama kayma en çok ±2,0; parlak yerde en çok ±7,0 kod.

**C. Bozmama**
8. Hiçbir kayıtta ışık sapması NR'nin kendisinden büyük değil.
9. Geniş tonda oyundan NR'ye göre 4 koddan çok uzaklaşan alan ortalama ≤ %3; 10 koddan çok uzaklaşan ≤ %0,3.
10. Güçlü kenar çevresinde NR'ye göre 8 koddan çok kötüleşen pay ortalama ≤ %3.
11. Titreme ortalaması NR'ninkini geçmez; hiçbir kayıtta 1,15 katını aşmaz.
12. Oyunda siyah değilken siyaha yapışan piksel ortalama ≤ %0,3.
13. Hareketli nesneli sahnelerde geniş pompalanma ortalaması NR'ninkini, ince titreme 1,05 katını geçmez.
14. NR'nin hiç değiştirmediği resim bire bir aynı kalır.

A'dan biri kalırsa yöntem ürüne girmez. B ya da C'den biri kalırsa "kaldı" yazılır, neden bulunur; düzeltilen yöntem yeni görülmemiş
sahne ister.

## Sahneler

Sabit kayan kesitler (14): kemer, gemi, neon, motosiklet, motor, gi_renk, mermer, kar, isinizleme, bilimkurgu, araba, fsr4 ve World at
War'ın iki menü ekranı (yazı). Kesit yerleri bakmadan, "6×6 ızgarada parlaklık sapması en büyük yer" kuralıyla seçildi. Her biri
Sade ve Ekstrapolasyon, 2,00 ve 3,00: 56 kayıt. Hareketli nesneli sahneler (5): silah-hizli, zipla, kovalama, cakma, uzak; Sade 2,00 ve
3,00: 10 kayıt.

Oyun resimleri depoya girmez. Ağ yazılımsal sürücüde koştu; bu sayfadaki hiçbir sayı RX 9070 XT hızı ya da oyun sonucu değildir.

---

## Birinci sınavın sonucu: KALDI (11/14)

Yöntemin `88e11f1b` kaydındaki biçimi, 56 + 10 kayıt, bir kez puanlandı. Bütün sayılar [`sinav1.json`](sinav1.json).

| No | Sınır | Sonuç | |
|---|---|---|---|
| 1 | İnce ve orta ayrıntı ≥ 0,980, bugünkü ayardan düşük değil | 0,974 0,978 0,982 0,984 (bugünkü ayar 0,987 0,991 0,993 0,995) | **kaldı** |
| 2 | İri ayrıntı ≥ 0,970 | 0,987 0,992 | geçti |
| 3 | En düşük kayıt ≥ 0,950 | 0,886 (World at War menüsü, Ekstrapolasyon 3,00) | **kaldı** |
| 4 | Işık sapması | 9,60 → 3,68 (−%62; bugünkü ayar 7,57, ondan −%51) | geçti |
| 5 | Renk sapması | 12,95 → 4,42 (−%66; bugünkü ayar 10,23) | geçti |
| 6 | Doygunluk 0,95–1,08 | 2,14 (NR 2,09) | **kaldı**, ölçü hatalı |
| 7 | Koyu / parlak kayma | +6,3 → −0,2 / −12,2 → −1,5 | geçti |
| 8 | En kötü ışık oranı | gemi 8,64 → 5,72 | geçti |
| 9 | Geniş tonda kötüleşen alan | %0,70 / %0,001 | geçti |
| 10 | Kenar çevresi | %0,46 | geçti |
| 11 | Titreme | 0,542 → 0,438; en kötü 1,11 katı | geçti |
| 12 | Siyaha yapışan | %0,03 | geçti |
| 13 | Hareketli sahneler | ince 0,900 → 0,582, geniş 0,791 → 0,411 | geçti |
| 14 | NR değiştirmediyse aynı | 0 | geçti |

**Neden kaldı.** NR genelde karşıtlığı düşürür (koyuyu açar, parlağı söndürür), bu yüzden düzeltme karşıtlığı geri verir. Ama yazıda
ve mermer dokusunda NR karşıtlığı **artırıyor**. Orada ortalamayı geri almak NR'nin keskinleştirdiğini de geri alıyordu. Zorunlu şart
çiğnendiği için bu biçim ürüne girmedi.

6. sınırın ölçüsü yanlıştı: World at War menüsünün neredeyse hiç rengi yok, orana sıfıra yakın bir sayıyla bölünüyor. Sınır yine de
"kaldı" sayıldı; ikinci sınavda ölçü bütün kayıtların toplamından hesaplanır.

## Değişen tek şey: karşıtlık kuralı

Düzeltmenin bir yüzey içinde değişen payı NR'nin yerel karşıtlığını artırıyorsa alınır, azaltıyorsa atılır (`ton_esleme.py`, `duzeltme`).
Görülmüş 24 sahnede (Sade ve Ekstrapolasyon 3,00), ince ve orta dört ölçeğin payı:

| | kuralsız | kuralla | bugünkü ayar |
|---|---|---|---|
| Ayar sahneleri | 0,989 0,991 0,991 0,988 | 0,992 0,994 0,994 0,992 | 0,980 0,982 0,983 0,981 |
| Birinci sınavın oyun sahneleri | 0,983 0,985 0,989 0,991 | 0,995 0,996 0,997 0,996 | 0,985 0,992 0,995 0,997 |
| World at War menüleri | 0,903 0,918 0,928 0,935 | 0,998 0,999 0,998 0,994 | 0,989 0,985 0,982 0,980 |

Işık sapması aynı sahnelerde 4,96 → 5,02, 4,46 → 4,39 ve 1,52 → 1,74 kod; yani kural ışık düzeltmesinden neredeyse bir şey almıyor.

## İkinci sınav

Sınırlar birinciyle aynı, yalnız 6. maddenin ölçüsü değişti: **doygunluk = bütün kayıtlarda (en büyük − en küçük kanal) toplamının
oyununkine oranı, 0,95–1,08.** 14 madde, bir kez puanlanır.

Sabit kayan kesitler (10): araba2, gi_yansima, helmet, waw_renk ikişer, orman ve waw_koyu birer kesit. Bu resimlerin hiçbiri renk
çalışmasında kullanılmadı. Yerler yine bakmadan, aynı kuralla seçildi (ikincisi birinciyle örtüşmeyenlerin en büyüğü). Dört yöntem:
40 kayıt. Hareketli sahneler (10): kask-siva, kask-panel, duvar-iki, silah-dar, kosu-karanlik, direk, egilme, arac, namlu,
gece-yuruyus; Sade 2,00 ve 3,00: 20 kayıt.

---

## İkinci sınavın sonucu: GEÇTİ (14/14)

Yöntemin `1835c64b` kaydındaki biçimi, 40 + 20 kayıt, bir kez puanlandı. Bütün sayılar [`sinav2.json`](sinav2.json).

| No | Sınır | Sonuç |
|---|---|---|
| 1 | İnce ve orta ayrıntı ≥ 0,980, bugünkü ayardan düşük değil | 0,998 0,999 0,999 0,997 (bugünkü ayar 0,990 0,993 0,993 0,993) |
| 2 | İri ayrıntı ≥ 0,970 | 0,989 0,981 (bugünkü ayar 0,994 0,996) |
| 3 | En düşük kayıt ≥ 0,950 | 0,993 (helmet, Ekstrapolasyon 3,00) |
| 4 | Işık sapması | 8,63 → 3,86 (−%55; bugünkü ayar 7,52, ondan −%49) |
| 5 | Renk sapması | 13,54 → 4,82 (−%64; bugünkü ayar 11,66) |
| 6 | Doygunluk 0,95–1,08 | 1,007 (NR 0,800, bugünkü ayar 0,827) |
| 7 | Koyu / parlak kayma | +6,3 → −0,1 / −12,1 → −0,1 |
| 8 | En kötü ışık oranı | waw_koyu 9,88 → 6,38 |
| 9 | Geniş tonda kötüleşen alan | %0,37 / %0,001 |
| 10 | Kenar çevresi | %0,45 |
| 11 | Titreme | 0,520 → 0,462; en kötü 1,00 katı |
| 12 | Siyaha yapışan | %0,03 |
| 13 | Hareketli sahneler | ince 0,683 → 0,567, geniş 0,603 → 0,417 |
| 14 | NR değiştirmediyse aynı | 0 |

Görünen kusurlar: en iri gölgelerde (32 pikselin üstü) NR'nin payının yaklaşık %2'si gider; NR'nin tek bir küçük yüzeyde yaptığı farklı
kayma (World at War'da pencerenin maviliği, lambanın parlaklığı) tam geri dönmez; ince beyaz HUD çizgileri NR'deki gri hâliyle kalır,
onu HUD koruması onarır.
