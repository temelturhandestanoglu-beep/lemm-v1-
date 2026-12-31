# Geçmiş, aynı kare ve kesit tanıları

**Beş aday da görünen yüzey tanısını geçemedi.** Deneyler açık, sentetik geliştirme kontrolleridir. Görünür yüzeyin hedefi X=T. Burada hiçbir iyileştirme uygulamayan bir işlev başarılı olabilir. Bu deneyler gerçek aydınlatma, oyun, Silver, kör sınav veya kullanıcı tercihi hakkında karar vermez.

## Geçmişi ve bugünkü nesneyi ayırma

Sekiz farklı yüzeyde iki örtücü rengi ve örtücüsüz ikiz denendi. 20 karelik 81×17 dizilerde kamera hareketi, geri dönüş ve durma var. İlk açılma 10. karede. Aynı karenin çevresini değiştirmenin etkisini ölçmek için o anki örtücü rengini değiştirdik. Yeni görünen arka planın RGB değerleri birebir aynı kaldı. Önceki ve sonraki kareleri bağımsız olarak değiştirmek beş adayda da sıfır fark üretti. Tek kareyi ayrı çalıştırma farkı en çok 3,58×10⁻⁷. Bu nedenle gözlenen renk etkisi bu deneyde güncel kareden geliyor. Etkinin zamana yayılan görüntüsü yine de kusur sayıldı.

İz, nesneli ve nesnesiz çıktının farkının eski nesne rengine yönelen birim vektöre izdüşümüdür. Düz ve ters bileşenler ayrı ayrı sıfırdan kırpılır. Eski renk uzaklığı 0,02 altındaki veya gerçek hedefleri farklı olan yüzeyler dışarıda bırakılır. Her yaşta iki renk için ayrı ölçümler aile içinde eşit ortalanır. Ardından aileler eşit ağırlık alır. G32 karşılaştırması, G32'ye göre en kötü tek renk farkı, paydalar, p95, 0,001 üstü alan ve 4.000 eşli çekilişin aralıkları sayısal kayıttadır. Geliştirmede dondurulan α bütün adaylarda 1. Bu uç değer S32 ile özdeştir. Eşit etki büyüklüğü ayrıca gösterilmelidir. Karşılaştırma eşleştirilmiş büyüklük iddiası taşımaz.

FP32 doğrusal RGB sonuçları aşağıdadır. Her yaş sütununda ilk değer düz, ikinci değer ters izdir. Son sütun aynı yüzeydeki hedefe göre parlaklık hatasının yaş 2'den 3'e geçişte mutlak değişimidir.

| Ağ | 1 | 2 | 3–6 | 7+ | 2→3 |
|---|---|---|---|---|---|
| G32 | 0,002765 / 0,000310 | 0,000412 / 0,000051 | 0,000005 / 0,000000 | 0,000000 / 0,000000 | 0,000547 |
| C7 | 0,005483 / 0,001185 | 0,005409 / 0,000909 | 0,004145 / 0,000830 | 0,000979 / 0,000256 | 0,000991 |
| D9 | 0,006103 / 0,001591 | 0,005868 / 0,001619 | 0,004314 / 0,001318 | 0,001316 / 0,000820 | 0,001668 |
| A13 | 0,016387 / 0,001828 | 0,016404 / 0,001836 | 0,013730 / 0,001748 | 0,008191 / 0,001763 | 0,002580 |
| R15 | 0,012924 / 0,002271 | 0,012529 / 0,002220 | 0,010280 / 0,002143 | 0,006604 / 0,002028 | 0,001940 |
| R17 | 0,009867 / 0,003248 | 0,009654 / 0,003143 | 0,007399 / 0,003156 | 0,004154 / 0,002919 | 0,001802 |

R15 ilk yaş düz izinin G32 farkı için eşli %95 aralık [0,004379, 0,017119]. Eşit sRGB8 yolunda R15 ilk yaş düz/ters 0,013062 / 0,002318 ve 2→3 değişimi 0,001970. G32 karşılıkları 0,002804 / 0,000325 ve 0,000540. Her adayın 16 aile ve renk birleşiminden 14'ünde son karede hâlâ en az bir pikselde 0,001 üzeri mutlak izdüşüm var. Görüşten çıkarken etkilenen yüzey de sansürlenir. Bu durumda sönme süresi bilinmez. Diğer süreler 60 Hz varsayımıyla hesaplanır.

## Ölçüm denetimleri

Yaş ve eski renk kesikli en yakın geçerli yüzeyden gelir. Kesme, sıfırlama, karışık örnek, kamera dışı koordinat, derinlik ve kimlik uyuşmazlığı eski izi taşımaz. 2→3 testinde çift doğrusal aradeğerleme yalnız hata renginde uygulanır. Pozitif ağırlıklı her komşunun yaşı 2 olmalıdır.

10. karede açılan yüzeyde 12. kareye eklenen 0,07 hatayı 128 örnekte 0,070000008 ölçtük. Sabit üçüncü kare ölçümü sıfır çıktı. İlgisiz üçüncü kareye 0,11 eklenince sabit ölçü 0,11 oldu ve yüzey sonucu değişmedi. Gerçek hedefe de aynı 0,07 değişimi verince yüzey sonucu sıfır oldu. Yarım piksel kaydırılan doğrusal alanda yaş uyuşmayan 24 örnek dışarıda kaldı. 88 geçerli örnekte hata 5,42×10⁻⁹. Kasıtlı geçmiş ve gelecek kullanımını, işaret değişimini ve kaybolan yüzeyi ayrı birim testleri sınar.

## İlk farkın kaynağı

ASAMA.md ek tanısında örtücünün rengini 10. karede ters çevirdik. Ölçüm için araçlandırılan yolun her model ve aktarımda özgün çıkarımdan farkı sıfır. Yeni açılan yüzeyde merkez renkler aynı kaldı. S32 ve G32'de ilk evrişim çıktıları ayrıştı. S32'nin ham artık tepe farkı 0,233705, kırpma sonrası 0,205245 oldu. G32'de her ikisi 0,046722. Yeni adaylarda pikselin kendi renk ve kroma bilgisi değişmedi. Çevre öznitelikleri ve ardından ilk gizli katman farklılaştı. R17'de FP32 ham artık tepesi 0,460993, aynı birleştirme katsayısıyla 0,117177. Renk aktarımı kırpmadan önce başlıyor.

Nesneden 31 pikselden uzak bölgede A13, R15 ve R17'nin yerel öznitelikleri ve ilk iki katmanı aynı kaldı. Karışım katsayısının en büyük farkı 1 oldu. R17 ham artığındaki 0,572673 fark bu katsayı ortak kullanıldığında sıfıra indi. Bu uzak bölge kontrolü yedi ailede örnek buldu. Sekizinci ailede bölge boş, üç ailede 64 piksel altı var. İlk koşuda eksik payda tepe hesabında hata verdi. Boş değer olduğu gibi saklanarak düzeltildi ve test eklendi. Bu kısım yalnız mekanizmayı açıklar. Sekiz aile yeterliliği veya kabul sonucu vermez.

## Kamera ve tam kare

Bütün ağlar ilk sabit karede düzeltme üretti. Kameranın tam piksel çevrildiği deneyde aynı yüzey çevresinde 31 piksel pay bırakıldı. C7, D9 ve R17 için aynı yüzeyde tepe farkı sıfır. A13 0,011453 ve R15 0,009281. Arka plan ikizinde, 31 piksel yakında hiçbir satırda nesne yokken iki görüntü arasındaki FP32 tepe farkı A13 için 0,635780, R15 ve R17 için 0,588838. C7 ve D9 sıfır. Bu deneyde kare geneli değişebilir.

Önceki 18 basamak ve 10.080 P1 örneği A13 ve R15 için her iki aktarımda da geçiyor. Eski konum ve karo örneklerinde fark sıfır kaldı. Farklı görüntülerde aynı sonucu garanti etmiyor. KESIT.md ek deneyi 16×16 merkez ve her yönde 31 piksel pay kullanıyor. Tam kare ve bağımsız kesit aynı model ile ayrı ayrı değerlendirildi. Her iki aday da her aktarımda 33 örnekten 17'sini geçemedi. Gri basamakta fark yine sıfır. R17 ise daha önceki konum ve karo ölçümünde de başarısız. FP32 p99 ve tepe 0,024117 ve 0,027942. sRGB8 p99 ve tepe 0,025569 ve 0,033841. Ek kesit deneyinde her iki aktarımda 16/33 başarısız.

| Ağ | FP32 tepe | sRGB8 doğrusal tepe | sRGB8 kod farkı | 24 geliştirme karesinde en kötü FP32 |
|---|---|---|---|---|
| A13 | 0,513488 | 0,514850 | 75 | 0,132182 |
| R15 | 0,435036 | 0,433778 | 61 | 0,175536 |
| R17 | 0,370966 | 0,373619 | 51 | 0,132133 |

Üç model 32×32 örnekle aynı karenin genelinden bir karışım katsayısı hesaplıyor. Görüntü kesilince örnek ızgarası ve kapsanan içerik değişiyor. Aynı karenin tam görüntüsünden hesaplanan katsayıyı kesitte de kullandığımız ek tanıda üç modelin 33 örneğinin tamamında fark sıfır oldu. Bu gözlem bağımsız kesit başarısızlığını korur. Gerçek çalıştırıcının katsayıyı paylaştığı bu testle doğrulanamaz.

## Yeniden çalıştırma

G2 kökünde Bash ile, yeni yazılabilir yerel sonuç diziniyle çalıştırılabilir. Çıktılar yalnız sayısal değerler ve kimlikler içerir. Önceki çıktıların üzerine yazılmaz.

```sh
export PYTHONPATH="$PWD/s32/next:$PWD/s32:$PWD" PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
P=../.work/fresh/bin/python3
Q=s32/next/temporal
OUT=$(mktemp -d .work/temporal-XXXXXX)
"$P" -m unittest discover -s "$Q/tests" -v
for N in c7 d9 a13 r15 r17
do
    "$P" "$Q/evaluate.py" --model "s32/next/models/$N.lnr" --alpha 1 --out "$OUT/$N-temporal.json.gz"
done
for N in a13 r15 r17
do
    "$P" "$Q/frame_study.py" --model "s32/next/models/$N.lnr" --out "$OUT/$N-frame.json"
done
"$P" "$Q/stage_probe.py" --models s32/next/models/{c7,d9,a13,r15,r17}.lnr --out "$OUT/stages.json"
```

Kayıtlarda `rows` aile ve renk ölçümlerini, `summary` eşit aile sonuçlarını, `controls` bilinen hataları içerir. Başarısız ölçüm de geçerli deney kaydıdır. Komutun hata vermeden bitmesi kabul anlamına gelmez. Yüzey ve kesit kararları `pass` alanındadır. Katman tanısı karar üretmez. D9 için ilk geometri koşusu ve 13 sürümünü tanıyan yeni okuyucuyla tekrarının tüm sayısal sonuçları aynı kaldı. Yalnız okuyucu dosyasının SHA-256 değeri farklı. Geometri kayıtları ayrıca `s32/next/geometry/evaluate.py` ile alındı. 13 sürümünün ek kaynak kimlikleri aynı ağırlığın kesit ve yüzey kayıtlarındadır.
