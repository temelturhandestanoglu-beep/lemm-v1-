# Deney sonucu

**Kabul yok.** P07m ve P17 araştırma paketleri ayrı. Korunan önceki paket R42. Temel sürüm ve A1'e değişiklik yapılmadı. [Aday kimlikleri](candidate.json), [karar](state.json), [ölçümler](OLCUMLER.md), [aile gerilemeleri](assess/gerileme-28.md), [oyun karşılaştırmaları](screen/SONUC.md).

## Karar

| Madde | P07m ve P17 | Neden |
|---|---|---|
| A | GEÇTİ | ef297f92 tabanından yalnız pixel altında yeni dosyalar. Arşivde 1.218 eski dosya doğrulanıyor. Oyuna yalıtılmış kurulum. |
| B | KALDI | R42 genel ve hareket hatası korunmadı. Malzeme grupları ve en kötü aileler birlikte geçmedi. Yeni fiziksel sınav harcanmadı. |
| C | KALDI | G32 veto sınırları, ters iz, koyu yüzey, sRGB8 ince geometri ve zamansal kimlik ihlalleri. |
| D | KALDI | Canlı çıkarım ve görünür fark doğrulandı. L ve normal Taa hatası +0,001 sınırını aştı. |
| E | KALDI | B, C ve D başarısız. Fiziksel oynanabilirlik ölçümü ayrıca eksik. |
| F | ÖLÇÜLMEDİ | Silver Optimized Quality + Sade 2.00 için lisanslı eş R ve R2 yok. Yaklaşma ve görünüm ayrı ayrı açık. |
| G | ÖLÇÜLMEDİ | Windows x64 ve fiziksel RX 9070 XT yok. |
| H | BELİRSİZ | Yerel kurulum ve paket testlerinin kapsamı sınırlı. Windows temiz makine çalıştırması yok. |

## Aynı modelin kazanımı ve kaybı

P07m, oyun döngüsü ve paket yolunu en geniş kapsamda doğruladığımız araştırma adayı. Genel bir kalite galibi seçilemedi. Büyük değer daha iyi olmak üzere S32'ye göre fiziksel kazanım oranı ray2 FP32'de genel %103,31, hareket %106,01, sabit %99,78, metal %114,12, taş %84,58. Taşın %95 güven aralığı %76,58–95,74. R52'ye göre metal ve taş hatası daha düşük. R42 genel ve hareket hatasına yetişmiyor. Tam field geliştirme alanında X'e karşı hata 0,001900 azalıyor. En kötü ailede basit renk, yeniden eğitilmiş A1 ve tek piksel kontrollerinin kaybı 0,001'i aşıyor. Geliştirmede sabitlenmiş eş güç katsayıları gerilemede korunmadı. Fazla veya az güç eşit kalite demek değil.

Neverball tek lambalı girişte P07m'nin iki lambalı T hatası X'e göre %3,64 azaldı. Metal 0,150624 → 0,142733 ve gölge 0,012435 → 0,012224. Normal oyunda aynı bölgelerin hataları 0,041754 → 0,043927 ve 0,002041 → 0,011198. Ekran uzayındaki hata değişimi de 0,001591 → 0,002195. Gerçek oyunda görünür taş ve ten desteği yetersiz. Bu nedenle aynı karede ışık, malzeme ve iz kazanımını birlikte gösteren doğrulanmış örnek yok. En belirgin karşı örneklerden P13n, taş ortalamasını yükseltirken oyunda T hatasını 0,023319'dan 0,036830'a, nötr hatasını 0,003437'den 0,033725'e çıkardı.

P17 için kararın kare ortalamasına sabitlenmesi tek ve çift aydınlatmanın dokuzar anında hatayı artırdı. Yerel katkı var. X'e karşı normal Taa hatası yine +0,005757. [Karar müdahaleleri](screen/KARAR.md) ve [maskeler](screen/MASK.md) ayrı. Hiçbir oyun ortalaması başka oturumun X'iyle çıkarılmadı.

## Başarısızlıklardan türetilen deneyler

| Deneme | Gözlem ve sonraki adım |
|---|---|
| P00–02 | Eski fiziksel gradyan kopukluğu sayısal fark ile ayrıldı. Yerel karar bazı oyun karelerini iyileştirdi, Light32 izleri kötüleşti. [Hedefi bilen 1/8 ızgara](evidence/bounds.json) ray2 geliştirmede 0,021921, P01 0,046220. İki ailelik açık tanı. |
| P03–06 | Tek başlık, ortak ve ayrık kapı, merkez, yakın, öğretmen çıkarma ve serbest düzeltme denendi. P05c kimlikte sıfır iz sağlarken taştan kaybetti. P06 oyun Taa hatası +0,005693. |
| P07–08 | 1.200 adım, ayrı hareket, doku, güç ve malzeme kayıpları. 947 ve 2027 tekrarlarında P07m ray2 sonucu 391'den kötü. Eğitimde tek bir iyi tohum kabul sayılmadı. |
| P09–11 | 16 farklı lamba yerleşimi, R42 uzman karşılaştırması ve sıcak başlangıç. P10 ray2 geliştirme 0,033209'a yaklaştı ama Light32 0,045319'a bozuldu. |
| P12–13 | Islak taş, parlak metal, kumaş, ten, saç, bitki, tel ve kapı çiftleri. Daha dar alanda sabit yüzey değişimi düştü. Hareket, taş ve oyun desenleri birlikte tutmadı. |
| Beş repair işi | Ters iz, zayıf düzeltme, taş, sınır ve sabit arka plan. Zayıf düzeltme işinde kapı hatası 0,004657 → 0,000809. Ray2 kazanım oranı %92,20 ve G32'de 8 veto. [Karar sırası](evidence/frontier.json). |
| P14–15 | Alt piksel teller, sRGB8 kodlama ve iki aktarım duyarlılığı. Ekrandaki kayıp kenarlar 108, 108, 82 ve 108. Sıfıra inmedi. |
| P16–17 | Görünür lamba, kapalı yüz ve ikisi birlikte. P17 ışık farkı hatasını 0,049764 → 0,025560 düşürdü, yanıltıcı işaret 0,002096 → 0,000998. Ray2 ikizinde değişim büyüdü. |
| P18 ve P18f | Çatışan güncellemeleri ikiz gradyanına göre yansıtma ve sabit gövde. P18 ışık hatası 0,025325, yanıltıcı tepki 0,000884. Taş kazanımı yaklaşık %46. |
| P19-01…11 | Ortak kapıyı bozmayan doğrusal çıktı düzeltmesi. En çok hata veren yeni yüzeyle koşulu genişletme. Son modelde Light32 geliştirme hatası 0,057272. P19-02 ve P19-11 gerçek oyunda işlendi. İlk özel ekran açılış hatası, yalıtılmış Xvfb ile tekrarlandı ve giderildi. |
| P17D3 | Aynı P17 ağırlığıyla görüş yarıçapı 30 → 90 piksel. Yoğun ışık deneyi hatası 0,040167 → 0,016385. Yanıltıcı tepki 0 → 0,000671. Açık ray2 iki olayında hata 0,038929 → 0,043796. Field ikiz değişimi 0,000732 → 0,001332. Tek çözüm olarak elendi. [Canlı ve dokuz faz](stride/README.md). |

## Sınırlar

* P07m'de düz ve ters hale tepe değerleri sentetik geometri kesitlerinde sıfır. sRGB8 hareketli 74.830 kenarda 82 kayıp, 6 yeni kenar, 3 ayrılma ve 41 kayıp şerit. Konum ve kalınlık sapması 0,953008 piksele çıktı. [Geometri](assess/results/p07m-geometry.json.gz).
* 109 FP32 ve 110 sRGB8 sıfır iz ihlali, 32 koyu koşul çözümsüz. [Zaman](assess/results/p07m-temporal.json.gz). İki yön ve dört yaş ayrı. G32 ortalamalarını geçen hatalar silinmedi.
* Gözlemlenebilir RGB aynı kaldığında farklı iki hedefin tek tahminle ulaşılabilir L1 hatası en az hedefler arasındaki L1 uzaklığın yarısı. Sekiz gizli örnekte ortalama alt sınır 0,025955. Bu yalnız ilgili örneğin fiziksel sınırı. Başka hatalara mazeret veya kabul muafiyeti sağlamıyor.
* [32 doğal çözünürlük deneyi](native) 48×48 iç alan ve 30 piksel çevre payı kullanır. Gerçek çözünürlüğünde üretilen bu pencereler tam kare sınavı sayılmadı. [Mesafe deneyi](reach) ve [faz karşılaştırması](evidence/dilated.json) ayrı.
* 1080p ve 1440p doğrudan işlev testleri P07m'de gerçekleştirildi. İlk karanlık geçiş ve erken boyut değişimi başarısızlıkları [motor kaydında](engine/README.md). Doğrudan 1080↔1440 geçişi ve donanım dayanıklılığı kanıtlanmadı. Gerçek FPS, p99, %1 düşük, giriş gecikmesi, mikro takılma, GPU kuyrukları, VRAM ve iki 1.800 saniyelik oturum ölçülmedi.

## P20 ve son denetim

P20, P17D3'te gözlenen uzak ışık ile yakın kenar çatışmasına yanıt olarak eklendi. 65 LNG3 eğitim ve çözüm denemesinin ardından, tek gövdeyi iki farklı örnekleme aralığında değerlendiren 66. modeldir. [LNP1 ağırlığı](wide/p20.lnp) ve [deneysel kaynaklar](wide/MOTOR.md). Eğitimde yakın doku, iki çevrenin renk farkı ve iki geometrik güven üzerinden beş katsayı çözüldü. Ortak gövde bir kopyadır. Piksel çıktısına eklenen fark yalnız Rec.709 parlaklığıdır. Çıkış kırpıldığında renk yine değişebilir.

* Sekiz açık ailede yoğun ışık değişimi hatası P17 0,040187, P20 0,020039. Özgün yoğunlukta 0,022528 → 0,027670. Düşük daha iyi. Kapı her malzemeyi doğru ayırmadı. [Ölçek çiftleri](wide/paired.json).
* [Gerçek oyun döngüsü](wide/p20-live.json) ve [aynı karede bağımsız CPU karşılaştırması](wide/OYUN.md) ayrı. P20 canlı 8,839230 saniye, 168 oyun karesi, 150 etkin, 0 atlama. İkinci oturumda P17 canlı, P20 kayıpsız aynı X üzerinde. T hata artışı +0,000482, L +0,006128, Taa +0,006224. Normal oyundaki dokuz karede P20, P17 ve sabit kapıyı geçemedi. Birleşik başarı gösterilemedi.
* [Fiziksel gerileme](wide/p20-open.json.gz) ray2 genel ve hareket R42'yi, taş R52'yi geçemedi. Metal 0,102038 ile R52'nin 0,103851 değerinden düşük. [Şekil](wide/p20-geometry.json.gz) FP32 halo ve çizgileri korudu. sRGB8 sıralı eşlemede 108 kayıp, 30 ek kenar, 15 bölünme ve 54 kayıp şerit var. [Zaman](wide/p20-temporal.json.gz) FP32 ve sRGB8 için ayrı ayrı 112 sıfır iz ihlali, toplam 32 karanlık pozlama koşulunda çözümsüz. İlk zaman denemesinde eksik müdahale argümanı ölçümü durdurdu. Bağdaştırıcı düzeltildi, iki test baştan çalıştırıldı.
* Ayrı P20 Windows paketi ve fiziksel test yok. Önceki paketlerin doğrulaması buraya taşınmadı. P20'nin açık kalite ve oyun eşikleri başarısız. Geçerli Silver veya fiziksel performans verisi yok.
