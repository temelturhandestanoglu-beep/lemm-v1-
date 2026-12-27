# 20. seri · Yeni yüzey

**3,00 düzeyinde dört aday elendi. V3 kullanımda.** En dengeli aday Elm’de düz yüzeyin ortalama izi %13,40 azaldı, dalgalanması %16,79 arttı. Canopy sınavında dört adayın da zamansal hatası düştü. Genel renk ve kamera duruşu hataları her koşulda arttı. Gerçek donanım ve hareketli NVIDIA doğrulaması yok. 2,00 ve 1,00 için yeni bir deneme açılmadı.

[Ön kayıt](CROWN-PLAN.md) · [Komutlar ve GitHub işleri](CROWN-REPLAY.md) · [Aday başına kayıplar](evidence/crown_regressions.json) · [Kısa ölçüm tablosu](evidence/crown_summary.json) · [Bölge ve koşul ayrıntıları](evidence/crown_extra.json)

## Aynı sahnede iki ayrı müdahale

Önce 96 eğitim bölgesinde parlaklık ve kanal farklarının tepkisini beraber çözdük. Her çift aynı renk eğrisini kullanıyor. Elm ve Pine boşluk oranına göre eksik katkıyı onarıyor. Cedar ve Spruce ayrıca yüzey yeni açıldığında iki katkının uyuşmazlığını kullanıyor. Bu ek etkiyi geçmişin tekrar kabul edildiği durumlar dahil ayrıca ölçtük. [CPU hesabı](crownmodel.py) ve [shader üretimi](crownshader.py) bağımsız V4 hesabı yapıyor. V3 yalnız ölçümde kontrol.

## Yazılımsal Vulkan

İki ağda 16.512 yeni kare. Tablodaki her değer aynı adayın sonucudur. Düşük değer daha iyi.

| Yöntem | Düz iz | Düz dalga | Koyu doku iz | Koyu doku dalga | Renkli iz | Renkli dalga | Işık |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 |
| Elm | 0,08354 | 0,08710 | 0,61548 | 0,62853 | 0,35958 | 0,48275 | 0,40068 |
| Cedar | 0,33293 | 0,61673 | 0,67476 | 0,90422 | 0,58372 | 1,00058 | 0,39782 |
| Pine | 0,12154 | 0,10691 | 0,61600 | 0,63006 | 0,37979 | 0,49704 | 0,39950 |
| Spruce | 0,37247 | 0,62951 | 0,67896 | 0,90422 | 0,61677 | 1,02016 | 0,39669 |

Elm’in koyu dokuda izi %24,96 ve dalgalanması %3,19 azaldı. Düz izde 4/8, düz dalgalanmada 6/8 kayıp var. Renkli duvarda sekiz koşulun tamamında dalgalanma arttı. [Işığın altı karesi](evidence/crownlight.json) üzerinden hesaplanan ortalama %43,92 düştü. Üç koşulda kayıp var. En kötü ışık gerilemesi dört yöntemde de alt ağ, koyu doku ve beşinci karedeki parlama.

## NVIDIA sabit görüntüsü ve ince çizgiler

[Üç tarzda ayrılan 288 bölge](CROWNENERGY.md) aynı Witcher 3 sahnesinden. N1 ve N3 kaynak NVIDIA görüntülerini gösteriyor. Bu isimler V4’ün yeni güç denemeleri anlamına gelmiyor.

| Yöntem | N3 hatası | N1 hatası | N3 kaybı / 288 | Renk adımı | Çizgi kaldırılınca | Geniş testte renk / boş |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 4,05875 | 7,61032 | 0 | 0 | 0 | 0 / 0 |
| Shield | 3,52203 | 8,77165 | 104 | 196 | 260 | 2.862 / 4.644 |
| Elm ve Cedar | 4,02160 | 7,61114 | 197 | 42 | 44 | 462 / 468 |
| Pine ve Spruce | 4,20666 | 7,52638 | 220 | 62 | 86 | 568 / 482 |

Eşit değerler yalnız bu sütunlarda iki üyenin aynı sonucu verdiğini gösterir. Elm N3 ortalamasını %0,92 iyileştirdi. N1 kötüleşti. [Malzeme ölçümü](evidence/material_crown.json) ve [bölge incelemesi](CROWNENERGY.md) belirgin genel üstünlük göstermiyor. Sıcak ve soğuk çizgi arasında Jasper’ın kaybettiği 74 konum düzeldi. Elm’in kaybettiği 42 konumun tamamı başka yerde. [Dört yuvarlama yolunda](ROUNDPATHS.md) bu konumlar FP16 atlandığında da kaybolmadı.

## CPU hareket sınavları

[Canopy](CANOPY.md) aday seçiminde kullanılmamış yeni sahne. İki boyut, iki hız, iki vekil ağ, iki başlangıç fazı ve iki hareket rehberiyle 32 koşul var. Her koşulda olay, eş parlaklıkta farklı renk ve temiz duvar ayrı yürütüldü. Aşağıdaki olay sonuçlarında sütun sırası aynı.

| Yöntem | RGB hatası | Zaman RMS | Karakter ardı | Duruş | Hareketli yeni renk |
|---|---:|---:|---:|---:|---:|
| V3 | 2,03371 | 1,29744 | 1,26684 | 1,76857 | 0 |
| Willow | 1,98814 | 1,04342 | 1,33127 | 2,18064 | 401 |
| Larch | 2,42200 | 1,12431 | 1,26971 | 2,61587 | 219 |
| Elm | 2,35701 | 1,05571 | 1,31481 | 2,60946 | 167 |
| Cedar | 2,35663 | 1,05463 | 1,31225 | 2,60946 | 167 |
| Pine | 2,38085 | 1,04418 | 1,32217 | 2,59985 | 235 |
| Spruce | 2,38055 | 1,04293 | 1,31949 | 2,59985 | 240 |

Karakter arkasında dört adayın her biri 25/32 koşulda kaybetti. En yüksek 5 × 5 bölge kaybı dördüncü karede (7, 14) merkezinde. Elm ve Cedar’da doğru rehberle 0,3816 → 2,6972. Pine ve Spruce’ta bozuk rehberle 0,7909 → 3,1060. Altı uç koşul üç akışta tekrar hesaplandı.

Beş eski sahnede önceki yöntemlerin kayıtları bağımsız olarak yeniden üretildi. Elm’in kısmi güvende [Chase](evidence/chase_crown.json) hatası 4,92837 → 4,32359 ve [Ridge](evidence/ridge_crown.json) kesme anı hatası 7,97968 → 5,77168. İkisinde de tek bir koşulda kayıp yok. [Glint](evidence/glint_crown.json) saç parlaması 3,49469 → 3,80758, [Fern](evidence/fern_crown.json) bitki sapı 2,09247 → 2,39908, [Driftwall](evidence/driftwall_crown.json) açılma izi 4,54295 → 4,61731. Bunlarda sırasıyla 25, 26 ve 17 koşul kaybedildi.

[43.200 karelik kamera sınavında](evidence/long_crown.json) doğru rehberle Elm’in genel RGB hatası 6,76551 → 6,27626, zamansal hata 5,42826 → 4,31499. Duruşta RGB 5,33299 → 5,69484 ve 493 yeni renk adımı. Bozuk rehberle genel RGB 7,30990 → 6,67496, duruş RGB 5,45264 → 5,75291 ve duruşta 586 yeni adım. Duruşta RGB kaybı doğru rehberle 25/32, bozuk rehberle 22/32.

## Doğruluk ve maliyet

[On veri grubunda](CROWNPARITY.md) 41.117.568 kanal için ham sınır aşımı yok. 36 FP16 farkı, sıfır RGB8 farkı var. Bu sınav CPU ve Vulkan’ın aynı hesabı yapıp yapmadığını ölçüyor. İki uygulama birlikte aynı renk hatasını üretebilir. Ek kırılma sınavı ayrı. [Statik analiz](evidence/cost-crown.json) 674 görüntü okuması, 131 yazma ve 15 bariyer gösteriyor. Matematik işlemi V3’te 10.754, Elm ve Pine’da 11.135, Cedar ve Spruce’ta 11.143. Bu sayılardan gerçek kare süresi çıkarılamaz.

## Araştırmanın devamı

[İşaretin tek başına etkisi](evidence/crownage.json) ve [ölçülmüş dağılımı](FRESHTRACE.md), geçerli geçmiş geri geldiğinde düzeltmenin sürebildiğini gösterdi. [İki yeni kural](FRESHGATE.md) süreyi kısalttı. Açılan düz duvarda ilk kare hâlâ hatalı. Koyu aydınlanmada aynı ilk düzeltme yararlı. Sıradaki sorun, aynı işaretleri üreten bu iki olayı ilk karede ayırmak. [Yeni renk yönleri](WEDGEFIT.md) de X alt sınırına ulaşamadı. Başarısız çözümler arşivde.
