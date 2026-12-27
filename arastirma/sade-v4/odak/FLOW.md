# İki katkıdan üçüncüye · 3,00

[Önceki kontrolde](SYNCED.md) Tonal serisinin daha düşük geçmiş etkisine rağmen iki katkının da güncel olduğu durumlarda hata artmıştı. Bu seride geçici kararlar korunuyor. Değişiklik, geçici düzeltmeden önceki renk yanıtında.

## Yerel kestirim

a = P − X ve b = Q − P. Aynı dönüşüm bir kez daha uygulanırsa yeni artışın b’ye yakın olacağı varsayımını dört biçimde sınadık. Birinci kestirim b’nin kendisi. İkincisi, dönüşüm artışının a doğrultusundaki değişimini J = (b − a) aᵀ / (aᵀa + ε) ile kestiriyor. b’ye eklenen J b terimi ikinci artışın normunun yarısını aşamıyor. Üçüncü yöntem yönü sabit tutup yalnız a doğrultusundaki bağıl değişimi taşıyor. Dördüncü, ortak yön terimi ile iki artışın farkının üçte birini çarpıyor. ε = (2/255)².

[İlk hesap](transportfit.py) yalnız parlaklık üzerinden zorunlu koyu bölge yanıtı koydu. 96 eğitim bölgesinin 8 aramasında da eşzamanlı çözüm bulunamadı. Bu kez ayrı bir üst sınır da var. Kısıtlı doğrusal uzayda N1 küresinin izdüşüm yarıçapıyla X ve N1’in izdüşümlerinin uzaklıklarını toplayıp X’in sabit dik bileşenini kareler toplamına ekledik. En yüksek olası X RMS değeri 13,945931. Kısıt 14,03. Bu sınır yalnız tanımlı uzayın ham çıktısı için geçerlidir.

[İkinci hesap](agreementfit.py) iki artışın yön ve büyüklük uyumunu değişken yaptı. Uyumsuzluk arttıkça yerel kestirimin desteği azalır. Kalan renk cevabı 32 terimle aynı kuvvet kısıtları altında öğrenilir. Tutarlılık 1 − min(1, ‖b−a‖² / (‖a‖² + ‖b‖² + (1/255)²)). Bu değer hem parlaklık hem artış büyüklüğü için yumuşak bir destekle çarpılır. Her iki yanıt da aynı pikselde bağımsız olarak hesaplanır. Komşu RGB değerleri veya V3 çıktısı kullanılmaz.

32 eğitim aramasının 28’i üç tasarım sınırını çıkış sınırları öncesinde ve sonrasında karşıladı. En düşük N3 RMS 3,885683. V3 aynı bölgelerde 3,885202. Eğitimde üstünlük yok. İki katkı da güncelken kalan hatayı, kare değişimini, renk ve ışık kayıplarını ayrı ölçmek için dört aday seçildi.

| Aday | Yerel yanıt | N1 tasarım üst sınırı | Eğitim N1 | Eğitim X | Eğitim Q | Eğitim N3 |
|---|---|---:|---:|---:|---:|---:|
| Drift | b | 7,46 | 7,45491 | 14,03183 | 1,94112 | 3,88568 |
| Traverse | b ve sınırlı J b | 7,46 | 7,45420 | 14,03070 | 1,94003 | 3,93674 |
| Axial | b yönünde artış | 7,46 | 7,45726 | 14,03381 | 1,94274 | 3,89582 |
| Margin | b ve ek N1 payı | 7,36 | 7,35862 | 14,03111 | 1,94012 | 4,05532 |

Bu dört adayın doğrudan son çıkışları 96 bölgede çözücüyle 10⁻¹⁰ kod içinde eşleşti. İlk ayrımda bir stili dışarıda bırakınca parlaklık temelli ilk modelin uygun katsayı bulamaması, dağılıma bağımlı bir uyum riskidir. 288 ayrılmış bölge ve 120 kısmi örtü akışı bu döngüde tekrar kullanılacak bilinen karşı örneklerdir. Bunlardan yeni bağımsız sınav olarak söz edilemez.

## Tam ölçümler

Tek Witcher 3 sahnesinin üç stilinde katsayı hesabı dışında tutulan 288 bölge, 192 bilinen ince çizgi koşulu ve iki ayrı yazılımsal Vulkan işinin sonuçları. N3 ve N1 ilgili NVIDIA JPEG çıktısına RMS uzaklıktır. Son sütun çizgi deneyinde V3 rengi sabitken oluşan yeni renk adımlarını sayar. Öbür sütunlar yazılımsal Vulkan ölçümlerinin ortalamalarıdır. Her sütunda küçük değer iyi.

| Yöntem | N3 | N1 | Düz koyu iz | Dalga | Koyu doku iz | Dalga | Duvar iz | Dalga | Işık | Yeni adım |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V3 | 4,05875 | 7,61032 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 | 0 |
| Shield | 3,52203 | 8,77165 | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 | 196 |
| Drift | 4,03553 | 7,66015 | 0,09767 | 0,10134 | 0,64014 | 0,67797 | 0,34010 | 0,43788 | 0,72574 | 486 |
| Traverse | 4,08830 | 7,64150 | 0,10033 | 0,09878 | 0,66856 | 0,70651 | 0,34652 | 0,45658 | 0,69435 | 490 |
| Axial | 4,04708 | 7,65332 | 0,05918 | 0,06492 | 0,64509 | 0,67376 | 0,34377 | 0,44459 | 0,71720 | 496 |
| Margin | 4,21515 | 7,56139 | 0,09765 | 0,10620 | 0,63444 | 0,66955 | 0,34664 | 0,44860 | 0,68008 | 470 |

Axial düz koyu yüzeyde ortalama izi %38,65 ve dalgalanmayı %12,95 azalttı. Sekiz koşulun birinde iz, üçünde dalgalanma arttı. En büyük artışlar sırasıyla 0,00136 ve 0,01558. Koşullar [ham özette](evidence/flow_motion.json) saklı. Aynı adayın koyu dokuda izi %21,35 azaldı, dalgalanması %3,77 arttı. Önceki Ochre burada her iki ortalamayı da düşürebilmişti. N3 genel hatası %0,29 azalsa da 229 bölgede arttı ve N1 genel hatası %0,57 arttı. Genişletilmiş çizgi ölçümünde 6.898 yeni renk adımı var.

[120 bilinen akışta](FLOWREPEAT.md) ve [72 yeni akışta](LATTICE.md) tam dizi üzerindeki RGB hatası dört yeni adayda da V3’ü aşmadı. Kesmeden sonraki son üç karede her yöntem 72 koşulun tamamında geriledi. Burada yalnız üç ayrı durağan hedef var. Geçmiş devre dışı bırakılarak tekrarlanan karşı deneyde yalnız zemin rengini değiştirmek de avantajı tersine çevirdi. Dolayısıyla taşınan geçmişi değiştirmek tek başına yeterli olmayacak. [Eğitim içi çapraz denetim](TRANSFERCV.md) ve [ayrı bölgelerde etki ölçümü](FLOWENERGY.md) de tek bir ortak parlaklık kuralına güvenmemek için gerekçe sağlıyor.

[Sayısal denetimde](FLOWPARITY.md) ham fark 0,0001 kod altında kaldı. FP16 dönüşümünde 476 kanal farklı, son RGB8’de fark yok. Axial için statik sayım 674 okuma, 131 yazma ve 15 bariyer. Aritmetik komut sayısı 10.754’ten 10.949’a çıktı. Süre ve FPS ölçülmedi.

**3,00 reddedildi.** V3 kullanımda. 2,00 ve 1,00 bağımsız geçiş değerlendirmesine açılmadı. Hareketli NVIDIA eşlemesi, RX 9070 XT ile oyun performansı, gecikme ve uzun süreli kararlılık eksik. [Tekrar komutları](FLOW-REPLAY.md).

## Sonraki deney

Farklı giriş ailelerinde yerel kestirimin hatasını ayrı kalibre et. İki artışın yönü, eğriliği, büyüklüğü ve renk yoğunluğuna göre belirsizliği ölç. Güç kısıtlarını ve sabit görüntü sınırlarını koru. Yalnız yeni model sabitlendikten sonra yeni bir sınav dizisini puanla. Yukarıdaki 120 ve 72 akış bundan sonra bilinen karşı örneklerdir.
