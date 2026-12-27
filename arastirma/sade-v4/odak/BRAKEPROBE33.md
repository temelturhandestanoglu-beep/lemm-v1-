# Harbor · Gölge altında frenleme

**Shuttle’ın 22 → 0 kırmızı adımı Pinion’da 6 → 0.** İki ayrı hesap sorumlu. 3. karede Shuttle tam sıfırdan taşınan çok küçük kırmızı katkıyı büyütüyor. Pinion o kanalda doğrudan katkıyı kullanıyor ve ilk açık yaşta temiz eşle aynı RGB8’i üretiyor. 4. karede iki yöntem de güvenilir merkez çiftini çevredeki duvarın tahminine yaklaştırıyor. İkinci yaşta kalan fark burada oluşuyor.

Önceden açılmış Harbor `alt/shade/fps24`, 3,00. Dünya merkezi (68,107), kayıt dizini 8205. Ekran koordinatları kamerayla değişir. Örtücü 2. karede merkezi (251,49,89) ile kapatır. Gölge 3. karede ilk açılmayla başlar. Frenleme 4. karede hareketi 6’dan 5 piksele ve 5. karede 1 piksele indirir. Tam duruş ve gölgenin kalkması 6. karede birlikte gerçekleşir.

|Kare / yaş|Ekran x|Girdi|Shuttle olay|Pinion olay|Ortak temiz eş|
|---|---:|---|---|---|---|
|3 / 1|56|6,7,9|22,7,8|6,7,8|6,7,8|
|4 / 2|51|6,7,9|0,10,9|0,10,9|2,8,8|
|5 / 3|50|6,7,9|0,9,8|0,9,8|1,8,8|
|6 / 4|50|12,14,18|2,16,17|2,16,17|2,16,17|

Her karede olaydan kendi temiz eşini çıkardım. Enerji, bu artığın ardışık kareler arasındaki kanal değişimlerinin kareleri toplamı. 3 → 4 için Shuttle’da (−18,+2,+1) ile 329, Pinion’da (−2,+2,+1) ile 9. V3 olay (0,8,7) sabit, temiz eş (0,8,7) → (3,7,7) hareketli olduğundan enerji 10.

## 3. karede hangi yol ayrılıyor?

Olay için yuva 1, `goT=flat=1`, geçmiş geçersiz, boşluk sıfır. Merkez güveni sıfır. Uygun komşu bulunmadı. Kırmızı ağ girişinde hem olay hem eş için I = 0. Temiz eşteki taze katkı F = 0. Olaydaki F = 0,00001519918, yani yalnızca 0,00388 kod. Bu değer 1/255² = 0,00001537870 tabanının hemen altında. Hiçbir kanalın mutlak katkısı kendi paydasını aşmadığı için ortak geri dönüş devreye girmiyor.

Shuttle `G = F / (I·(1−I)+1/255²)` ile 0,988327 buluyor. Bu katsayı X’in, sonra ilk ara görüntünün ölçeğine taşınıyor. Pinion iki taşımada da I tam uçta olduğu için kırmızıda F’yi doğrudan alıyor. Ölçülen tüm değerler aşağıda RGB8 kod biriminde.

|Olay, 3. kare|İlk katkı|İlk görüntü|İkinci katkı|İkinci görüntü|Gösterim|
|---|---:|---:|---:|---:|---:|
|Shuttle|5,794|11,794|11,121|22,915|22,271|
|Pinion|0,004|6,004|0,004|6,008|6,284|

Aynı Shuttle izinde yalnız ilk taşımayı uçta F ile değiştirince enerji 38, yalnız ikinciyi değiştirince 105, ikisini de değiştirince 9. Bunlar geçmişe yazılmayan tek karelik hesaplar. İki taşımanın da değiştiği karşı hesabın bu merkezdeki RGB8 çıktısı, ayrıca ölçülen Pinion ile aynı.

## 4. karede duvarın payı

Yuva 0’da yeniden izdüşüm geçerli, `confidence=g_used=1`, `v4_gap=0`. Hem olayda hem eşinde `goT=0`. Taze merkez katkısı bit düzeyinde aynı. Olayda `g_late=0,833008`, `g_new=1`, `wall.one=0,782980`. Temiz eşte `g_new=0`. Merkez düzeltmesi kapalı. Özellikle olayda `v4_change=−1` bilinmeyen değişimdir. Ekran hareket ederken bu değerle değişmezlik çıkarılamaz.

Son duvar karışımının katsayısı `t=g_new·wall.one`. Öncesindeki değeri, kaydedilmiş son katkı ve duvar değerinden `(son−t·duvar)/(1−t)` ile geri hesapladım. Tablodaki değişimler kırmızı kod biriminde, son aşama kırpmalarından önce.

|Kare / katkı|Merkez|Karışımdan önceki değişim|Son karışımın değişimi|Son katkı|
|---|---:|---:|---:|---:|
|4 / ilk|−3,329|+0,108|−2,368|−5,589|
|4 / ikinci|−0,085|+0,015|−2,353|−2,423|
|5 / ilk|−3,329|+0,116|−1,472|−4,685|
|5 / ikinci|−1,507|+0,050|−0,752|−2,208|

4. karede ilk ara kırmızı 0,411’e iniyor. İkinci katkı onu sıfıra kırptırıyor. Duvar öncesi merkez çiftinin gösterimi (2,8,8), temiz eşle aynı. 5. karede iki akışın `g_first` ve `g_both` değerleri bile bit düzeyinde aynı. Olayda karışım katsayısı hâlâ 0,774687. Duvar sonrası RGB8 ayrışıyor.

## Bir sonraki deney için sınırlar

Yalnız 4 ve 5. karelerin iki akışında, gösterim işlevine duvar öncesi merkez çiftini verdim. Diğer kareler ve geçmiş aynı kaldı. Pinion’ın hedef merkezdeki ilk üç adım enerjisi 9, 3, 2’den 0, 0, 0’a indi. Çevresindeki 3×3 toplamları 92, 30, 18’den 31, 1, 0’a indi.

**Karşı örnek (69,108).** Aynı değişiklik ilk adım enerjisini 11’den 26’ya çıkardı. Bu komşuda 3. karede I kırmızısı 0,073 kod ve F −0,039 kod. Pinion’ın tam uç kuralı çalışmıyor. Olay (1,8,8), temiz eş (6,7,8). 4. karenin artığı sıfırlanınca önceki hatanın tamamı ilk zamansal farka yansıyor.

Önceden tanımlı koyu yüzeyde 3. karede açılan 1.214 merkezin özgün RGB8 ölçümünde ilk adımın toplam enerjisi aşağıdaki gibi.

|Yöntem|R|G|B|Toplam|Tepe ve konum|
|---|---:|---:|---:|---:|---|
|V3|7.484|1.149|428|9.061|11 · (74,60)|
|Shuttle|6.460|4.747|1.354|12.561|329 · (68,107)|
|Pinion|5.044|4.750|1.354|11.148|26 · (67,104)|

Pinion ve Shuttle arasında yalnız ilk yaşın 11 olay pikseli değişiyor. Bu 11 adım iyileşiyor, diğer 1.203 adım sabit. Altı yaş boyunca temiz eşler aynı. Pinion’ın V3’e göre kırmızı kazancını yeşil ve mavi kayıpları aşıyor. 3×3 karşı hesabı bu 1.214 merkeze genellenemez.

**Öneri.** Geçerli ve tam güvenli merkezde duvar ağırlığını yalnız açılma yaşından türetmek yerine iki katkının gerçekten ölçüldüğünü ve yeniden izdüşümden sonra aynı yüzeye ait olduklarını sınamak yararlı olabilir. İlk yaştaki uç yakınında yapılan taşıma da ayrıca sınanmalı. Bunu test ederken tek kare artıklarını ve zamansal farkı birlikte izlemek gerekir. Karşı hesap yeni bir aday veya kabul sonucu değildir.

## Ölçüm ve tekrar

[Harbor’ın düzeltilmiş adresleri](HARBOR28FIX.md) ile girdi, kamera, dünya sırası, alt ağ, host, kaynak, SPV ve ilk kayıt özetleri doğrulandı. Yalnız bu koşul yazılımsal Vulkan ile yeniden yürütüldü. llvmpipe LLVM 20.1.2, 2 yöntem × 2 akış × 28 kare. Her yöntemin 16.890 merkez × 6 yaş × 2 akış × 3 kanallık 608.040 baytı özgün kayıtla eşleşti. İki yöntemde toplam 1.216.080 bayt. Dünya etrafındaki 3×3 bölge için dört karedeki 21 ayrı ekran adresi `Answer` çıkışının 8–21. satırlarında bit düzeyinde okundu. C++ sonuçları dünyaya döndürdüğünde iz şeridinde kamera kayması da geri alındı. [Kanıt](evidence/brakeprobe33.json) içinde `records[0]` hedef, `split_code` kod birimli ayrım, `local` karşı hesaplar, `cohort` yalnız özgün koşulun koyu alt kümesi.

`odak` dizininden birim testleri ve geçici izi yeniden okuma

```sh
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_brakeprobe33.py
taskset -c 4 python3 -B brakeprobe33.py --reuse /workspace/scratch/brakeprobe33/tmpnwaydd1t
```

Aynı ortamda Vulkan ile yeniden çekip mevcut kanıtı doğrulama

```sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 4 python3 -B brakeprobe33.py
```

Ham çekimler `/workspace/scratch/harbor28a/run` ve `/workspace/scratch/harbor31a/run`, kaynaklar `/workspace/scratch/shuttle28/shuttle` ve `/workspace/scratch/pinion31/pinion`. Geçici dosyalar `/workspace/scratch/brakeprobe33` altında kalır. `--out` yalnız yeni dosya açar.
