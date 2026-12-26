# Sade V4 · Bağımsız 3.00 araştırması

**Karar 27 Aralık 2026 itibarıyla V3’te kalmak.** Denediğim 16 adayın tamamı en az bir hareket ölçümünde V3’ün gerisinde kaldı. En belirgin ortak sorun, hareket eden cisim çekildiğinde koyu yüzeyde kalan izin kareden kareye değişmesi.

V4 adayları 2.00 üzerindeki görüntüyü ortak Mochi verilerinden hesaplıyor. Hiçbiri V3’ün 3.00 çıktısını kullanmıyor veya riskli pikselde V3’e dönmüyor. V3 yalnız karşılaştırma için çalıştı. Ürün ve sürüm dosyaları değişmedi.

## Daha az iz, daha çok dalgalanma

Aynı sahneyi cisimle ve cisim olmadan çalıştırdım. Cisim çekildikten sonra iki görüntünün farkını ölçtüm. Düz koyu yüzeyde ilk üç kare, dokulu yüzeyde aynı pikseller üzerinde ilk altı kare izlendi. Sayılar 0–255 ölçeğinde. Düşük değer daha iyi. Çok küçük sayısal farkların oyuncu tarafından seçilebildiğini gösteren bir ölçüm yok.

| Yöntem | Düz yüzeyde iz | Düz yüzeyde dalgalanma | Dokuda iz | Dokuda değişim RMS | Renk geçişinde iz |
|---|---:|---:|---:|---:|---:|
| V3 | 0,0965 | 0,0746 | 0,8202 | 0,6493 | 0,2000 |
| Pulse4 | 0,0892 | 0,1435 | 0,6478 | 0,6756 | 0,1595 |
| Ray | 0,0815 | 0,1731 | 0,6629 | 0,6864 | 0,1399 |
| Shield | 0,1329 | 0,2345 | 0,6693 | 0,6770 | 0,1346 |
| Quiet4 | 0,1329 | 0,2344 | 0,6692 | 0,6767 | 0,1346 |

**Pulse4**, dokulu yüzeyde ortalama izi %21,0 azalttı. Düz yüzeydeki dalgalanma sekiz koşulun tamamında arttı. Ortalama artış %92,4. Kesirli kamera kaymasında 12 koşulun altısında geçiş hatası arttı. **Ray** düz yüzeyde ortalama izi en çok düşürdü, fakat sekiz koşulun dördünde V3’ten daha fazla iz bıraktı. **Shield** dokudaki izi %18,4 azaltırken düz yüzeyde %37,8 artırdı.

Düz yüzeydeki dalgalanma, iki görüntü arasındaki farkın kareler boyunca mutlak değişim ortalaması. Dokuda değişim sütunu, aynı noktadaki ardışık farkların kareli ortalamasının karekökü. Bu ikinci ölçü 16 adayın her birinde dört koşulun dördünde yükseldi. Tek başına hızlı sönme de bu ölçüyü yükseltebilir. Düz yüzey, kamera, renk ve ışık sonuçlarını bu nedenle ayrıca değerlendirdim.

## Ani ışık değişiminde en iyi bulgu

İki farklı vekil ağ, üç yüzey ve dört ışık geçmişi 24 kayıt verdi. Kararma ve ikinci parlama dizisi aynı hata değerlerini üretti. Tekrarı bir kez sayınca 18 karşılaştırma kaldı. İlk iki sütun, girdilerin yeniden eşitlendiği andan itibaren ölçüldü. Son sütun farklı bir parlama testine ait.

| Yöntem | 1. kare | 2. kare | Altı kare ortalaması | V3’ten kötü | Ayrı testte 2. kare |
|---|---:|---:|---:|---:|---:|
| V3 | 3,4596 | 0,6454 | 0,7145 | 0/18 | 1,2473 |
| Pulse4 | 2,1064 | 0,5133 | 0,4550 | 0/18 | 1,2440 |
| Ray | 2,1712 | 1,7042 | 0,7179 | 9/18 | 2,1083 |
| Shield | 2,0530 | 1,1939 | 0,5887 | 4/18 | 2,0163 |
| Quiet4 | 2,0552 | 0,8725 | 0,5178 | 2/18 | 1,7980 |

**Pulse4, 18 karşılaştırmanın her birinde altı karelik ortalama hatayı düşürdü.** Genel düşüş %36,3. Tekrarlı 24 kayıtla düşüş %37,7. Ayrı parlama testinin ikinci karesinde sekiz koşulun ikisi ve 18’li dizideki hata büyümesinin bir koşulu geriledi.

Shield ile Quiet4 arasında yalnız hareket sinyalinin eşikleri değişiyor. Bir parlama dizisinin üçüncü karesinde V3 ve Pulse4 sıfıra inerken Shield ortalama 0,5229, Quiet4 ise 0,2045 fark bıraktı. Quiet4’te altı koşulun altısında üçüncü karede artık vardı. Dördüncü karede bu dizide fark kalmadı. Koyu yüzeyin aydınlanması ayrı bir olaydır, V3’te de altıncı kareye kadar fark kalabilir.

## NVIDIA kaydına yakınlık

Mochizuki’nin [Witcher 3 karşılaştırmasındaki](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) dokuz JPEG’in dosya özetleri kontrol edildi. N3, üç değerlendirmeli NVIDIA kaydı. N1 tek değerlendirmeli kayıt. AMD tarafının kayıtlı birinci ve ikinci çıktısından 3.00 ekran hesabını CPU’da kurdum. Aynı görüntüde üç stil ve her stilde dört grup kullandım. Her grupta 32 bölgenin toplam 373.248 iç pikseli var.

| Yöntem | N3 RMS | N1 RMS | N3 hatası artan bölüm | Koyu renk geriledi | Yatay ayrıntı geriledi |
|---|---:|---:|---:|---:|---:|
| V3 | 4,0161 | 7,5763 | 0/384 | 0/12 | 0/12 |
| Neutral | 3,3476 | 9,2321 | 101/384 | 2/12 | 9/12 |
| Pulse4 | 3,4737 | 8,9410 | 138/384 | 12/12 | 12/12 |
| Ray | 3,4461 | 8,7791 | 98/384 | 0/12 | 4/12 |
| Shield | 3,4388 | 8,8700 | 98/384 | 0/12 | 5/12 |
| Quiet4 | 3,4388 | 8,8700 | 98/384 | 0/12 | 5/12 |

Shield’ın N3 hatası %14,4 azaldı. 12 grubun tamamında N3, koyu alan ve koyu renk hatası düştü. Ancak bölge bazında 384 ölçümün 98’inde N3 hatası arttı. N1 yönünde de uzaklaşma var. N1 sütunu **3.00 görüntüsünün** başka bir hedefe uzaklığını gösterir. Sade 1.00’ın çıktısında değişim anlamına gelmez.

Aynı oyun karesi katsayı seçiminde de kullanıldı. Bütün stil ve bölgeler tek sahneden geliyor. Bu ölçü, NVIDIA DLSS 5 ile eşdeğerlik veya yüzde benzerlik sonucu vermez. Hareket testlerinde eşlenmiş gerçek NVIDIA görüntü dizisi bulunmuyor.

## Gri piksel ve renk taşması

Merkez gri kalırken bir, iki veya üç komşunun rengini değiştirdim. Her düzen için 41.472 örnek kullandım. Hem giriş hem ilk geçiş komşularına renk eklendiğinde Prism’de 14.136 merkezde kanal farkı bir kodu aştı. En yüksek fark 12 koddu. Shield’da aynı testte hiçbir merkez renklenmedi.

Yalnız ilk geçiş komşusunu değiştirdiğim ayrı testte Shield, Quiet4 ve Veil için 18’er merkezde RGB8 kanalları bir kod ayrıştı. Yuvarlamadan önce fark en çok 7,11 × 10⁻¹⁵ koddu. Gri değerden ortalamayı çıkarırken kalan hesap hatası yarım kod sınırında etkili oldu. Önce yeşil kanalı, sonra farkların ortalamasını çıkarınca aynı CPU testinde 18 sonuç da düzeldi. Bu son düzenleme Vulkan adaylarına uygulanmadı. Ray özgün dört gri testini de geçti.

B katkısına kasıtlı yanlış renk eklenen Vulkan testinde 16 adayın tamamı için komşu şeritteki RMS farkı sıfırdı. Hatalı bölgenin içinde V3’te 10,9338 olan RMS, Shield ve Pulse4’te 13,3656 oldu. Yalnız sınırın temiz olması yeterli değil. Son dört aday sabit testte V3’ün uçta olmayan kanallarını 0 veya 255’e taşımadı.

## İzin nedenini ayırma

CPU’da iki geçmiş arasındaki farkı eski nesnenin renk yönüne yansıttım. Aşağıdaki değerler altı karede eski renk yönündeki bileşenin ortalaması. Ters yöndeki sapma ayrıca kaydedildi. A ve B, sırayla güncellenen ilk ve ikinci katkılar. Yalnız A satırında eski katkıya tepki sadece A güncellenirken çalışıyor. Geçmiş depoları ve iki ortak katkı her durumda korunuyor.

| Hesap | Sıcak renk | Soğuk renk | Parlak gri | İlk 56 koşul | Ek 96 koşul | Ek grupta gerileme |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,1201 | 0,0537 | 1,9664 | 0,3213 | 0,3571 | 0/96 |
| Shield | 0,3390 | 0,1726 | 0,3956 | 0,1432 | 0,1600 | 58/96 |
| Yalnız A | 0,0587 | 0,0570 | 1,2052 | 0,2023 | 0,2321 | 36/96 |
| Yalnız B | 0,3911 | 0,1734 | 1,4705 | 0,3051 | 0,3400 | 70/96 |
| İki tepki kapalı | 0,1108 | 0,0579 | 2,2801 | 0,3642 | 0,4121 | 48/96 |

Shield ilk 56 koşulun 29’unda geriledi. Parlak gri örneklerindeki yüksek kazanç genel ortalamayı aşağı çekiyor. Ardından 12 yeni renk ile iki yeni kamera kaymasında aynı deneyi yaptım. B güncellenirken eski katkıya tepkiyi kapatmak gerileme sayısını azalttı, ancak parlak gri izini artırdı. Yöntemi yalnız ortalamaya göre seçmek bu sorunu gizler.

**Sonraki araştırma için önceliğim** B güncellenirken parlaklık değişimi ile renk değişimini ayrı ölçmek. Aynı katsayıyı üç kanala uyguladığımızda renk bileşeninin eski hatayı ne zaman büyüttüğünü sınamak gerekiyor. Pulse4’ün ışık testindeki kazancını, Ray’in gri merkez korumasını ve Shield’ın sabit görüntü sonucunu ayrı kıyas noktaları olarak kullanırım. V3’e piksel bazında dönüş yok.

## Test kapsamı ve performans

- Yazılımsal Vulkan’da 384 × 216 çözünürlük, iki vekil ağ ve sekiz iş kullanıldı. Kontrol tekrarları dahil 62.208 kare çalıştırıldı. Aynı sahneler birden çok yöntemle işlendi. 504 V3 kontrol satırı önceki kayıtlarla eşleşti. 15 bozuk veri örneği reddedildi.
- 1.00 ve 2.00 için koruma testlerinde son RGB8 çıkışları eşleşti. Ölçülen ağ girdileri ve çağrı sırası korundu. Sade’nin 2.00 üzerindeki deneysel ekran hesabı ortak ağ, geçmiş ve duvar onarımı verilerini kullanıyor. Yeni bir sinir ağı eğitilmedi.
- CPU ana deneylerinde 29.104 adım yer alıyor. Bunların 16.384’ü uzun akış, 6.720’si [beş kaynak görüntüdeki](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5) on bölgede yapay hareket ve ışık denemeleri. 56 koşulun tekrarını ve ek 96 koşulu ana sayıya eklemedim. CPU modeli tam duvar onarımını, FP16 depolamayı ve fiziksel kart davranışını kapsamaz.
- Ek ağ çağrısı, kuyruk değişikliği veya bekleme eklemedim. Optimize edilmiş SPIR-V’de 674 görüntü okuması, 131 yazma ve 15 bariyer sabit kaldı. Matematik işlemi sayısı V3’te 10.754, Pulse4’te 10.780, Shield’da 10.859. Bunlar statik derleyici sayıları. **RX 9070 XT üzerinde FPS, düşük yüzde birlik FPS, kare süreleri ve giriş gecikmesi ölçülmedi.** Performans koşulu açık.
- Çalışmalar [birinci](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52008301927), [ikinci](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52008621369), [üçüncü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52008886612) ve [dördüncü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52009317461) koşularda kayıtlı. Arşivdeki HOW.md doğrulama komutlarını içeriyor.
