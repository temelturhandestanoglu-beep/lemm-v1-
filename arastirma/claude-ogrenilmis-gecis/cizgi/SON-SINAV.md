# Toplu paketin son sınavı (sınır yazımı)

24 Aralık 2026, 11:33. Hiçbir yeni sahne puanlanmadan önce yazıldı. Bir kez puanlanır; tutmayan sınır "geçti" diye yazılmaz.

## Sınanan
`f22768a4`: Sade V1, V2, V3 aynı motorda ve menüde.

- V1: 23 Aralık akşamı oyunda denenen paket (`ea986d71`), gölgelendirici `944dcf70…`
- V2: 24 Aralık 05:59 paketi (`f62a7741`), gölgelendirici `b76fe640…`
- V3: 24 Aralık 08:33 paketi (`b744cd7f`), gölgelendirici `9ecd609f…`

## Yeni sahneler
Mochi'nin gerçek büyük ağı, 640x384. Yeni tohum, yeni duvar, figür ve kamera yolları; hiçbir ayarda ve önceki sınavda kullanılmadı (`sinav9_veri.py`, `sinav9_veri2.py`).

- Cronos yolu (HDR, derinlik, titretme, gren), 6 × 12 kare: k-pas, k-seramik, k-gece, k-beyaz, k-kosan, k-geri (kamera birden ters döner, iki karelik ışık)
- Eski oyun yolu (8 bit, derinlik yok), 4 × 10 kare: m-beton, m-tahta, m-siper, m-kosan

## Sınırlar, 2,00 ve 3,00
1. **V1 aynı mı:** yeni motorun V1'i o akşamki motorla bit bit aynı.
2. **V3 = V2:** en çok 1 basamak, en çok milyonda 1 değerde.
3. **V2, V1'e yakın mı** (`HIZ-SINAV-2.md`): ortalama en çok 0,40; 2 basamaktan çok ayrılan piksel en çok %0,60; 4'ten çok en çok %0,20; kanal kayması en çok 0,10. Sahne sahne.
4. **Ağa giren resim** Ortak Hızlı, V1, V2 ve V3'te bit bit aynı.
5. **Çizgi izi:** V2 ve V3'ün ortalaması Gerçek 2'den ve V1 + 0,05'ten büyük değil; her sahnede en çok max(1,00 ; 1,1 × Gerçek 2 ; V1 + 0,05).
6. **Ton lekesi, en kötü kare:** her sahnede en çok max(V1 + 0,3 ; 1,25 × Ekstrapolasyon).
7. **Tek piksel sıçraması, en büyüğü:** her sahnede en çok 1,15 × max(V1 ; Ekstrapolasyon).
8. **Renk uzaklığı** (Gerçek 2'ye) en çok 1,02 × V1; L, a, b kayması V1 + 0,1 içinde.
9. **NR ince ayrıntısı** şeritte ve uzak duvarda en az 0,95 × V1.
10. **Titreme** en çok 1,02 × V1.
11. Her sahnenin en kötü karesi gözle, karşıtlığı artırılmış olarak incelenir.

## Stabilite
12. Ürün testi (`tests/sade217.sh`): beş yöntem arasındaki yirmi geçişin hepsi, her karede yöntem değişimi, eksik dosya, ani ışık, koşan figür.
13. Bütün dizilerin özeti (`kimlik.cpp`): V1, V2, V3 kendi paketlerinin motoruyla; Ortak Hızlı ve Ekstrapolasyon yayımlanan 2.1.17 motoruyla bit bit aynı; 13 sahne türü × 5 güç.
14. Uzun koşu: rastgele yöntem, güç, kesinti, bozuk vektör ve çözünürlük değişimi; bellek büyümez, hata ve doğrulama uyarısı yok, geçerli olmayan sayı yok.
15. Yerel test takımı ve GitHub'daki tam derleme, kurulum testi dahil.

Yazılımsal ölçümdür; oyun ve RX 9070 XT değildir.
