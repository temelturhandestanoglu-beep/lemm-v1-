# Silver 3,00 · Sabit duvarda Spar renk adımı

**Tek ve çift kareler arasındaki fark şeritsiz ikizde de görülüyor.** Her iki V3 kaydında da rengin aynı kaldığı adreslerde çift kareye gelen adımlarda Spar’ın olay oranı şeritlide %3,345, ikizde %2,027. Tek kareye gelen adımlarda %0,534 ve %0,332. Şeride yaklaşınca ek risk görülüyor. 16×16 blokların kenarında genel bir yoğunlaşma saptanmadı.

[Bağımsız hesap](phase.py) [eşlenmiş olay kaydını](../evidence/real/silver-3-v3-spar-event.json) ve [şeritsiz ikizli kaydı](../evidence/real/silver-3-v3-spar-stripe.json) kullanır. [Sonuç](silver.json) Silver ağının sekiz karelik yapay şerit sınavıyla sınırlıdır. Yeni yöntem veya kabul kararı üretilmedi.

## Payda ve zaman

Kare 0–7 arasında şeridin hiç örtemediği 80.080 adres seçildi. Taranan alan x=32…111, y=21…299 dikdörtgenidir, tamamı dışarıda bırakıldı. Her adımda `(R−G,B−G)` farkları işaretli tamsayılarla ölçüldü. Payda V3’te iki renk farkı da değişmeyen piksel-adımlardır. Spar’da bu ikilinin en az bir bileşeni bir koddan fazla değişince olay sayılır. Bu alanda kaynak RGB ve hareket vektörü sabit kalır. Ağın yanıtı değişebilir.

| Adım | V3 sabit | Olay | Oran |
|---|---:|---:|---:|
| 0→1 | 19.482 | 76 | %0,390 |
| 1→2 | 21.451 | 557 | %2,597 |
| 2→3 | 19.606 | 93 | %0,474 |
| 3→4 | 41.111 | 1.373 | %3,340 |
| 4→5 | 17.539 | 111 | %0,633 |
| 5→6 | 39.232 | 1.603 | %4,086 |
| 6→7 | 15.907 | 124 | %0,780 |
| **Toplam** | **174.328** | **3.937** | **%2,258** |

Çift bitişte 3.533/101.794 (%3,471), tek bitişte 404/72.534 (%0,557). Başlangıç adımını çıkarınca tek bitiş oranı %0,618. Değişen payda etkisini sınamak için bitiş indeksleri (2,3), (4,5), (6,7) aynı konumda eşlendi. Her iki adımda V3 rengi sabit olan 23.681 konum-çiftinde yalnız çift bitişte 676, yalnız tek bitişte 107, ikisinde birden 33 olay görüldü. Aynı denetim şeritsiz ikizde 62.424 konum-çiftinde sırasıyla 1.259, 152 ve 58 verdi. Bu örnekler istatistiksel olarak bağımsız sayılmadı. Çift bitişi belirli bir iç yuvaya bağlayacak ara veri yok.

## Renk adımı nasıl oluşuyor?

3.937 olayın 3.900’ü tam iki, 32’si üç, dördü dört, biri beş koddur. **3.629 olayda (%92,2) hiçbir RGB kanalı bir koddan fazla oynamadı.** G bir kod artarken R veya B bir kod düştü (2.192 olay) ya da G bir kod azalırken en az biri arttı (1.437 olay). Bu durum bir kodluk kanal hareketlerinin farkta nasıl ikiye çıktığını açıklıyor. Sürekli ağ çıktısı saklanmadığından yuvarlama ve ağ içi hareketin ayrı payları bu kayıttan belirlenemez.

Tek konumda en fazla üç olay var. 3.679 konumda tek, 120 konumda iki, altı konumda üç olay var. En büyük olay (30,154) adresinde 1→2 adımında görüldü. Şeritli V3 her iki karede [60,55,41], Spar [63,54,38]→[59,55,39]. Böylece Δ(R−G)=−5, Δ(B−G)=0. Şeritsiz Spar [58,54,36]→[58,53,35] ile yalnız bir kodluk renk adımı gösterdi.

## Konum ve şerit etkisi

Uzaklık, x ve y ayrımlarının büyüğüyle en yakın şerit pikseline ölçüldü. Soldaki iki sütun adımın iki ucundaki şeritlerin birleşimine, sağdakiler sekiz karenin tamamında süpürülen alana göredir.

| Uzaklık | İki uç, olay/payda | Oran | Tüm yol, olay/payda | Oran |
|---|---:|---:|---:|---:|
| 1–4 | 25/157 | %15,924 | 207/4.647 | %4,454 |
| 5–16 | 218/4.510 | %4,834 | 528/16.571 | %3,186 |
| 17–32 | 409/11.299 | %3,620 | 566/23.771 | %2,381 |
| 33–64 | 886/32.428 | %2,732 | 580/23.075 | %2,514 |
| 65–128 | 1.011/50.154 | %2,016 | 898/47.692 | %1,883 |
| ≥129 | 1.388/75.780 | %1,832 | 1.158/58.572 | %1,977 |

İki uca 1–4 piksel yakınlıkta payda yalnız 157. Şerit yolundan en az 129 piksel uzakta da çift bitiş oranı %3,024 ve ilk adım dışındaki tek bitiş oranı %0,547.

- 16×16 bloğun kenara en yakın halkasında 876/41.429 (%2,114), merkez 2×2’de 54/2.777 (%1,945), iç 8×8’de 992/43.893 (%2,260). Girdide 32 piksellik tekrar bulunduğundan her ikinci 16 sınırı kaynakta da farklıdır. 32 sınırına bitişik olmayan 16 sınırında %1,681, 32 sınırında %2,592 ve diğer piksellerde %2,303.
- İki eksende de ekran merkezi 159,5’tir. Merkezden büyük eksen uzaklığının tam kısmı 0–39, 40–79, 80–119 ve 120–159 pikselken oranlar %2,266, %2,197, %2,081 ve %2,380. x/y tek ve çift kombinasyonları %2,188–2,325 aralığında. Konumsal farklar zaman ayrımından küçük.

## İkizle hangi ayrım yapılabiliyor?

Şeritsiz ikizin kendi V3 sabit paydasında 3.256/261.683 (%1,244) olay var. İki kayıtta **aynı konum ve adımda** V3 renginin sabit kaldığı 87.902 adım alınırsa şeritlide 2.077 (%2,363), ikizde 1.261 (%1,435) olay bulunur. Yalnız şeritlide 2.038, yalnız ikizde 1.222, ikisinde birden 39 olay görülür. Dokuzunda işaretli iki renk adımı da aynıdır. Net 816 farkın yanında iki yöndeki değişime bakılmalıdır. Şeritlideki kalan 1.860 olayın şeritsiz V3 rengi zaten hareketlidir.

İki yöntemin iki uçta da şeritli ve şeritsiz RGB’sinin birebir eşit olduğu ortak küme boştur. Bu yüzden şeritsiz ikizin yanıtına yalnız aynı ham girdi üzerinden koşul konabilir. İç mekanizma için sınanabilecek açıklama, art arda gelen iki gösterim evresinin ters yönlü birer kodluk değişimleri farklı sıklıkta üretmesidir. Bunu ayırmak için aynı merkezi iki evrede yuvarlama öncesi ve sonrası izlemek gerekir. İkiz farkı ağın geniş çevreye tepkisini de içerir. Açılan duvarda ölçülen 485/5.645 yeni renk olayı ayrı bir popülasyondur, buradaki 3.937 olaya eklenmedi.

## Tekrar ve kimlik

```sh
source /workspace/scratch/env.sh
cd /workspace/sade/arastirma/sade-v4/mochi/phase
taskset -c 0 nice -n 18 python3 -B -m unittest -v test_phase
taskset -c 0 nice -n 18 python3 -B phase.py \
  --twins ../evidence/real/silver-3-v3-spar-stripe.json --out silver.json
```

`--twins` verilmezse yalnız şeritli ölçüm yapılır, ayrı bir `--out` gerekir. Small için `--model small --pin "$OLAY_SHA"` ve ikizli ölçümde ayrıca `--twins ../evidence/real/small-3-v3-spar-stripe.json --twin-pin "$IKIZ_SHA"` kullanın. İkiz raporunun yanında ağın `-3-v3.json` ve `-3-spar.json` kayıtları gerekir. `--event` ve `--lab` ile olay raporu ve arşiv kökü verilebilir. Asıl kayıtların mutlak dosya yolları denetlenir.

Betik sürücü, ICD, çalıştırıcı, iki shader çifti, ağırlık, günlük, durum, RGBA ve kare özetlerini karşılaştırır. V3’ün özgün c koşusunda ayrı launch dosyası yoktur. Dosya imzaları ve kayıt alanları kontrol edilir. Tekrarların görüntüleri ve sayaçları birebir aynı olmalıdır. Ölçüm yalnız mevcut arşivleri okur. Silver için azami süreç belleği 74.360 KiB ölçüldü.

## Small 3,00 ile bağımsız tekrar

[Small kaydında](small.json) hiç örtülmeyen alanda 108.342 sabit V3 renk adımının 4.413'ünde yeni karşıt renk olayı görüldü. 4.239'unda RGB kanallarının her biri en fazla birer kod değişti. Çift kareye gelen adımlarda 4.075/50.790, tek karelere gelenlerde 338/57.552. Bu dağılım Silver'daki yönle tutarlı. Olay sayısı gözle görülebilir kusur sayısı olarak yorumlanmamalı.

```bash
p=../evidence/real/small-3-v3-spar-event.json
t=../evidence/real/small-3-v3-spar-stripe.json
python3 -B phase.py --model small --pin "$(sha256sum "$p" | cut -d' ' -f1)" --twins "$t" --twin-pin "$(sha256sum "$t" | cut -d' ' -f1)" --out small.json
```

## Sabit bir tek ve çift kare farkı yeterli mi?

[İzdüşüm deneyi](projection.py) her pikselde yedi ardışık RGB adımını, işareti her adımda değişen tek bir vektörle açıklamayı dener. Geleceği gören bu hesabın açıkladığı kareler toplamı oranı bir üst sınırdır. Gerçek bir düzeltme için yalnız 1 → 2 adımını ölçerek 3 → 4 ve 5 → 6 adımlarından çıkardık. Bu iki çift ilk çiftle kare paylaşmıyor. Aşağıda son iki adımın kalan hata enerjisinin eski enerjiye oranı da var. Birin üzeri gerileme.

| Ağ ve güç | V3 açıklanan pay | Araştırma adayı | Aday açıklanan pay | Önden kestirim sonrası enerji oranı |
|---|---:|---|---:|---:|
| [Small 1](projection-small-1.json) | %4,0 | Chime | %30,6 | 1,84 |
| [Silver 1](projection-silver-1.json) | %7,7 | Chime | %40,2 | 1,44 |
| [Small 2](projection-small-2.json) | %11,0 | Aralık | %9,0 | 1,77 |
| [Silver 2](projection-silver-2.json) | %13,5 | Aralık | %12,6 | 3,38 |
| [Small 3](projection-small-3.json) | %8,3 | Spar / Pergel | %11,3 / %8,7 | 2,68 / 2,52 |
| [Silver 3](projection-silver-3.json) | %11,7 | Spar / Pergel | %12,7 / %11,7 | 3,29 / 3,25 |

Chime'da yuva sırasıyla güçlü bir ilişki var. Önceki farkın aynı kalacağını varsaymak, tüm adaylarda hatayı artırdı. Çıktıdan sabit bir renk çıkarmayı bıraktık. Bir sonraki kontrol doğrudan tek ağ değerlendirmesi ve iki yuva arasındaki gerçek girişleri inceliyor. Her yöntem için aynı modele ait iki ham dizinin baytları, günlükleri ve [grafik kayıtları](../GRAPH.md) yeniden okundu.

```bash
python3 -B -m unittest test_projection
for m in small silver
do
  for p in 1 2 3
  do
    python3 -B projection.py "$lab" "$m" "$p"
  done
done
```
