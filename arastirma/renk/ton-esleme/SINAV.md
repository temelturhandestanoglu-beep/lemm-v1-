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
