# Shuttle 3,00 — kakma zeminin ilk iki açık karesi

**Aynı renkteki zemin merkezleri komşu çizgilere göre farklı katkı gerektiriyor.** En ağır yamanın 15 zemin merkezinde, ilk açık karede taze katkının kanallar içindeki en geniş aralığı ana ağda 9,88 ve alt ağda 7,83 kod. Bu katkı temiz eşle 15/15 özdeş. Duvarın kendi katkı tahmini `wall.own` aynı merkezlerde yalnız 0,0074 ve 0,0037 kod yayılıyor. `wall.its` için bu değerler 0,0142 ve 0,0092. Duvar karışımından sonra taze yuvadaki aralık 0,0304 ve 0,0181 koda düşüyor. İkinci açık karede iki katkı doğrudan kullanılınca temiz renge dönülüyor. Bu dönüş kayıtlı renk sıçramasının bir parçası.

## Kapsam ve ölçü

Önceden ölçülen `inlay/counter` geliştirme sahnesi, 384×216, sabit kamera, karşıt yönde kayan iki örtücü. İki ağda aynı 99 adres izlendi. İlk 25 adres iki ağda da en yüksek hareket enerjisi ve V3'e göre en büyük artışı veren 5×5 bölge. Kalanlardan 72 adres, bölge dışında, eksen komşularında iki sıcak çizgi, iki soğuk çizgi veya hiç çizgi olmayan zeminlerden seçildi. Her sınıfta ilk açık kare için çift ve tek fazdan on ikişer örnek var. NumPy üreteç tohumu 29015899. Son iki adres, önceki seçimleri dışarıda bırakıp önce ana, sonra alt ağda V3 rengi sabitken en büyük Shuttle adımını veren zeminlerden eklendi. Bunlar örnek ortalamalarına katılmadı. Bu tanı yeni bir kabul ölçümü veya bağımsız sınav değil.

Renk hatası, aynı adres ve yaşta örtücülü çıktıdan o ağın temiz eşini çıkarıp farkın R−G ve B−G bileşenlerinin mutlak büyüğünü almakla bulundu. Ara değerler 255 ile kod ölçeğine getirildi. Tablolarda önce ana ağ, sonra alt ağ bulunuyor. Sıçrama, V3'ün örtücülü RGB8 görüntüsündeki renk adımı tam sıfırken Shuttle'ın aynı görüntüde 1 kodu aşması. Bu 99 adreste temiz Shuttle renk adımı iki ağda da tam sıfır. Hareket enerjisi ise örtücülü ile temiz arasındaki RGB hatasının yaşlar arası değişiminin kareler toplamı.

| Zemin örnekleri | Adres | Sıçrama / V3 sabit, ana | Sıçrama / V3 sabit, alt | RGB8 renk hatası yaş 1 | Yaş 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| İki sıcak | 24 | 4/7 | 8/9 | 2,21 / 3,71 | 0,92 / 3,25 |
| İki soğuk | 24 | 7/11 | 13/13 | 5,08 / 2,21 | 3,58 / 1,96 |
| Çizgisiz | 24 | 0/10 | 1/9 | 0,54 / 1,25 | 0,29 / 0,54 |
| Tam yama, tüm yüzeyler | 25 | 8/15 | 8/15 | 6,20 / 8,40 | 0 / 0 |

## İki çizginin yanındaki 48 merkez

İlk açık yaşta merkez güveni 0, `g_here=1`, `v4_valid` ve `goT` kapalı. Duvar 48/48 çalışıyor, 47/48 konumda `v4_gap=0` ve merkez düzeltmesi devrede. Ortalama `wall.pf` 0,976. İkinci yaşta güven 1 ve `g_here=0,8330`. 34/48 konumda `v4_valid` açık. Geçmişi geçersiz kalan 14 konumdan yalnız iki tanesi ikinci yuvada tam güven yoluna giriyor. Öteki 12 konumun ilk yuvasında `g_here` yeniden kullanım sınırı 2/3'ün üzerinde. Toplam 46/48 konumda duvar ve merkez düzeltmesi yeniden devrede.

Aşağıdaki her satır aynı 24 adreslik faz grubunun bir yaşını gösteriyor. Q sütunları sırasıyla katkılar ilk birleştiğinde `g_both`, gösterim döngüsünden sonra `wallQ` ve merkez düzeltmesinden sonra `o` değerlerini temiz eşin karşılık gelen evresiyle kıyaslıyor. Son sütun kayıt öncesi `output`.

| İlk yuva | Yaş | O anki yuva | Girdi | Taze | İlk Q | Döngü Q | Düzeltilmiş Q | Çıkış |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 0 | 0 / 0 | 0 / 0 | 3,34 / 2,45 | 11,25 / 7,60 | 3,66 / 2,58 | 3,48 / 2,19 |
| 0 | 2 | 1 | 0 / 0 | 0 / 0 | 0 / 0 | 10,02 / 6,83 | 1,65 / 1,57 | 1,70 / 2,36 |
| 1 | 1 | 1 | 8,35 / 6,65 | 3,01 / 3,99 | 4,07 / 3,90 | 12,03 / 8,38 | 3,97 / 3,59 | 4,14 / 3,33 |
| 1 | 2 | 0 | 0 / 0 | 0 / 0 | 3,02 / 3,49 | 10,94 / 7,70 | 2,83 / 3,13 | 2,66 / 2,61 |

- **İlk yuva 0.** İkinci açık yaşta taze katkı, eski diğer katkı ve ilk Q temiz eşle 24/24 özdeş. Gösterim döngüsünden sonra yalnız 2/24 Q özdeş kalıyor. Bu iki nokta tam güven yolunu kullanıyor. Kalan 22 nokta geçerli geçmişte duvarı ve ardından merkez düzeltmesini çalıştırıyor.
- **İlk yuva 1.** İlk yaşta `g_into` ve taze katkı 24/24 farklı. Sonraki karede ilk yaşın taze katkısı diğer yuvada okunuyor. En büyük kanal farkı ana ağda 0,003891, alt ağda sıfır kod. İkinci yaşta yeni taze katkı 24/24 doğru olsa da diğer yuva ve ilk Q 24/24 temizden farklı. Yalnız ilk Q'yu korumak bu grupta temiz sonuca yetmiyor.
- **Yalnız sıçramalı çift çizgiler.** Ana ağın 11, alt ağın 21 adresinde ikinci yaşta ilk Q ortalama 1,06 / 0,97 kod hatalı. Döngüden sonra 13,17 / 8,09, merkez düzeltmesinden sonra 2,93 / 1,91, gösterim çıkışında 2,92 / 2,29 kod. Ayrıntılar `summary.two_jump` içinde.

## En kötü 5×5 ve iki ayrı zemin adresi

Merkez (158, 99), kare 4→5. V3 ve Shuttle hareket enerjileri ana ağda 402 ve 4481, alt ağda 2065 ve 5605. İlk yaşın 25 pikselinde de yuva 0, merkez güveni 0, `g_new=1`, ortalama `g_used=0,000000657`. `v4_gap` 0,00106 ile 0,19570 arasında. Hem `goT` hem merkez düzeltmesi kapalı. İlk Q renk hatası 7,37 / 7,53, döngü sonrası 6,45 / 8,64, çıkışta 6,10 / 8,29 kod. Yamanın tamamında duvar etkisi tek yönde ilerlemiyor. Yalnız 15 zemin merkezinde ortalama `wall.pf=0,967`, duvar karışımı `g_new × wall.one` 0,970 / 0,975. İkinci yaşta güven 1, `v4_gap=0`, çevre geçersiz, `goT=trustT=1`. İlk katkı saklanan diğer yuvadan, ikincisi taze ölçümden geliyor. Son görüntü 25/25 temizle özdeş.

Yamanın dışındaki (157, 102) ve (160, 102) iki soğuk çizgiye komşu. İki noktada da V3 ve temiz Shuttle adımı sıfır. Ana ağda RGB8 (24, 31, 12) → (27, 16, 0) ile **18 kod**, alt ağda (4, 36, 26) → (4, 47, 40) ile **11 kod** renk sıçraması oluşuyor. (157, 102) için ilk yaşta ana ağın temizle aynı taze katkısı yaklaşık (2,1 / −8,3 / −16,7) kod. Duvar sonrası gösterilen katkı (1,2 / −1,3 / −8,1) koda geliyor. Bu konumda `v4_gap=0,003198`.

## Kayıt ve doğrulama

`wireprobe26.py` alan düzeniyle `Answer` görüntüsünün örnek adreslerinden ayrılmış üst şeridine 90 adet 32 bit sözcük yazıldı. İlk sıfırlama karesi kullanılmadı. Gösterim alanları kalan 11 karede işaret ve sonluluk bakımından denetlendi. İlk iki açık yaşın 99 × 2 akış × 2 yaş × 2 ağ ölçümü saklandı. Özgün ve izlemeli Shuttle, iki ağda 8485 konum × 6 yaş × 2 akış × 3 kanal üzerinden toplam 610.920 baytta kayıtla ayrı ayrı birebir eşleşti. Yakalanan 792 gösterimin tamamı için aralık içine kırpılmış değerlerin alttaki FP16 değerine ve ardından en yakın RGB8'e dönüşümü kayıtlı baytlarla uyumlu. Bu davranış yalnız burada kullanılan sürücü ve örnekler için doğrulandı.

`records[].steps[].event` ve `clean` ham alanları taşır. `old_own` aynı yuvanın eski katkısı, `old_other` diğer yuvanın saklanan katkısı, `g_shown0/1` ilk birleşme, `shown0/1` gösterim döngüsü katkıları. `wallP/Q` döngü sonrası iki cevap, `first/o` düzeltme sonrasıdır. Çalışmayan duvar ve düzeltme alanları `null`. `wall_own` ve `wall_its` hata sütunları temiz eşin aynı ve karşı yuvadaki ilk katkılarını referans alır. Duvar ortalamaları yalnız duvarın çalıştığı örneklerdendir. `transfer` ilk yaş olayının ve temiz eşinin taze katkısını ikinci yaştaki kendi eski diğer katkısıyla karşılaştırır. Hata farkları doğrusal biçimde toplanamaz.

Odak dizininde özgün yerel girdilerle çevrimdışı doğrulama için

```bash
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 LP_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_dyeprobe29.py
taskset -c 4 python3 -B dyeprobe29.py --reuse /workspace/scratch/dyeprobe29
```

İkinci derleme ve 96 karelik bağımsız Vulkan tekrarı da ilk kaydın tamamıyla eşleşti. Aynı yerel ortamda baştan derleyip tekrarlamak için

```bash
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 4 python3 -B dyeprobe29.py
```

Betik varsayılan olarak `evidence/dyeprobe29.json` ile tam eşlik arar. `--out` yalnız yeni bir kayıt oluşturabilir. Kaynaklar `/workspace/scratch/shuttle28/shuttle` ve `/workspace/scratch/cam28a/run`. Ölçümde model veya katsayı değişikliği yapılmadı.
