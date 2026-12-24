# Toplu paketin son sınavı: sonuç

24 Aralık 2026. Sınırlar [SON-SINAV.md](SON-SINAV.md)'de, hiçbir sahne puanlanmadan önce yazıldı. Bir kez puanlandı, sınırlar değişmedi. Paket: `e1430906`, derleme 51548093906.

**72 sınırın 68'i geçti. Kalan dördü aynı ölçü, aynı sahne** (aşağıda, nedeniyle). Yazılımsal ölçümdür; oyun ve RX 9070 XT değildir.

## Görüntü: hiç görülmemiş on sahne, Mochi'nin gerçek büyük ağı

Ortalama; düşük daha iyi.

| | V1 | V2 | V3 | Gerçek 2 (2,00) | Ekstrapolasyon | Ortak Hızlı |
|---|---:|---:|---:|---:|---:|---:|
| **Çizgi izi**, Cronos yolu, 2,00 | 0,38 | 0,38 | 0,38 | 0,62 | 0,55 | 1,68 |
| Cronos yolu, 3,00 | 0,41 | 0,40 | 0,40 | 0,62 | 0,68 | 2,08 |
| Eski oyun yolu, 2,00 | 0,30 | 0,28 | 0,28 | 0,60 | 0,53 | 1,48 |
| Eski oyun yolu, 3,00 | 0,31 | 0,29 | 0,29 | 0,60 | 0,65 | 1,91 |
| **Titreme**, Cronos yolu, 2,00 / 3,00 | 0,57 / 0,58 | 0,57 / 0,57 | 0,57 / 0,57 | – | 0,39 / 0,52 | 0,63 / 0,68 |
| Eski oyun yolu, 2,00 / 3,00 | 0,41 / 0,47 | 0,41 / 0,47 | 0,41 / 0,47 | – | 0,39 / 0,60 | 0,44 / 0,52 |
| **Ton lekesi, en kötü kare**, Cronos yolu | 1,14 / 1,46 | 1,12 / 1,36 | 1,12 / 1,36 | – | 0,57 / 0,77 | 1,44 / 1,78 |
| Eski oyun yolu | 0,92 / 1,17 | 0,91 / 1,18 | 0,91 / 1,18 | – | 0,58 / 0,79 | 1,60 / 2,27 |
| **Renk uzaklığı** (Gerçek 2'ye), Cronos yolu | 0,51 / 0,51 | 0,51 / 0,51 | 0,51 / 0,51 | – | 0,35 / 0,40 | 0,57 / 0,62 |

- Çizgide üç Sade de Gerçek 2'nin ve Ekstrapolasyon'un altında. Ton lekesi, renk uzaklığı ve Cronos yolunda titremede Ekstrapolasyon önde.
- **V1 = 23 Aralık akşamının paketi**, iki yolda da bit bit.
- **V3 = V2:** on sahnede 165 milyon değerden biri 1 basamak farklı.
- **V2, V1'e yakın:** en çok ayrılan sahnede ortalama 0,031 basamak; 2 basamaktan çok ayrılan piksel %0,167, 4'ten çok %0,041.
- **Ağa giren resim** Ortak Hızlı, V1, V2, V3'te ve 23 Aralık motorunda bit bit aynı.
- Her sahnenin en kötü karesine karşıtlık 3 kat artırılarak bakıldı: V1, V2 ve V3'te eski sınır çizgisi yok. Ortak Hızlı'da beyaz duvar, kamera dönüşü ve bütün eski oyun sahnelerinde görünüyor.

## Kalan sınır: koşan figürün arkasında ince ayrıntı

9. sınır: her sahnede en az 0,95 × V1. `k-kosan`'da V2 ve V3 2,00'te 0,27 (V1 0,29), 3,00'te 0,28 (V1 0,32). **Kaldı.** Sınır gevşetilmedi.

Neden: ölçü, NR'nin eklediği her küçük oynamayı sayıyor, doğrusunu yanlışından ayırmıyor. Gerçek 2 ile karşılaştırıp ikiye ayırınca (`son/ince_gercek.py`):

| k-kosan | Gerçek ayrıntının payı | Hata (basamak) | Gerçek 2'ye uzaklık |
|---|---:|---:|---:|
| V1, 2,00 | 0,122 | 0,274 | 0,486 |
| V2, 2,00 | 0,120 | 0,258 | 0,478 |
| V1, 3,00 | 0,125 | 0,293 | 0,497 |
| V2, 3,00 | 0,124 | 0,267 | 0,482 |

Gerçek ayrıntı aynı; azalan V1'in hatası. En çok ayrılan pikseller de öyle: Gerçek 2 123, V1 117, V2 121. V2 altı Cronos sahnesinin hepsinde, iki güçte de Gerçek 2'ye V1'den yakın. Bu yüzden gölgelendiriciye dokunulmadı.

Cronos yolunda üç Sade de yeni açılan yerde gerçek ayrıntının 0,11–0,90'ını taşıyor (ortalama 2,00'te 0,32, 3,00'te 0,36); Ekstrapolasyon 0,40–0,90 (0,55 / 0,65). Bilinen eksik, görüntüsü beğenilen V1'de de böyle.

## Stabilite

| Test | Sonuç |
|---|---|
| Ürün testi: beş yöntem arasında yirmi geçiş, 216 karenin her birinde yeni yöntem, eksik dosya, ani ışık, koşan figür | Hepsi geçti. 128×72 ve 640×360 yerelde; 704×400 ve 1472×480 GitHub'da, Vulkan denetimi açık |
| Kimlik, 128×72: 13 sahne türü × 5 güç | V1, V2, V3 kendi paketlerinin motoruyla, Ortak Hızlı ve Ekstrapolasyon yayımlanan 2.1.17'yle: 65'er dizinin hepsi bit bit aynı |
| Kimlik, 704×400 ve 1472×480: yedi sahne × 2,00 ve 3,00 | Beş yöntemin 14’er dizisi iki boyda da kendi motoruyla bit bit aynı. V3, V2’den yalnız 1472×480’in iki dizisinde ayrılıyor: 25 milyon değerden biri, 1 basamak |
| Karma koşu, 640×360, 900 kare: yöntem, güç, stil, kesme, ışık, bozuk ve eksik vektör rastgele | Hata yok. V2 ile V3 yer değişince 622 milyon değerden 3'ü 1 basamak farklı. V1 ile V2 yer değişince öteki yöntemlerin karelerinde fark 0 |
| Karma koşu, 128×72, 6000 kare | Hata yok, ağa geçersiz sayı girmedi. Bellek ilk kullanımlardan sonra sabit (500 MB dolayı, yazılım sürücüsünün programlarıyla) |
| Karma koşu, 640×360, derinliksiz, 600 kare | Hata yok. V2 ile V3 yer değişince 415 milyon değerden 1’i farklı. V1 ile V2 yer değişince en kötü karede piksellerin %0,61’i 2 basamaktan çok ayrılıyor |
| Çözünürlük değişimi: aynı aygıtta 90 açılış, altı boy (426×240 – 1472×480), yöntem rastgele | Hata yok. Yinelenen 72 açılışın hepsi, öncesinde ne koştuysa koşsun, aynı görüntüyü ve ağ girdisini verdi. Bellek 435 → 458 MB |
| Vulkan doğrulama katmanı ve eşitleme denetimi: 2400 rastgele kare ve 20 çözünürlük değişimi | Uyarı 0. Katmanın çalıştığı bilerek yapılan iki hatayla sınandı, ikisini de bildirdi |
| GitHub'da tam derleme ve kurulum testi | Bütün işler yeşil. 2094 dosyalık kurulum testi geçti |

Bu sınavdan önce okunarak bulunan ve düzeltilen: V2 ve V3'ün programları ilk seçildiklerinde oyunun çizim işinde derlenecekti. AMD'nin sürücüsü Ortak Hızlı'nın programlarını ilk seferde 3,0–3,5 saniyede derlemiş (23 Aralık günlükleri), oyun o kadar donardı. Artık üçü de NR hazırlanırken arka planda derleniyor.

Ham çıktılar ve betikler: [`son/`](son/).
