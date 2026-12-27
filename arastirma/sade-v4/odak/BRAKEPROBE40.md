# Keel38 · Fren sırasında yuvanın yaşı ve duvar etkisi

**Merkez güveni 4. karede bire dönüyor, iki katkının yaşı hâlâ farklı.** Açık yaş 2’de önceki karede yenilenmiş katkı `stored` içinde. `own_at` ise açılma anına taşınmış eski değeri veriyor. Bu ayrım, aynı güven düzeyindeki komşularda bir karışım değişikliğinin neden ters sonuç verebileceğini gösteriyor.

İki ağda 38a Keel38 ölçümünün 16.890 merkez × 6 yaş × 2 kol × RGB8 dilimiyle tanı programının çıktısı birebir aynı. Ağ başına 608.040, toplam 1.216.080 bayt karşılaştırıldı. Aynı sahnede Spar ve Keel38’in de bütün bu baytları eşleşti.

## 1.837 renk adımının dağılımı

|Ağ|Koyu ve aynı girdide, tüm frenler, yalnız shade/24|3 → 4, tüm açık yaşlar|3 → 4, ilk açık yaş 1 → 2|İlk yaşta temiz eşte de >1|
|---|---:|---:|---:|---:|
|base|323|310|288 / 420|172|
|alt|1.359|1.199|758 / 1.174|708|

Önceki sekiz koşuldaki 1.837 olay adımının 1.682’si bu iki akışta, 1.509’u yalnız 3 → 4 geçişinde. Bu geçişte yaş 1 → 2 örnekleri 1.046 adım getiriyor. Tablodaki paydalar her ağın 1.214 açılan koyu merkezinde V3 olay renginin sabit kaldığı geçiş sayıları. Aynı yaşta 880 olay adımında temiz eş de bir kodu aşıyor. Bu kesişim için V3 temiz renginin sabitliği aranmıyor. Temiz görüntüdeki adımla olay eksi temiz hatasındaki değişim ayrı ölçülmeli.

## Dokuz merkezin durumu

Her iki ağda aşağıdaki yol sayıları aynı. `v4_gap` iki kolda da beş karenin tamamında sıfır. Merkez yaşı ve geçerlilik yine değişiyor.

|Kare|Yuva|Olayda merkez yaş işareti|Geçerli merkez|Taşıma|Duvar|Temiz eşte geçerli merkez|
|---|---:|---|---:|---:|---:|---:|
|2, örtülü|0|0|0|6|3|9|
|3, açılma ve gölge|1|1|0|6|3|0|
|4, fren|0|0,833008|7|1|8|9|
|5, fren|1|0,666016|9|0|9|9|
|6, duruş ve gölge sonu|0|0,499268 veya 0,666016|0|9|0|0|

3. kare olayda `g_new=1` ve merkez güveni 0 veya 0,804199. Temiz eşte merkez yaş işareti sıfırken `g_new` 0,092–0,654 aralığında. Işık değişimi de etkinleşmeye eşlik edebiliyor. 4’te oyun girdisi sabit, hareket 6’dan 5 piksele iniyor. Olayda dokuz merkezin güveni ve `g_new` bir. Temiz eşte güven bir ve `g_new=0`. (79,54) ve (83,47) olayda hâlâ geçersiz. (83,47)’de `g_used` da bir olduğu halde çevre koşulu sağlanmıyor.

İki ağdaki 18 olay izinin her birinde, 4 ve 5. karelerde `own_at` önceki karenin `stored` değeriyle tam eşleşiyor. Aynı karelerde `stored` ile önceki `fresh` arasındaki en büyük kanal farkı sırasıyla 0,0004864 ve 0,0019455 kod. 4’te `own_at` ile önceki `fresh` arasındaki fark 6,253 koda varıyor. Bu yüzden geçerli geçmişi ilk gördüğümüz anda `now_at−own_at` iki yeni ölçümün farkı sayılmamalı. Karşı yuvada bir önceki güncellemeyi görmek için `stored` kullanılabilir. 5. karede `own_at` da açıldıktan sonraki ölçüme ulaşmış durumda. Örneklerde derinlik kılavuzu etkin. Gölgelendiricinin `lately` yordamı yaş işaretini yakın çevreden taşıyıp her karede 1/6 azaltıyor. Bu işaret tek başına kesin bir zaman sayacı vermez.

## 4. karede duvarın etkisi

4. karede 18 örneğin tümünde olay ve temiz eşin `fresh` ile `g_first` değerleri eşit. İlk işlem sonrası iki yolun ayrımı hâlâ farklı olabiliyor. Aşağıdaki karşı hesap yalnız `v4_valid` doğru olan yedi konumla sınırlı. Bu yedi olay merkezinde taşıma ve son merkez düzeltmesi kapalı, duvar etkin. Temiz eşlerinde duvar da kapalı. Böylece yalnız 4. karede duvar öncesi merkezi gösterime vermek, bu örneklerde duvarın katkısını ayırıyor.

|Ağ|V3 enerji / olay adımı|Keel38 enerji / olay adımı|Yalnız 4. kare duvar öncesi enerji / olay adımı|
|---|---:|---:|---:|
|base|50 / 0|179 / 7|9 / 1|
|alt|63 / 0|73 / 6|28 / 4|

Enerji iki yaş arasındaki olay eksi temiz RGB değişiminin kareler toplamı, birim kod². Bu sayılar seçilmiş tanı noktalarına özgü. Alt ağda komşu iki nokta ters tepki veriyor.

- **(68,107)** Olay ve temiz eş 3. karede (6,7,8). Sonraki karede olay (0,10,9), temiz (2,8,8). Duvar öncesini göstermek olay rengini de (2,8,8) yapıyor. Enerji 9’dan sıfıra inse de olay renk adımı 9’dan 5 koda iniyor ve eşiği hâlâ aşıyor. Bu karede `t=0,782980`. Kırmızıda `g_first/g_both` 2,671 ve 2,586 kod iken duvar sonrası 0,411 ve 0 kod.
- **(69,108)** 3. karede olay (1,8,8), temiz (6,7,8). Sonraki karede duvar öncesini almak renk adımını 3’ten 1 koda indiriyor ama enerjiyi 11’den 26’ya yükseltiyor. İlk yaştaki artık bir sonraki karede daha hızlı kapanıyor.
- **(83,47)** Bu geçersiz kontrol noktası tablonun dışında. Burada `goT=1`. Taşıma öncesine dönmek iki ağda da 2 kodluk yeni adım oluşturuyor. Bunu duvar kaybı saymak yanlış olur.

## Hangi örnekler izlendi?

[Harbor’ın sabit adreslerinde](HARBOR28FIX.md) yalnız `shade/fps24`, güç 3,00. Eski [fren tanısının](BRAKE37.md) V3 rengi sabitken yeni adım tanımını kullandım. İki karşıt bileşen R−G ve B−G. V3’te ikisinin de değişimi sıfır olmalı. Spar’da en az bir mutlak değişim bir kodu aşmalı. Koyu ve fiziksel giriş RGB’si aynı kalan fren geçişleriyle sınırlı. Kayıtlar sekiz Harbor koşulunun ikisinden geliyor.

35a ve 36a SHA-256 kimliklerini, V3 ile Mast/Spar dizilerinin bayt eşliğini doğruladım. Seçimde yalnız bu eski kayıtlara baktım. İki [önceki merkez](BRAKEPROBE33.md), ağ başına en yüksek olay renk adımı ve V3’e göre en yüksek hareket enerjisi kaybı alındı. Ek olarak base için temiz eşte renk adımı da bir kodu aşan, alt için temiz eşte aşmayan en yüksek olay renk adımı seçildi. Son merkez iki ağda da Spar renk adımı bir kodu aşmayan ilk uygun örnek. Eşitlikte dünya y, x sırası geçerli. Bütün örnekler olayda 3. karede açılıyor. Bu seçim bir sıklık tahmini sunmaz.

## Ölçüm yolu

Tek program Keel38. İki yazılımsal Vulkan ağı sıra ile örtücülü ve temiz diziyi 28’er kare yürütür. 112 karenin 2–6. yerel karelerindeki değerler okunur. Dünya adresi 2. karede olay kolunda hâlâ örtülü. Olaydaki açık yaş 3. kareden itibaren birden başlar. Temiz eşte bu yaş yalnız karşılaştırma hizasıdır.

- [Betik](brakeprobe40.py) 36a koşucusunun ve özgün Keel38 kaynağının geçici kopyasını hazırlar. 36 ayrı ekran adresinin her birinde 135 FP32 sayı, puanlanan 16.890 merkeze değmeyen `Answer` görüntüsünün 8–25. satırlarında dört RGB8 bayt grubu olarak saklanır. Ekran adresi dünya x eksi kameradır. C++ dünya hizasından sonra iz şeridini okurken bu kaymayı geri alır.
- `now_at` geçerli katkının yarı duyarlıklı kopyası, `trust` aynı kaydın alfası. `own_at` bu yuvanın taşınmış önceki katkısı. `age` onun alfa değeri ve `g_here` ile aynı. `seen_at` görüntü rengini, `stored` karşı yuvanın taşınmış katkısını verir. Bunlar ekranda gösterilen son katkılar değildir. `g_into` yalnız yuva 1’de tanımlı. `input` iki yuvanın da gerçek ağ girdisi, `fresh` ağ çıktısı eksi bu girdi. `g_moves` ham vektör, `move_pixels` ölçekli vektör.
- `g_late` merkez ve dört komşunun yaş işaretinin ortalaması. `g_new_before` gösterime girişteki işaret, `g_new` duvar çizgisi denetiminden sonraki değer. Ayrı bir `g_gap` veya `epoch` yazmacı yok. Gerçek boşluk `v4_gap`. `v4_valid` merkez güveni en az 0,999 ve yerel kullanılabilirlik 0,998’den büyükse doğru. `g_used` çevrenin ağırlıklı kullanımını gösterir, geçerli geçmişte bir. `v4_change = −1` bilinmeyen değişimdir.
- `g_first/g_both` merkez çiftinin duvar öncesi geçiş sonuçları. `goT` açıksa ayrı taşıma yolu çalışır. Duvar yolunda `mix_own/mix_other` son karışımdan hemen önceki katkılar, `wall_own/wall_its` hedefler, `t = g_new × one` ağırlıktır. `shown0/1` son katkılar, `wallP/Q` bu işlem ve ardışık ton dönüşümlerinden sonraki ara görüntüler, `first/o` varsa merkez düzeltmesinden sonra son gösterime giden çift, `output` gerçek gösterim değeri. `rgb8` C++ okumasıdır.
- `before_output` yalnız tanı şeridinde aynı görevde `v4_picture(x,g_first,g_both)` çağrısıdır. `before_3` veya `before_4` yalnız belirtilen karede iki kolu da bu gösterime alıp diğer kareyi korur. Geçmiş değişmez. Kapanan yola göre taşıma veya duvar ve varsa merkez düzeltmesi birlikte ayrılır. Bu hesap karışımın yalnız son terimini izole etmez.

## Tekrarlama

Özgün `harbor35a`, `harbor36a`, `harbor38a` dizinleri ile `keel38/keel38` kaynak ve SPV’leri `/workspace/scratch` altında bulunmalı. Aşağıdaki çağrı tutulan tanı baytlarını tekrar çözer.

```sh
source /workspace/scratch/env.sh
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES" LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
taskset -c 3 nice -n 8 python3 -B brakeprobe40.py --reuse /workspace/scratch/brakeprobe40/tmpmdmk4ghh
taskset -c 3 nice -n 8 python3 -B -m unittest -v test_brakeprobe40
```

Yeni tanı kopyası için `--reuse` yerine `--out` ile daha önce bulunmayan bir çıktı dosyası verilir. Yeniden derlemede ikili ve günlük kimlikleri değişebilir. [Kaydın](evidence/brakeprobe40.json) 38a içerik eşliği koşulu korunur. Bu çalışma yerel yazılımsal görüntü kalitesi tanısıdır. Fiziksel GPU süresi, oyun uyumluluğu veya yayın kararı vermez.
