# Açılan tel ve renkli yama · Echo 3,00

**İlk açık karedeki kayıp, telde eksik kalan karşı geçişten kaynaklanıyor.** (125,118) ve (136,113) için ağın o anda ölçtüğü katkı olaysız eşle aynı. İlk noktada duvar hesabından önce karşı katkının hatası 8,92 kodken işlemden sonra 24,16 kod. Merkez düzeltmesinden sonra yaklaşık 23,75 kodluk açık kalıyor. İkinci noktada karşı katkı en baştan yetersiz. (194,102) için o anda ölçülen yuvanın girdisi de olaysız eşten farklı.

[Betik](wireprobe26.py) · [Kayıt](evidence/wireprobe26.json) · [Sınamalar](test_wireprobe26.py) · [Önceki kırmızı taşma tanısı](PROBE26.md)

## Hangi katkı yetersiz?

P ilk, Q ikinci geçişin sonundaki renk. Renkler 255 ile ölçeklendi. Hata, aynı merkezde olaysız eşin ilgili değerine göre üç mutlak kanal farkının toplamı. Tabloda yalnız son RGB8 sütunu saklama sonrası. Diğer sütunlarda ara değerler yuvarlamadan karşılaştırıldı.

|Tel merkezi|Kare / yuva|Ölçülen katkı hatası|Karşı katkı, başlangıç → duvar sonrası|Q hatası, düzeltme öncesi → sonrası|Olaylı RGB8|
|---|---|---:|---:|---:|---|
|(125,118)|4 / 0|0|8,92 → 24,16|24,16 → 23,75|136, 125, 102|
|(136,113)|4 / 0|0|24,25 → 24,24|24,24 → 24,25|137, 125, 101|
|(194,102)|5 / 1|4,54|7,70 → 19,66|24,15 → 23,61|135, 124, 104|

Üç noktada da olaysız RGB8 (150,135,109). İlk açık yaş 1, başlangıç kareleri sırasıyla 4, 4 ve 5. Gösterim aşamasında her üçü için goT kapalı, v4_gap sıfır, v4_valid kapalı, merkez güveni sıfır ve g_new bir.

- **(125,118)** için eksik kısım ağırlığı unknown yaklaşık 0,99979. g_shown1 katkısı (16,37, 11,00, −4,41) değerinden (8,66, 4,95, −5,90) değerine geriliyor. Olaysız eşteki katkı (20,67, 13,57, −2,37). wall.its, (20,49, 13,46, −2,35) ile çok daha yakınken son karışım ağırlığı g_new × wall.one yalnız 0,0000012. Ölçülen yuvadaki değişim yaklaşık sıfır. Diğer yuvadaki değişim büyük olunca wR yaklaşık 0,030 oluyor ve düzeltme kırmızıyı yalnız 0,21 kod artırıyor.
- **(136,113)** için iki katkının başlangıçtan duvara değişimi çok küçük. Merkez onarımı başlangıçla farklardan beslendiği için wR yaklaşık bir olsa da eksik katkı geri gelmiyor. wall.its ile olaysız eş arasındaki hata 0,052 kod.
- **(194,102)** için ikinci yuva g_into değeri (98,05, 95,00, 97,06). Olaysız eşte (116,79, 110,82, 103,53). Bu kez hem gözlenen artım hem de tahmin edilen ilk geçiş farklı. wall.its hatası 0,032 kod. İkinci açık yaşta ilk geçiş tekrar ölçülüyor ve RGB8 farkı (−3, −1, −2) kalıyor.

## Merkez için hangi bilgi faydalı olabilir?

On bir tel merkezinin ilk yaşında wall.own ve wall.its değerlerinin aynı yuvadaki temiz katkıya göre hataları sırasıyla en çok 0,319 ve 0,315 kod. Düşük wall.one bu bilginin etkisini azaltıyor. Özellikle ilk iki hedefte g_fresh zaten doğru olmasına karşın karşı pay kayboluyor. Yalnız işlenmiş ve başlangıçtaki katkıların farkı, iki tahminin de eksik olduğu durumu ayıramıyor.

Bir tanı olarak mevcut iki duvar katkısının kırpılmış toplamı Q* = clip(x + wall.own + wall.its, 0, 1) ile kontrolün Q değerini karşılaştırdık. Bu ara hesapta stil, son gösterim ve RGB8 saklama yok. Yeni bir aday çalıştırılmadı.

|Sahne ve açık yaş|Merkez|Düzeltme öncesi Q hatası|Düzeltme sonrası Q hatası|Q* hatası|Düzeltme hatayı artırdı|Q* daha yakın|
|---|---:|---:|---:|---:|---:|---:|
|Tel 1|11|15,805|18,578|0,113|9|11|
|Tel 2|11|1,940|2,818|20,186|9|6|
|Yama 1|25|7,243|6,914|30,221|20|0|
|Yama 2|25|9,664|10,036|27,418|22|0|

İlk yaşta telde wall.pf 0,809–0,946, yamada 0,000105–0,000121. Ölçülen merkez katkısıyla wall.own arasındaki mutlak RGB toplamı telde 0,049–5,017 kod, yamada 14,63–30,99 kod. Telde ikinci yaşta wall.pf hâlâ yüksekken g_used en az 0,99995’e çıkıyor. Bunlar ölçülen merkeze uyum, wall.pf ve eksik karşı katkı desteğini birlikte incelemeyi gerekçelendiriyor. Tek başına duvar çiftine güvenmek ikinci yaşta ve renkli yamada yeni kayıp getirebilir. Aralıklar seçili örneklere ait. Yeni eşik veya kabul ölçütü türetilmedi.

## En kötü 5×5 alan

alt/cool_near/clear içinde (244,81) merkezli yamanın tamamı ilk karede açılıyor. İlk iki açık yaşın işaretli RGB8 eş farkı değişiminin kareler toplamı V3’te 872, Echo’da 1.751. Fark 879. Merkez +20, (245,83) +126, (243,83) +96, (243,80) ve (245,80) ayrı ayrı +52. 25 merkezin tamamında her iki yaşta goT kapalı.

(245,83) ilk yaşta ikinci yuvanın g_into girdisinin kırmızısı 47,94 kod, temiz eşte 29,29 kod. Ölçülen katkının kırmızısı −28,12, temiz eşte −16,23. Merkez onarımı Q hatasını 9,75’ten 6,57’ye düşürüyor. Ancak olaylı çıkış (11,37,25) iken sonraki karede (1,38,32) oluyor. Eş (8,33,28) olarak kalıyor. Tek karede Q’nun düzelmesi iki kare arasındaki sıçramayı tek başına açıklamıyor.

## Ölçüm ve tekrar

Açılmış geliştirme kayıtlarından base/warm_near/offset için üç hedefe ek olarak açık tel renkli merkezlerden ilk yaşta Echo’nun V3’e göre mutlak iz artışı en yüksek sekiz merkez seçildi. Eşitlikte kayıt sırası korundu. alt/cool_near/clear için 5×5 alanın tamamı seçildi. V3 yalnız geçmiş ölçü karşılaştırmasında kullanıldı. Eş ve sonuç bilgisi shader kararına verilmedi.

İki ağ, iki eş, özgün ve izlemeli Echo, 12 kare. Toplam 96 kare. 384×216 kamera, hareket, örtücüler, ağırlıklar ve güç değişmedi. İki koşulda da özgün Echo ve izleme kopyası önceki [yakalamanın](evidence/blind26_capture.json) 8.486 merkez × iki eş × altı yaş × üç kanalıyla birebir eşleşti. Toplam 610.992 özgün bayt. İzleme şeridi y=8…19 aralığında. Her merkezi temsil eden 90 float32 sözcüğü 120 RGB pikselinde tutuldu. Her 4 RGB piksel üç sözcüğün düşükten yükseğe baytlarını taşır. Seçilen merkezlerin ilk iki açık yaşı ve eşleri arşivlendi.

Kaynakta g_valid adında ayrı bir bayrak yok. joined içindeki usable değeri v4_valid adıyla saklanıyor. confidence merkezdeki now_at güveni. g_into yalnız ikinci yuvada okunuyor. Başlangıç g_shown0/1, duvar sonrası shown0/1 ve wallP/wallQ, merkez onarımı sonrası first/o, son gösterim output alanlarında. g_both bazı noktalarda sınır dışına taşabildiğinden düzeltme formülünde kaynak ile aynı kırpma uygulanıyor.

~~~sh
source /workspace/scratch/env.sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 3 python3 -B wireprobe26.py
taskset -c 3 python3 -B -m unittest -v test_wireprobe26
~~~

Komutlar odak dizininde, llvmpipe LLVM 20.1.2 ile çalışır. Betik varsayılan olarak /workspace/scratch/fix26/echo ve /workspace/scratch/blind26a kullanır. --reuse ile önceki tanı dizini denetlenebilir. --out yalnız yeni bir kayıt oluşturabilir. Gözlemler seçili kayıpların nasıl oluştuğunu gösterir. Donanım hızı ve tüm sahnelerde iyileşme çıkarımı yapılamaz.
