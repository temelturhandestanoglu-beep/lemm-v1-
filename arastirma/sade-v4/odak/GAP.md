# Sade 3,00 · Tek katkı deneyleri

**Dört aday da reddedildi.** Galena düz koyu yüzeydeki kazanımı korudu ve 18 ışık koşulunun ortalamasını V3’ün %1,20 altına indirdi. Yine de beş ışık koşulunda daha çok iz bıraktı. İnce çizgide 256 yeni renk adımı üretti. [Önceden belirlenen tasarım](GAP-PLAN.md), [doğrulama](GAP-REPLAY.md), [başarısız koşullar](evidence/gap_regressions.json).

## Geçmiş ne zaman güvenilir?

Önceki serideki [Helium’u geçici olarak ölçtük](GAPTRACE.md). Işık değişiminden sonraki ilk karede izlenen 1.386.792 konumun hiçbirinde geçerli geçmiş yoktu. İkinci ve üçüncü karede hepsinde vardı. Bu fark iki ayrı hesabı sınamamızı sağladı.

- Zircon ve Opal, tek güncel katkıdan kestirilen artışı, önceki güven hesabının eksik ağırlığı kadar uygular. [Sekiz katsayı](GAPFIT.md) her başlangıç aşaması için yalnız 96 eğitim bölgesinden öğrenildi. Önceki sabit çıkışlar sırasıyla Helium ve Horizon’dan gelir.
- Galena ve Umber aynı iki temel hesabın hareket düzeltmesini üç kanala eşit dağıtır. Sınırdan önce hareket düzeltmesinin kanal toplamı korunur. Ana görüntü etkisi ve son renk sınırları değişmez. Bu iki deneyde de [işlemci hesabı](gapmodel.py) ve [gölgelendirici](gapshader.py) ayrı çalışır.

## Yazılımsal Vulkan

Her iki ağda 30, 45, 60 ve 90 Hz girişle ölçülen düz koyu yüzey ve renkli duvar sonuçları, koyu dokudaki yürüyüş ve ışık koşulları. Hatalar için küçük değer iyi. Işık son sütunda altı kare ortalamasıdır.

| Yöntem | Düz iz | Dalga | Doku iz | Dalga | Renkli iz | Dalga | Işık |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 |
| Helium | 0,05127 | 0,05654 | 0,49929 | 0,54585 | 0,32067 | 0,39964 | 0,91368 |
| Horizon | 0,08253 | 0,07065 | 0,49933 | 0,55201 | 0,32086 | 0,40885 | 0,87314 |
| Zircon | 0,05127 | 0,05654 | 0,49929 | 0,54585 | 0,32067 | 0,39964 | 0,72543 |
| Opal | 0,08253 | 0,07065 | 0,49933 | 0,55201 | 0,32086 | 0,40885 | 0,69219 |
| Galena | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,70599 |
| Umber | 0,08253 | 0,07065 | 0,49933 | 0,55200 | 0,32086 | 0,40885 | 0,67271 |

Galena’da V3’e göre iz ve dalgalanma sırasıyla düz koyu yüzeyde %46,85 ve %24,19, koyu dokuda %39,12 ve %15,93, renkli duvarda %21,34 ve %7,60 azaldı. Düz koyu yüzeyde sekiz koşulun birinde iz, ikisinde dalgalanma arttı. En büyük iz kaybı ikinci vekilde 90 Hz’de +0,01174, dalgalanma kaybı birinci vekilde 90 Hz’de +0,01160. Renkli duvarda sekiz koşulun üçünde dalgalanma arttı. [Tam kayıt](evidence/gap_motion.json).

### Parlamadan sonraki kareler

[18 koşul](evidence/gaplight.json) için ilk üç karenin ortalama mutlak hataları. V3’e göre kayıp sayısı ve en büyük artış altı kare ortalamasından hesaplandı.

| Yöntem | İlk | İkinci | Üçüncü | Kayıp / 18 | En büyük artış |
|---|---:|---:|---:|---:|---:|
| V3 | 3,45956 | 0,64539 | 0,06683 | 0 | 0 |
| Zircon | 3,56206 | 0,50705 | 0,23350 | 6 | 1,15091 |
| Opal | 3,35326 | 0,51698 | 0,23301 | 6 | 1,03057 |
| Galena | 3,56206 | 0,50701 | 0,11689 | 5 | 0,95324 |
| Umber | 3,35326 | 0,51692 | 0,11619 | 5 | 0,83243 |

Zircon ve Opal, Helium ve Horizon’a göre yalnız ilk karede değişti. Galena ve Umber’da ek olarak ikinci kare beş koşulda, üçüncü kare altı koşulda değişti. Dördüncü kareden itibaren hiçbirinin önceki eşine göre yaş ortalaması değişmedi. En büyük gerileme dört adayda da ikinci ağın orta parlaklıktaki duvarında iki karelik parlama sona erdiğinde oluştu. Aynı 77.044 konumda ilk kare Galena’da 12,04709, V3’te 5,76240 koddu. Tepe kanal hatası 18 ve 10 kod. Galena’nın üçüncü kare hatası 0,35827, V3’ünki sıfırdı.

## İşlemci deneyleri

[Çizgi sınavında](evidence/lines_gap.json) iki farklı renk ve boş duvar ayrı karşılaştırıldı. V3’ün R−G ve B−G farkları sabitken bir kodu aşan yeni adımlar sayıldı. İkinci sütun çifti [2.304 koşuldaki](evidence/transfer_gap.json) daha geniş deneyi gösteriyor. Son iki sütun [48 çapraz açılma](evidence/blind_gap.json) ile ilgili.

| Yöntem | Renk 192 | Boş 192 | Renk 2.304 | Boş 2.304 | İz | Dalga |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0 | 0 | 0 | 0 | 0,90058 | 2,48075 |
| Shield | 196 | 260 | 2.862 | 4.644 | 0,42038 | 1,09282 |
| Zircon | 470 | 770 | 7.452 | 11.350 | 0,65244 | 1,73087 |
| Opal | 536 | 786 | 7.394 | 11.118 | 0,62145 | 1,69890 |
| Galena | 256 | 258 | 4.382 | 6.454 | 0,73792 | 2,02565 |
| Umber | 236 | 256 | 4.284 | 6.070 | 0,73116 | 2,04010 |

Galena’nın 256 yeni renk adımının 150’si aynı maskede yuvarlamadan önce de bir kodu aşıyordu. Umber için bu sayı 236’da 140. [Ek tanıda](gaplines.py) son sınırlamayı iki yolla değiştirdik. Biri sabit çıkışın rengini koruyarak ortak hareket artışını mümkün olan aralığa kırptı. Diğeri üç kanaldaki kaybı birlikte en aza indirdi. İki yöntem de ham V3’ün renk farklarının sabit olduğu yerlerde yeni adım vermedi. FP16 ardından RGB8’de ilk yöntem Galena ve Umber karşılıklarında 94 ve 90, ikincisi 68 ve 74 yeni adım üretti. Ham ve yuvarlanmış maskeler farklıdır. [İki tekrarda](evidence/gaplines.json) bütün ölçüler aynı. İkinci yöntem durağan etkiyi de değiştirebilir. Ana ölçümlere bu tanılar dahil edilmedi.

[Tek kod değişimi](GAPPROBE.md) ayrıca gösterdi ki tek faz bilinirken eksik katkıyı 0,6 ile doldurmak ayrı bir sorun. İlk fazda sabit 5.328 karşılaşmada Helium’da 12, Galena’da 118 yeni adım var. İkinci fazda 16.730 karşılaşmada 38 ve 84 görüldü.

### Yeni açılma ve uzun kamera sınavları

[Glint](GLINT.md) adaylardan önce sabitlendi. Işıklı hareketli siluette Galena’nın ilk açılma izi 1,3259’dan 1,0416’ya, zamansal RMS hatası 1,2261’den 1,0799’a indi. Ortalama RGB hatası 1,7454’ten 2,9861’e çıktı. Bu hata ve en son durağan görüntünün hatası dört adayda da 32 koşulun tamamında arttı. Galena’nın 45 × 30, 40 Hz, geniş ağ ve geçerli vektörle 27. karede (12, 14) merkezli 5 × 5 alan hatası 1,4963’ten 6,6531’e çıktı. Güven hep tam olduğundan bu sınav eksik katkı kestirimini sınamıyor.

[43.200 karelik tekrar](evidence/long_gap.json) 32 koşulda 24 saniyelik kamera hareketi içerir. Doğru vektörlerle duruşta Galena’nın zamansal hatası 0,70733’ten 0,52567’ye indi. RGB hatası 5,33299’dan 7,06784’e çıktı. Bozuk vektörlerle duruşta zaman hatası ortalamada 1,13909’dan 0,91226’ya düştü ama altı koşulda arttı. Her iki rehber türünde de dört yöntemin duruş RGB hatası 32 koşulun tamamında V3’ten yüksek.

## Sınırlar ve karar

[Sabit görüntüde](GAPENERGY.md) iki fazda FP32 ve FP64 ile 214.990.848 kanal karşılaştırması önceki eşlere göre tamamen aynı bitleri verdi. 288 değerlendirme bölgesinde Galena N3 hatasını 4,05875’ten 4,04997’ye indirdi ama 204 bölgede geriledi. N1 hatası 7,61032’den 7,69359’a çıktı. [Materyal](evidence/material_gap.json) ve sabit NVIDIA çıktıları tek sahnenin üç stiliyle sınırlıdır.

[23.766.912 sayısal karşılaştırmada](evidence/parity_gap.json) 0,0001 sınırı aşılmadı. Zircon’da FP16 ardından RGB8’te bir kanal ayrıldı. [Statik sayımda](evidence/cost-gap.json) okuma, yazma, bariyer sayıları 674, 131, 15. Galena’da aritmetik komutlar 10.754’ten 10.999’a çıktı. Fiziksel donanımda maliyeti bilinmiyor. Eşlenmiş hareketli NVIDIA kayıtları ve RX 9070 XT üzerinde oyun, FPS, düşük yüzdelikler, kare süresi, takılma, gecikme ve uzun stabilite doğrulaması eksik.

Bu dört yöntemin sabit merkezini değiştirmeden N1 kaybı giderilemez. Sıradaki araştırmada stil başına hatayı ve ortak artışın RGB sınırıyla etkileşimini birlikte modelle. Üç stildeki kayıpları tek ortalamanın gizlemesini önle. Yeni sınavları eğitimden ayır. V3 korunuyor.
