# Çift geçiş · Sade V4 · 3,00

**V3 kullanımda kalıyor. Hazel, Holly, Aspen ve Rowan elendi.** Aspen koyu dokuda V3'e göre izi %42,75, dalgalanmayı %5,14 azalttı. Düz duvarda ortalama iz %16,41 düşerken dalgalanma %13,23 arttı. Ortalama ve tekil kayıplar birlikte denetlendi. 2,00 ve 1,00 aşamalarına geçilmedi.

[Ön kayıt](BOUGH-PLAN.md) · [Tüm gerilemeler](evidence/bough_regressions.json) · [Tekrar](BOUGH-REPLAY.md) · [İki CI işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52071386931)

## Tam işlem hattı

İki katkıyı duvar işleminden önceki değerlerine doğru birlikte taşıma yalnız geçmiş geçerliyken uygulanır. Hareket, fark ve açılma ağırlığı aynı koşullarda değerlendirilir. Hazel ile Holly [kısa parlaklık modelini](BOUGHFIT.md), Aspen ile Rowan [geniş modeli](BRANCHFIT.md) kullanır. Holly ve Rowan ayrıca geçmiş geçersizken tahminin eksik kalan kısmını güncel katkı yönünde düzeltir. Bu etkiyi ölçmek için her çiftin iki üyesi aynı girdi ve koşullarda karşılaştırıldı.

Yazılımsal Vulkan, iki ağ. RGB8 kodu cinsinden daha düşük değer daha iyi. İlk üç çift iz ve zamansal değişimi, son sütun ışıkta ilk altı karenin hatasını gösterir. [Kayıt](evidence/bough_motion.json) her ölçümün ortalamasını, en yüksek değerini, kayıp sayısını ve en büyük artışın adresini ayırır.

| Yöntem | Düz iz | Dalga | Doku izi | Dalga | Renkli duvar izi | Dalga | Işık |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 |
| Ash | 0,08621 | 0,08113 | 0,61530 | 0,62620 | 0,37942 | 0,48738 | 0,38475 |
| Birch | 0,09599 | 0,09784 | 0,61460 | 0,62700 | 0,38764 | 0,50266 | 0,38038 |
| Beech | 0,06697 | 0,07506 | 0,61313 | 0,62332 | 0,37754 | 0,48331 | 0,37450 |
| Maple | 0,07976 | 0,09605 | 0,61252 | 0,62410 | 0,38761 | 0,49871 | 0,37020 |
| Hazel | 0,10918 | 0,12169 | 0,49448 | 0,62150 | 0,34721 | 0,49544 | 0,37483 |
| Holly | 0,14078 | 0,22188 | 0,49608 | 0,63706 | 0,39211 | 0,58385 | 0,37117 |
| Aspen | 0,08063 | 0,08444 | 0,46956 | 0,61589 | 0,34550 | 0,48785 | 0,35202 |
| Rowan | 0,17603 | 0,29990 | 0,47057 | 0,62955 | 0,39460 | 0,58593 | 0,34871 |

Aspen, iki koyu doku ölçümünü de sekiz koşulun tamamında düşürdü. Düz duvarda iz bir koşulda, dalgalanma dört koşulda arttı. Düz duvarda en büyük dalgalanma artışı ilk ağın 45 kare/sn koşulunda +0,05740 kod. Renkli duvarda dalgalanma yedi koşulda arttı. [Işıkta](evidence/boughlight.json) Rowan en iyi ortalamayı verdi, ikinci ağda koyu zeminde beş karelik parlamada V3'ü 0,25926 kod aştı. Dört adayın her biri 18 ışık koşulunun ikisinde kaybetti.

[1.344 karelik yerel tekrarda](BOUGHSURFACE.md) düzeltme kapanırken oluşan artış ayrı izlendi. İkinci ağ ve düz duvar 60 kare/sn koşulunda Rowan'ın Aspen'e göre 15.202 kod² net ek zamansal hatasının 9.834'ü kapanışta oluştu. Bu ölçüm CI'daki sekiz koşul ortalamasından ayrıdır.

## Gerçek NVIDIA görüntüleri

[Aynı Witcher 3 sahnesi](BOUGHENERGY.md), üç stil. Faz 0'dan 96 eğitim bölgesi ve diğer fazlardan 288 ayrı bölge. N1 ve N3 iki NVIDIA görüntüsüne RMS uzaklık, X girişe ve Q ikinci geçişe uzaklık. Kayıp sütununda N3'te V3'ten kötü bölgeler sayıldı. Tablodaki sonuçlar tam güvenle yapılan durağan karşılaştırmayı kapsıyor.

| Yöntem | N1 | N3 | X | Q | N3 kayıp / 288 |
|---|---:|---:|---:|---:|---:|
| V3 | 7,61032 | 4,05875 | 14,34115 | 1,82660 | 0 |
| Shield | 8,77165 | 3,52203 | 15,59659 | 2,96444 | 104 |
| Ash | 7,60461 | 4,01383 | 14,43453 | 1,96859 | 191 |
| Beech | 7,57433 | 4,06218 | 14,43228 | 1,96741 | 205 |
| Hazel | 7,62818 | 4,05286 | 14,46805 | 2,00412 | 187 |
| Holly | 7,62818 | 4,05286 | 14,46805 | 2,00412 | 187 |
| Aspen | 7,55611 | 4,07855 | 14,37307 | 1,95029 | 199 |
| Rowan | 7,55611 | 4,07855 | 14,37307 | 1,95029 | 199 |

Hazel ve Holly'nin ortalama N3 avantajı yalnız 0,00589 kod. N1 kötüleşti. Aspen ve Rowan'ın N1 değeri iyileşirken N3 geriledi. Q'nun N3 ile aynı olduğu yerde renk farkı vektörünün boyu artarken yönü bozulan piksel sayısı önceki Ash'te 3.360, Hazel'da 99.747, Aspen'de 99.922. Bu sonuçlar hareketli NVIDIA eşleşmesini veya derinlik algısının iyileştiğini doğrulamaz.

## Hareket ve renk

- [Çit ve karakter](LATTICEWALL.md). Önceden sabitlenmiş 32 koşul ve üç CPU akışı. Kamera durduğunda bütün adaylarda 32 koşulun tamamında RGB hatası büyüdü. Aspen'in en büyük hatası pikselde +10 kod, 5 × 5 bölgede +2,04304 ve karede +1,03004. Piksel 36 × 24, 30 kare/sn, ince ağ, bozuk rehber, kare 15 ve (10,17). Bölge 36 × 24, 20 kare/sn, ince ağ, bozuk rehber, kare 5 ve (16,12). Kare 30 × 20, 20 kare/sn, geniş ağ, bozuk rehber, kare 18. Üçü de ilk fazda.
- [Prism](BOUGHPRISM.md). On eski yöntemin 128 akışı aynen tekrarlandı. Dört yöntemde kenar hatası 32, zamansal hata 29 koşulda düştü. Sabit bölüm RGB hatası V3'te 1,6556 iken adaylarda 2,1013–2,2426 oldu. [Önceki yedi sahnenin ölçümleri](evidence/bough_extra.json) bozuk rehber, parlama, saç, ince geometri, sap, kesme ve karakter arkasını da kapsıyor.
- [Uzun diziler](evidence/long_bough.json). İki çözünürlük, 30/45/60/90 kare/sn, iki vekil ağ, iki faz ve koşul başına 24 saniyede toplam 43.200 CPU karesi. Bozuk rehberle tüm dizide V3 RGB hatası 7,30990, Hazel 6,49793. Duruşta V3 5,45264 ve Hazel 5,61299. Duruşun zamansal hatası 1,13909'dan 0,90313'e inse de 841 yeni adım kaldı. Bu süre gerçek cihaz kararlılığı anlamına gelmez.
- [İnce çizgiler](evidence/boughsteps.json). Çizgi rengi değiştiğinde dört adayda da 42 sıçrama. Çizgi kalktığında kısa modelde 68, genişte 52. Aspen'in 52 olayının hiçbiri Jasper'ın bozulduğu adreslerde değildi. [2.304 koşula aktarımda](evidence/transfer_bough.json) kısa modelin renk ve boş adımları 568 ve 402, geniş modelin 702 ve 432.
- [Tek kanal](BOUGHJAC.md). P oynarken 162.196 sabit renk adımında kısa model 441, geniş model 460 yeni renk olayı üretti. Her birinde iki ayrı kanal birer kod ters yönde oynadı. [Yaş değişimi](evidence/boughage.json) ve [geçmişe güven](evidence/boughprobe.json) ayrı ölçüldü. Bu CPU sahneleri tam Vulkan hattındaki duvar işlemini içermez.

## Maliyet ve doğrulama

[Gösterim çekirdeğinde](BOUGHPARITY.md) 48.909.120 kanalın hiçbiri 0,0001 kod ham farkı aşmadı. FP16'da 38 ve son RGB8'de beş kanal ayrıldı. RGB8 farkı Aspen'de iki, Rowan'da üç. [Statik matematik sayımı](evidence/cost-bough.json) V3'te 10.754, Hazel, Holly, Aspen ve Rowan için sırasıyla 11.070, 11.083, 11.208, 11.221. Dört adayda 674 görüntü okuma, 131 yazma ve 15 bariyer var. Ortalama ve alt yüzdelik FPS, kare süresi, mikro takılma, giriş gecikmesi, uzun süreli gerçek oyun kararlılığı ve RX 9070 XT ölçümleri eksik.

## 23. seri hazırlığı

[İki yerel destek](PAIRSUPPORT.md) ikinci ağın duvar kaybını azaltırken ışığın yararını büyük ölçüde geri aldı. [Beş noktada giriş değişimi](LIGHTCOHERENCE.md) ışıkta iki ağda brüt iyileşmenin %88–91'ini korudu. Birlikte açılan duvarların bir kısmı da ışık gibi sınıflandırıldı. Daha eski geçişlerin [yaş incelemesi](PAIRAGE.md) bir ağırlığın gerçek kare sayısı yerine geçemeyeceğini gösteriyor. [Kaynak notu](BOUGH-RESEARCH.md) kullanılan NVIDIA makalesi ve açık uygulamadaki ilgili bölümleri ayırıyor.

[İki eksenli renk](FORKEDAXIS.md), [yöne bağlı parlaklık](SHIFTBAND.md), [kanal kutularında erişilebilirlik](SHIFTREACH.md) ve [bölge kayıpları](REGIONTAIL.md) ayrı geliştirme deneyleri. Bu yöntemlerden alınan kısmi kazançlar 22. serideki yöntemlerin hiçbirine eklenmedi. [İki dönüşlü yeni sınav](LOOPSHADE-SCENE.md) hazır ve henüz aday puanlamasına açılmadı.
