# Sonuç 6: eski sınırların yankısı ve tarak çizgileri (23 Aralık 2026, 09:12)

Ön kayıt: `ON-KAYIT-6.md`. Kural: `kural6.patch`, ürün kaydı `fb3ff0e1`, paket 51258750216 / 17633070735. Bir kez puanlandı; ham çıktı `sinav6.txt`, `sinav6-sonuc.txt`.

Yazılımsal ölçüm: Mochi'nin büyük ağı, 640×384, 10 görülmemiş sahne. **Oyun ve RX 9070 XT değil.**

## Sonuç: 35 sınırın 34'ü geçti

| Görülmemiş sahneler | ilk Sade | önceki paket | şimdi | Gerçek 2 | Ekstrapolasyon |
|---|---|---|---|---|---|
| 3,00 ortalama kenar izi | 3,122 | 2,178 | **2,032** | 2,288 | 2,139 |
| 2,00 ortalama kenar izi | 2,789 | 2,083 | **1,919** | 2,288 | 1,735 |
| 3,00 düz duvar, son sınır | 2,482 | 1,434 | **0,857** | 1,577 | 1,481 |
| 3,00 düz duvar, son üç sınır | – | 0,839 | **0,551** | 0,899 | 0,812 |
| 3,00 kask, düz gri duvar | 1,853 | 0,558 | **0,305** | 0,654 | 0,596 |
| 2,00 ince hata (tarak) | 1,452 | 1,503 | **1,385** | – | – |

**Kalan sınır:** `kask-gri` 3,00 ton farkı 0,619, sınır (ilk Sade) 0,536. Ölçü Gerçek 2'ye göre ve Gerçek 2 orada kendisi iz bırakıyor. Şeridin çevresinden farkı (`serit6.py`) şimdi 0,50; önceki pakette 0,93, ilk Sade'de 0,65, Gerçek 2'de 0,99.

**2,00'ta Ekstrapolasyon ortalamada hâlâ önde** (1,735 / 1,919). On sahnenin beşinde Sade önde: düz duvarlar ve kayan kapı. Dokulu zeminde Ekstrapolasyon'un değeri, iz olmayan yerlerde de düşük (`taban.py`, `kask-tugla` 3,00: 2,43; Sade 2,85): dokuyu daha az işliyor.

## Üç zorunlu ölçü, üçüncü sınavın sahneleri (sınırların geldiği yer), 3,00
Önceki paket → şimdi: ortalama kenar izi 2,815 → 2,676 (sınır 2,836), açık duvar 0,866 → 0,509 (1,000), kask arkası ton 1,322 → 1,081 (1,351).

## Son kural, bütün görülmüş kümeler (`geri6.txt`): kalan sınırlar
Ayar sırasında ara sürüm üçüncü sınavın bütün sınırlarını geçiyordu. Sınamanın istediği dördüncü ızgaradan sonra bazıları kaldı:

- **2,00 oynama**, üçüncü sınav 0,903 (ilk Sade 0,881), dönen parmaklıktan; beşinci sınav 0,730 / 0,726. Ölçü Gerçek 2'ye göre. Parmaklıkta görüntünün kendi oynaması artmadı (`oz.py`, duvar: Gerçek 2 1,805, ilk Sade 1,791, önceki paket 1,667, şimdi 1,674).
- **Kask arkası ton, Gerçek 2'ye göre**, 3,00: `kask-donus` 2,025 / 1,365, `kask-siva` 0,679 / 0,529, `kask-panel` 1,728 / 1,405, `kask-tugla` 1,271 / 1,242. Gerçek 2'nin kendi gölgesi yüzünden: şeridin çevresinden farkı (`serit6.py`, aynı parlaklıktaki yerlere göre) hepsinde önceki paketten az.
- **2,00 Gerçek 2 uzaklığı**, ikinci sınav 2,600 / 2,590. **3,00'ün etkisi**, beşinci sınav 1,160 / 1,176. **3,00 kontrast**, dördüncü sınavda bir sahne 1,014 (sınır 1,01; önceki pakette 1,010).

| 3,00, şeridin çevresinden farkı | ilk Sade | önceki paket | şimdi | Gerçek 2 (2,00) |
|---|---|---|---|---|
| kask-donus | 4,24 | 4,29 | **3,86** | 4,47 |
| kask-siva | 0,98 | 0,75 | **0,40** | 0,91 |
| kask-panel | 8,51 | 7,79 | **6,66** | 7,86 |
| duz-duvar | 8,26 | 8,82 | **4,54** | 12,82 |
| duvar-iki | 3,96 | 3,45 | **1,18** | 1,28 |
| kask-koyu | 1,27 | 1,09 | **0,89** | 0,91 |
| kask-tugla | **5,27** | 5,66 | 5,42 | 5,46 |
| kask-gri (altıncı sınav) | 0,65 | 0,93 | **0,50** | 0,99 |
| kask-lamba (altıncı sınav) | 6,53 | 7,26 | 6,80 | **6,03** |

## Maliyet
Ek ağ çağrısı, bellek ve bekleme yok. Yeni açılan yerde piksel başına 210–270 ek resim okuması var; çok hızlı yedi sınav sahnesinde bütün resme yayılınca ortalama 63 (en çok 117). Oyunlarda hareket genelde daha yavaş, alan daha küçük. Önceki paket 3,00'te aynı yerlerde en çok 130 dolayında okuyordu, 2,00'ta okumuyordu. **Ekran kartı süresi ölçülmedi.**

## Yeni ölçüler
- `eskicizgi.py`: siluetin iki ve üç kare önceki sınırları da ölçülür. Önceki ölçü yalnız son sınıra bakıyordu ve yankıyı görmedi.
- `tarak.py`: yeni açılan yerde Gerçek 2'ye göre bir piksellik hata.
- `dogru.py`: aynı resim hareketsiz tutulup Gerçek 2'nin yedi karede oturttuğu cevap doğru sayılır; Gerçek 2'nin kendi izi de böyle görünür. Dördüncü sınavın altı sahnesi, yeni açılan yer, 2,00, kaba / ince hata: Gerçek 2 3,35 / 1,27, Ekstrapolasyon 3,76 / 1,38, önceki paket 3,52 / 1,53, şimdi 3,25 / 1,34.
- `oz.py`: yöntemin kendi oynaması.

## Denenip bırakılanlar
Kod `deneme6-ilk.patch` ve `deneme6.patch` içinde, ayarlar derleme satırında. Aksi yazılmadıkça dördüncü sınavın altı sahnesi, 2,00, kenar izi; önceki paket 2,209.

- **Yerine bütünüyle duvarın çizgisi** (`WK`): düz duvarda iyi (kask 0,73 → 0,38), dokuda ton bozuluyor (ortalama 1,82 → 2,89).
- **Eşleştirilmiş çiftlerle ortalama düzeltme** (`ME`): ton düzeliyor, çizgi artıyor (2,336). Düzeltmenin kendi sınırı çizgi oluyor.
- **Ağın bütün ayrıntısını korumak** (`WD`, `DK` yok): çizgi geri geliyor (2,211). Ayrıntı sanılan şeyin bir kısmı eski sınır.
- **Dönen sekiz noktalı halkalar** (32 örnek): yeni açılan yerde ince hata 1,32 → 1,50. Ekranda sabit ızgara ve yumuşak pencere 1,18.
- **Saklanan pay yoksa ölçülenin 0,6'sını göstermek** (`KAPPA`): sütunda temiz (5,21), düşen levhada kareler arası titreme 0,41 → 1,38. Bırakıldı.
- **Oturmamış yerleri hiç saymamak, farkı tam almak** (`w3x`): `dogru.py`'de en iyi (3,26), ama kask arkası ton 1,561 oldu; zorunlu sınır 1,351. Küçük farkta ağın payı bu yüzden bırakıldı.
- **3,00'ün ek gücünü bulunmayan duvarda tam vermek**: 3,00 kenar izi 2,762 → 3,101. Dörtte biri alındı.
