# Ön kayıt 7: benekler (23 Aralık 2026, 14:26)

Bu dosya, yeni sahnelerin cevapları puanlanmadan önce yazıldı. Bir kez puanlanır.

## Neden
Son paket (`fb3ff0e1`, 51258750216) Cronos yolunun parlak, lekeli, grenli duvarında çok hızlı dönüşte (karede 40–70 piksel) karakterin yanında 2–3 kare süren koyu benekler çizdi. Tek pikselde 22,7 koda varan sıçramalar vardı (Ekstrapolasyon 9,8). Sebep iki parçaydı:

1. **Yeni açılan yerin tonu uzaktaki duvarın tonuyla değiştiriliyordu.** Ağın kendi geniş gölgesi olan duvarda uzak yer yanlış ton veriyor. Benzer renkli yerin az olduğu lekelerde değişim yer yer yapılmıyor, kalan yer benek olarak görünüyordu.
2. **Genişletilmiş hareket vektörü** (UE), figürün hemen dibindeki bir piksellik duvar çizgisine figürün vektörünü veriyor. O çizgi "oturmuş" sayılıyor, tek başına çevresini belirliyordu (yuvarlak benek).

Önceki altı sınavın sahnelerinde gren, lekeli parlak duvar ve bu hız yoktu. Ortalamaya bakan ölçüler 2–3 karelik beneği göstermedi.

## Kural (donduruldu: `kural7.patch`)
- Bilinen pay hiçbir yerde uzaktaki duvarın tonuyla değiştirilmez. Uzak duvar yalnız bilinmeyen pay ve 2,00'ın üstündeki ek güç için kullanılır.
- Çizgi yerel giderilir: iki pay da, hemen yandaki (genişliğin 0,0094'ü aralıklı 25 yer) benzer renkli yerlerden oturtulan parlaklık doğrusuna yaklaştırılır. Resmin kendi çizgisi, kenarı ve tonu doğruda kalır.
- Ne kadar ince ayrıntının kalacağını aynı duvarın oturmuş kısmı söyler; yoksa yerel olağan sapma (karesi değil, büyüklüğü).
- Yeni açılma işareti okunurken iki köşegen komşu da sayılır.

Ayarda görülen kümeler: `cr`, `dr`, `ac` (Cronos yolu) ve üçüncü, dördüncü, altıncı sınavların sahneleri.

## Yeni sahneler
- **Cronos yolu**, `sinav7_veri.py`, 10 sahne × 12 kare: karanlik, lekeli, parlak, sis, boya, fayans, kemer, direk, yuruyen, isik. Titretme, her karede değişen gren, yumuşatmasız örnekleme, genişletilmiş vektör. En hızlı dönüş karede 69 piksel.
- **Eski oyun yolu**, `sinav7_veri2.py`, 6 sahne × 10 kare, SDR, derinlik yok: boya, leke, tugla, yuruyen, silah, iki.

## Sınırlar (iki küme için ayrı, 2,00 ve 3,00)
1. Çizgi ortalaması ≤ Gerçek 2, ≤ ilk Sade, ≤ önceki paket. 3,00'te ayrıca ≤ 1,05 × Ekstrapolasyon.
2. Düz duvarların her birinde çizgi ≤ max(1,00 ; 1,1 × Gerçek 2). Düz: karanlik, lekeli, parlak, sis, boya, yuruyen, isik; eski oyunda boya, leke, yuruyen, silah, iki.
3. Leke, en kötü kare: her sahnede ≤ max(ilk Sade + 0,3 ; 1,25 × Ekstrapolasyon); ortalaması ≤ ilk Sade ve ≤ önceki paket.
4. Tek piksel sıçraması, en büyüğü: her sahnede ≤ 1,15 × max(ilk Sade ; Ekstrapolasyon).
5. Şeritte renk uzaklığı ≤ 1,02 × ilk Sade; L, a, b kayması her sahnede ilk Sade + 0,5 içinde.
6. Şeritte NR ayrıntısı: dokulu sahnelerde (fayans, kemer, direk; eski oyunda tugla) ≥ 0,85 × ilk Sade veya ≥ Ekstrapolasyon; düz sahnelerde ≥ 0,6 × yanındaki oturmuş duvar.
7. Titreme ortalaması ≤ 1,02 × ilk Sade.
8. Her sahnenin en kötü karesi gözle, karşıtlığı artırılmış olarak incelenir. Ekstrapolasyon ve Gerçek 2'de olmayan leke, benek ya da çizgi hata sayılır.

Ölçü: `sinav7_olc.py`. Yazılımsal ölçümdür; oyun ve RX 9070 XT değildir.

## Ek (15:12): kural, hiçbir yeni sahne puanlanmadan önce değişti
Sınırlar aynı. Değişen: `kural7.patch` artık ürün kaydı `5e9d1709`.

Ürünün kendi sınaması (`tests/sade217.cpp`) dondurduğum ilk hâli kabul etmedi: kayan duvarda tek pikselde 3 kod (sınır 2), koşan figürün arkasında 0,68 kod (sınır 0,30) iz. Sınama gevşetilmedi, kural düzeltildi:

- Yandaki yerlerin saklanan payı, yalnız o yere ait olduğu ölçüde sayılır.
- Görünen bütün duvar tek tonsa (artık değişinti + yer azlığı payı, 0,6 kod kare; dördüncü kuvvetle keskin) duvarın tonu alınır. Lekeli ya da ağın kendi gölgesi olan duvarda bu adım çalışmaz.

Denenip bırakılanlar: komşunun çekişini 4 ve 8 kodla sınırlamak (iz 0,56 / 0,68), cevaba göre de ağırlık vermek (iz 0,35, çizgi 2,54), ikinci payı yalnız birinciye bağlamak (`ac` 3,00 çizgi 0,53 yerine 0,76), farkın büyüklüğüne bakarak ton almak (`d-acik` leke 8,3; benekler geri geldi).

Ağ koşuları bir kez bellek yetmediği için durdu. Biten sahneler tutuldu, kalanlar (`gr`: Gerçek 2 son dört sahne, Sade son sahne, Ekstrapolasyon; `hr` bütünü) yeniden koşuldu. Ağın girdisi gösterim kuralına bağlı olmadığı için kayıtlar yeni kuralla da geçerli.
