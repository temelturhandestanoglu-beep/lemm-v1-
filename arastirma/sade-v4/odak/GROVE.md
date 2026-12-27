# 19. seri · Taşınan renk

**3,00 için dört adayın tamamı elendi.** Willow, 32 koşullu Ridge sınavında genel RGB hatasını %15,94 ve zamansal hatayı %16,62 düşürdü. V3’ün sabit kaldığı ince çizgilerde 62 yeni renk adımı üretti. Düz koyu yüzeyde sekiz Vulkan koşulunun tamamında daha fazla dalgalandı. Önceki Jasper’ın düz koyu yüzey kazanımları korunmadı. V3 kullanımda. 2,00 ve 1,00 için geçiş açılmadı.

[Ön kayıt](GROVE-PLAN.md) · [Tasarım ve kaynaklar](GROVE-RESEARCH.md) · [NumPy](grovemodel.py) · [Shader](groveshader.py) · [Komutlar](GROVE-REPLAY.md) · [Kayıplar](evidence/grove_regressions.json)

## Neyi ayırdık?

Reed ve Willow sekiz, Larch ve Alder on altı ortak parlaklık terimi kullanır. Her iki çiftin ilk üyesi eksik katkı onarımından yalnız ortak kaymayı alır. İkinci üye güven kaybıyla orantılı olarak kanal farklarını da taşır. Tam güvenli sabit çıktılar çift içinde birebir aynıdır. Birinci ve ikinci geçiş katkılarının sırası, kullanılabilirlik ve yeni yüzey etkisi ayrı girdilerdir. V3 yalnız ölçüm kontrolünde bulunur.

## Yazılımsal Vulkan

İki ağ vekili, aday ve kontroller dahil 16.512 yeni kare. İz, dalgalanma ve ışık hatasında küçük değer daha iyi. Son sütun V3’ten kötü altı kare ortalaması veren ışık geçişi sayısıdır.

| Yöntem | Düz iz | Düz dalga | Dokulu iz | Dokulu dalga | Renkli iz | Renkli dalga | Işık | Kayıp / 18 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 | 0 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 | 4 |
| Mica | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,33849 | 2 |
| Jasper | 0,05057 | 0,05163 | 0,52158 | 0,57045 | 0,30777 | 0,41190 | 0,60296 | 6 |
| Reed | 0,09728 | 0,09426 | 0,66041 | 0,63783 | 0,39030 | 0,48738 | 0,69694 | 8 |
| Willow | 0,09728 | 0,09426 | 0,66041 | 0,63783 | 0,39030 | 0,48738 | 0,39278 | 3 |
| Larch | 0,08050 | 0,10128 | 0,62161 | 0,62773 | 0,37064 | 0,48497 | 0,72242 | 12 |
| Alder | 0,08050 | 0,10128 | 0,62161 | 0,62773 | 0,37064 | 0,48497 | 0,40921 | 3 |

Kanal farklarını taşımak iki çiftte de [ani ışık](evidence/grovelight.json) hatasını düşürdü. Düz, dokulu ve renkli yüzeylerin yukarıdaki iz ve dalga ortalamalarını çift içinde değiştirmedi. Willow’un en kötü ışık gerilemesi alt/dark/flash5 koşulunda +0,46756. Düz yüzeyde Larch ve Alder izde 3/8, dalgada 7/8 kez V3’ü aşan hata üretti. Dört yöntemde dokulu yüzeyin iki ölçüsünde de 0/4, renkli duvarda dalgalanma için 8/8 gerileme var.

[Dokuz sayısal banka](GROVEPARITY.md) toplam 37.136.256 kanalı kapsıyor. 0,0001 kodu aşan fark yok. Larch’ta bir FP16 farkı var. Saklanan RGB8 kodu değişmedi. SPIR-V’de V3 için 10.754 aritmetik komuta karşı yeni adaylarda sırasıyla 10.972, 10.975, 11.082 ve 11.085 komut ölçüldü. 674 okuma, 131 yazma ve 15 bariyer değişmedi. Bunlar statik sayılar. RX 9070 XT gerçek oyun FPS, yüzdelik, kare süresi, gecikme, mikro takılma ve uzun süreli kararlılık doğrulaması yok.

## NVIDIA ve yerel renk

Witcher 3’ün aynı sahnesinde ayrılan [288 bölge](GROVEENERGY.md). N1 ve N3 iki farklı gerçek NVIDIA görüntüsüne RMS uzaklık. 3,00 adayı için her ikisi ayrı denetlenir. 1,00 düzeyinde çalıştırılmış bir V4 sonucu yok. Aynı görüntünün ayrılmış bölgeleri yeni oyun sahnesi veya hareketli NVIDIA referansı yerine geçemez.

| Yöntem | N1 | N3 | N3 kaybı / 288 | Koyu renk hatası | Yeni renk / 192 koşul | Adım RMS kaybı / 192 | Yeni renk / 2.304 koşul |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 7,61032 | 4,05875 | 0 | 1,98958 | 0 | 0 | 0 |
| Shield | 8,77165 | 3,52203 | 104 | 2,05308 | 196 | 0 | 2.862 |
| Reed, Willow | 7,54512 | 4,21221 | 229 | 1,93057 | 62 | 164 | 606 |
| Larch, Alder | 7,52626 | 4,21185 | 220 | 1,93053 | 68 | 170 | 620 |

[Yerel eşleştirmede](evidence/grovesteps.json) Jasper’ın 74 yeni sıçramasından Willow’da 14’ü kaldı. Diğer 60’ı kalktı, 48 başka konum bozuldu. Alder’da 12’si kaldı, 62’si kalktı ve 56 yeni olay çıktı. Ham çıkışta da bir kodu aşanlar Willow’da 8/62, Alder’da 4/68. Ölçülen en büyük adım üç kod. Willow için dik çizgide iç bölge, geniş ağ, faz 0, kare 25, (49,18). Alder için kenar, dar ağ, faz 0, kare 29, (59,17). Çizgi ve boş duvar karşılaştırmasında Jasper’ın 56 olayına karşı 62 ve 72 olay var. İki farklı olay tanımının sayıları toplanmadı.

[X ve Q sabitken P’ye bir kod ekleme veya çıkarma](evidence/groveprobe.json) deneyinde yarı güven ve sabit V3 için Reed ve Larch iki fazda da sıfır yeni renk adımı üretti. Willow 11.781 / 10.374, Alder 11.512 / 10.582 üretti. Tek olası hareket Q olduğunda Larch da yeni adımlar üretiyor. Bu yapay örneklerin oyundaki sıklığı bilinmiyor.

## CPU hareket dizileri

Her sahnede 32 koşul. Aşağıda tek adayın V3’e karşı aynı FP16 → RGB8 olay akışında karşılaştırması var. Her hücrede önce V3 sonra Willow. Parantez içi, ortalamadan bağımsız olarak daha kötü sonuç alınan koşul sayısı. [Tam kayıt](evidence/grove_extra.json) diğer adayları, tüm bölgeleri ve kodlamaları da içeriyor.

| Sahne | Genel RGB | Zaman | Açılma izi | Son duruş |
|---|---:|---:|---:|---:|
| Chase | 5,2258 → 4,5908 (0) | 6,8634 → 5,5356 (0) | 3,7991 → 4,1231 (32) | 3,9088 → 4,1707 (31) |
| Glint | 1,7454 → 1,7489 (16) | 1,2261 → 1,0700 (11) | 1,3259 → 1,2709 (17) | 1,5939 → 1,5201 (16) |
| Driftwall | 6,2382 → 5,4104 (0) | 8,9369 → 7,6381 (0) | 4,5429 → 4,6183 (18) | 4,4472 → 4,5425 (23) |
| Fern | 2,5585 → 2,3967 (16) | 3,1516 → 2,9119 (0) | 1,7407 → 1,7325 (14) | 1,9444 → 2,2319 (16) |
| Ridge | 7,0469 → 5,9235 (0) | 10,8281 → 9,0285 (0) | 5,9681 → 5,8394 (14) | 4,9117 → 4,6905 (0) |

[Yeni Ridge sınavında](RIDGE.md) kesme hatası Willow’da 7,9797’den 5,5794’e düştü. Aynı karede öndeki şeridin açık duvara etkisi 0,8905’ten 1,0729’a çıktı. En kötü 5 × 5 gerileme 48×30, 32 Hz, fine, faz 1, bozuk hareket, kare 23, merkez (19,12) için 0,5567 → 4,7889. En kötü kare artışı farklı bir koşulda 4,4199 → 4,6353. En büyük piksel gerilemesi 34 → 50. Adayın en yüksek mutlak piksel hatası ise 91 kod. Bu iki farklı tepe ayrı kaydedildi.

[Uzun dizide](evidence/long_grove.json) 48×27 ve 80×45 boyutlarında 30, 45, 60 ve 90 Hz ile 24 saniyelik 32 koşul, toplam 43.200 kare var. Doğru hareketle duruşta V3 RGB hatası 5,3330. Reed ve Willow 5,5718, Larch ve Alder 5,7902. Dört aday 32/32 kaybetti. Bozuk hareketle sırasıyla 5,4526, 5,6347 ve 5,8486. Tam güvenli bu dizide çift üyelerinin farklılaşması beklenmez. Ayrı [48 açılma koşulunda](evidence/blind_grove.json) ilk çift 32, ikinci çift 34 dalgalanma kaybı verdi.

## İzleyen deney

[Ortak parlaklık tahminine eklenen renk](CHROMAGATE.md) kimi doğru renkleri zayıflattı. [Sabit girişte güven değişimi](SUMSHIFT.md) de yeni yerel sıçramalar yarattı. [Renk farkı büyüklüğünü koruma sınırı](ROTBOUND.md) daha iyi bir çözüm için teorik alan bırakıyor. Yeni yaklaşım geçerli RGB aralığını öğrenme hesabına doğrudan katıyor. [Canopy](CANOPY-SCENE.md) katsayı seçiminden ayrı tutulacak.
