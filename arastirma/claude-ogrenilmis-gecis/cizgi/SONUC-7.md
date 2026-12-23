# Sonuç 7: benekler (23 Aralık 2026, 15:30)

Ön kayıt: `ON-KAYIT-7.md`. Kural: `kural7.patch`, ürün kaydı `5e9d1709`, birleşik dal `ea986d71`. Bir kez puanlandı; ham çıktı `sinav7-cronos.txt`, `sinav7-eski-oyun.txt`.

Yazılımsal ölçüm: Mochi'nin büyük ağı, 640×384, 16 görülmemiş sahne. **Oyun ve RX 9070 XT değil.**

## Sonuç: 42 sınırın 35'i geçti

| Ortalama kenar izi | Sade | önceki paket | ilk Sade | Ekstrapolasyon | Gerçek 2 (2,00) |
|---|---|---|---|---|---|
| Cronos yolu 3,00 | **0,478** | 0,576 | 1,876 | 0,742 | 0,686 |
| Cronos yolu 2,00 | **0,442** | 0,539 | 1,547 | 0,59 | 0,686 |
| Eski oyun yolu 3,00 | **0,325** | 0,457 | 1,591 | 0,697 | 0,620 |
| Eski oyun yolu 2,00 | **0,325** | 0,442 | 1,304 | 0,56 | 0,620 |

Şeritte Gerçek 2'ye renk uzaklığı (dE), Sade / ilk Sade: 0,582 / 0,595 ve 0,632 / 0,650 (Cronos yolu), 0,476 / 0,484 ve 0,576 / 0,643 (eski oyun yolu). Titreme ilk Sade'den fazla değil.

## Dört yöntem yan yana (15:51)
Aynı 16 sahne, sahne ağırlıklı ortalama. Ortak Hızlı sonradan, aynı kayıtlı ağ cevabıyla ölçüldü; sınırların parçası değildi. Ham çıktı `dortlu-cronos.txt`, `dortlu-eski-oyun.txt`.

| 3,00 | Ortak Hızlı | ilk Sade | Sade | Ekstrapolasyon |
|---|---|---|---|---|
| Çizgi izi, ortalama | 2,01 | 1,77 | 0,42 | 0,73 |
| Çizgi izi, en kötü kare | 3,05 | 2,55 | 0,61 | 1,01 |
| Ton lekesi, en kötü kare | 2,66 | 2,18 | 1,68 | 0,93 |
| Renk farkı (Gerçek 2’ye) | 0,75 | 0,65 | 0,61 | 0,52 |
| Titreme | 0,77 | 0,72 | 0,67 | 0,59 |

| 2,00 | Ortak Hızlı | ilk Sade | Sade | Ekstrapolasyon |
|---|---|---|---|---|
| Çizgi izi, ortalama | 1,60 | 1,46 | 0,40 | 0,58 |
| Çizgi izi, en kötü kare | 2,36 | 2,07 | 0,58 | 0,81 |
| Ton lekesi, en kötü kare | 1,95 | 1,82 | 1,41 | 0,69 |
| Renk farkı (Gerçek 2’ye) | 0,63 | 0,55 | 0,54 | 0,43 |
| Titreme | 0,71 | 0,67 | 0,65 | 0,47 |

## Geçmeyen yedi sınır
- **`direk`, NR ayrıntısı, 2,00 ve 3,00**: 0,29 / 0,46 (ilk Sade) / 0,35 (Ekstrapolasyon) ve 0,32 / 0,55 / 0,40. Sahneyi "dokulu" yazmıştım; duvarı aslında düz ve lekeli. Yanındaki oturmuş duvara oranı 0,78 ve 0,73. Sınıfı sonradan değiştirmedim, kaldı olarak duruyor.
- **`parlak`, leke, 3,00**: 3,32, sınır 2,92. Önceki paket 4,42, Ekstrapolasyon 1,03. Büyütülmüş karede benek ya da çizgi yok; şeridin tonu Gerçek 2'den geniş ve yumuşak farklı.
- **`kemer`, tek piksel, 3,00**: 117,9 / 101,8. Önceki pakette aynı (117,9), Gerçek 2'de 104,2.
- **Eski oyun, leke ortalaması, 2,00**: 1,24, önceki paket 1,13, ilk Sade 1,82.
- **`yuruyen` (eski oyun), düz yerde NR ayrıntısı, 2,00 ve 3,00**: 0,22 / 0,39 ve 0,25 / 0,48; sınır yanındaki duvarın 0,6'sı.

## Gözle inceleme (sınır 8)
Cronos yolunun dokuz sahnesinin en kötü karesinde (`kemer` hariç) karşıtlık 3 kat artırılarak bakıldı. Hızlı dönüş benekleri ve eski sınır çizgileri yok. **`isik` sahnesinde kusur var:** iki karelik ani ışıkta ve ardından gelen karelerde lekeli duvarda açık ve yeşilimsi lekeler. Önceki pakette ve ilk Sade'de de var, Gerçek 2 ve Ekstrapolasyon'da yok.

### `isik` nereden geliyor
Gösterim kuralı değiştirilerek denendi (`flas.py`, Gerçek 2'ye göre leke, kare 5–11):

| | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|
| Sade 2,00 | 2,1 | 2,2 | 1,0 | 1,2 | 1,1 | 1,0 | 0,9 |
| ikinci pay = 0,6 × bu karenin ölçüsü | 2,0 | 2,2 | 1,0 | 1,4 | 1,2 | 1,3 | 1,2 |
| Ekstrapolasyon 2,00 | 1,7 | 1,1 | 0,3 | 0,3 | 0,2 | 0,3 | 0,4 |

Eski payı hiç göstermeyince de aynı: leke ağın kendi cevabında. İkinci geçişe verilen görüntü bir önceki karenin payını taşıyor; ışık değişince kullanılabilir kalan birkaç nokta geniş alana dolduruluyor (`il.comp` adım 4). Ortak Hızlı aynı girdiyi kullanır. Sahibi Black Flag Resynced'de, Ortak Hızlı'da ve Sade'de, karakterin siluetinde de yeşilimsi leke gördüğünü söyledi (23 Aralık 15:18–15:20) ve önemli bulmadı. Bu paket için ağ girdisine dokunulmadı. **Sıradaki iş:** dolguyu, geniş alanda kullanılabilir pay azken zayıflatmak; yalnız Sade'de, ağ yeniden koşularak sınanmalı.

## Üç zorunlu ölçü, üçüncü sınavın sahneleri, 3,00
Ortalama kenar izi 2,578 (sınır 2,836), açık duvar 0,225 (1,000), kask arkası ton 0,951 (1,351).

## Ayarda görülen kümeler, 3,00 kenar izi
Altıncı sınavın on sahnesi: 1,86 (Ekstrapolasyon 2,14, Gerçek 2 2,29, önceki paket 2,03). `acik-duvar3` 0,39 (Ekstrapolasyon 1,48).
`d-acik` (beneğin çıktığı sahne): tek pikselde en büyük sıçrama 22,7 → 7,2; leke 4,8 → 3,4; Ekstrapolasyon 9,8 ve 1,5.

## Maliyet
Ek ağ çağrısı, bellek ve bekleme yok. Bütün resimde piksel başına iki ek okuma (yeni açılma işaretinin iki komşusu). Yeni açılan yerde uzak duvar okuması önceki paketteki gibi; ayrıntı okuması (75) yerine yerel çizgi okuması (en çok 100). **Ekran kartı süresi ölçülmedi.**
