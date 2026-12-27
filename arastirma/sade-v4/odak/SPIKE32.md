# Pinion · İlk açılmada iki kırmızı taşıması

**Hata 5. karede yuva 1’in eksik ilk katkısının tahmininde başlıyor.** Ağın güncel kırmızı artımı yalnızca +0,804 kod. Karanlık bir ara girişte ölçülen bu artım, daha açık merkez için +8,592 koda taşınıyor. Aynı katsayı ikinci geçişte +12,024 kod üretiyor. Kırmızı gösterim 41. Temiz eşte karşılık 4. Bir sonraki karede yuva 0 ilk katkıyı doğrudan ölçüyor ve gösterim 3’e iniyor.

Önceden açılmış `alt/cool_near/offset`, güç 3,00, dünya (200,117), kayıt sırası 4484. Fiziksel kayma (+7,+5) çıkarılınca [Echo’nun (193,112) örneği](PROBE26.md) ile aynı konum. Bu kez katsayı 1’den küçük ve doygunluk yok. Yüksek artım, katsayı tek başına olağan görünürken de oluşuyor. İnceleme kayıt sonrasında seçilmiş bir tepeye ait.

## Özgün RGB8

İlk iki açık yaşın örtücülü RGB değerlerinden her yöntemin kendi temiz eşini çıkardım. Enerji iki artık arasındaki üç kanal farkının kareleri toplamı.

|Kayıt|Olay, kare 5 → 6|Temiz, iki kare|Artık adımı|Enerji|
|---|---|---|---|---:|
|V3|14,20,22 → 9,18,21|4,19,21|−5,−2,−1|30|
|Pinion, Shuttle, Spindle|41,18,22 → 3,18,21|4,18,21|−38,0,−1|1.445|
|Capstan|21,17,22 → 3,18,21|4,18,21|−18,1,−1|326|

Pinion artıkları (37,0,1) ve (−1,0,0). Açılmış `jitter_offset` eşinde aynı merkezde Pinion, Shuttle, Spindle ve Capstan’ın bu değerleri aynı. V3 enerjisi 33. Yalnız `offset` için Pinion’ın iç değerlerini yeniden ölçtüm. Diğer yöntemler ve titreşim koşulu için yalnız kayıtlı RGB8 karşılaştırması var.

## İki geçişin izi

İlk yaşta geçmiş geçersiz, `v4_gap=0`, `g_new=1`, `flatR26=goT=1`. Yuva 1’de güven 0,434814 ve `trustT` kapalı. Aynı merkez renginde komşu bulunuyor. Komşunun gözlemle en büyük farkı 6,171 kod, kabul sınırı 0,5. Komşu reddediliyor, `paired28` ve merkez düzeltmesi de kapalı. Böylece iki taşıma da merkezden alınan tek katkıyı kullanıyor. Temiz eşin iki karesinde `goT=0`.

|Kırmızı bileşen, RGB8 kod birimi|Olay 5|Temiz 5|Olay 6|Temiz 6|
|---|---:|---:|---:|---:|
|Merkez X|18,988|18,988|18,988|18,988|
|Ağa giriş I|1,653|9,564|18,988|18,988|
|Taze katkı F|+0,804|−4,148|−9,424|−9,424|
|Taşıma öncesi gösterim hesabı|14,806|4,073|8,462|4,073|
|İlk ara görüntü|27,580|9,564|9,564|9,564|
|İkinci ara görüntü|39,603|5,416|4,627|5,416|
|Gösterim, yuvarlama öncesi|40,848|4,073|3,425|4,073|

Birim aralığındaki değerlerle `v(z)=z(1−z)+1/255²`. İlk yaşta `v(I)=0,00645454`, `G=F/v(I)=0,488765`. İlk taşıma `G·v(X)`, ikincisi `G·v(first)`. Ölçülen |F| hiçbir kanalda kendi paydasını aşmıyor. Kırmızı I tam uçta değil ve 0,5 koddan da uzak. Hem Pinion hem Spindle taşımasına izin veren koşullar sağlanıyor. Aynı izdeki giriş ve hedef üzerinde Capstan’ın belirsizlik denetimi kırmızı ölçeklemeyi iki aşamada da reddediyor. Bu son hesap Pinion’ın gerçek ilk ara görüntüsünü sabit tutuyor. Capstan’ın kendi iç yolu ölçülmedi.

## Tek karede karşı hesap

Sadece `goT && slot==1 && flat && !trust && !paired && !accepted` dalında kırmızı taşımanın yerine F koydum. İlk geçiş değiştirilirse ikinci geçişin hedefi yeni ilk görüntüden hesaplanıyor. Hesaplar gösterimden geçmişe yazılmıyor. 6. karenin iki özgün değeri de sabit.

|5. karede F kullanılan taşıma|Olay RGB8|Enerji|
|---|---|---:|
|Hiçbiri|41,18,22|1.445|
|İlk|27,18,23|580|
|İkinci|31,17,22|786|
|İkisi|21,17,22|326|

İki taşıma da büyümeye katkıda bulunuyor. İkisini kaldırmak dahi temiz eşe ulaştırmıyor. İlk yaşta I ve F zaten temiz eşten farklı. Kanıttaki `v4_twice` her kanalda ve iki akışta da F kullanır. Temiz kırmızıyı 4’ten 11’e çıkarır, bu nedenle 123 enerjisi eş sabit tutulan bir iyileşme sayılamaz.

**Sınanabilir ipucu.** İlk katkının eldeki yaklaşık yönü `I−X` ile gözlenen F ters işaretli. Bu merkezde −17,335 ve +0,804 kod. Beşinci karede açılan en büyük 33 Pinion adımından altısı yukarıdaki dalda. Bunların dördünde kırmızı için `(I−X)·F<0`. İki ölçekte de F kullanmanın enerji değişimleri sırasıyla −1.119, 0, −1, 0. Diğer iki olayda 0 ve +146. Özellikle (164,121) noktasında aynı yönlü katkıyı kısıtlamak enerjiyi 51’den 197’ye çıkarıyor. Ters yön ile ölçek büyümesini birlikte incelemek için gerekçe var. Küçük ve sonuçtan seçilmiş bu örneklem yeni bir karar kuralını doğrulamaz.

## İz ve tekrar

`rb31a` ve `rb28a` ilk kayıtları, alt ağ dosyaları, koşul dilimleri, adresler, sahne girdileri, host ve Pinion dosyaları SHA-256 ile doğrulanır. Özgün ve iz eklenmiş Pinion ayrı ayrı çalışır. llvmpipe LLVM 20.1.2 üzerinde 2 sürüm × 2 akış × 12 kare. Ara değerler `floatBitsToUint` ile ölçüm alanı dışında 8–29. satırlara yazılır. Her sürümün 8.486 merkez × 6 yaş × 2 akış × 3 kanallık 305.496 baytı özgün kayıtla aynı. Koşul SHA-256 değeri `e009c9aef2148066402435ebfc5c870deffa91b866fb654266d16e0b1f78ad7a`. Bu eşlik kayıtlı adresleri kapsıyor.

`odak` dizininden, mevcut ham çekimler ve geçici iz saklıysa Vulkan açmadan yeniden denetim

```sh
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_spike32.py
taskset -c 4 python3 -B spike32.py --reuse /workspace/scratch/spike32/tmpghkujqcz
```

Aynı ortamda özgün `/workspace/scratch/{rb31a/run,rb28a/run,pinion31/pinion}` dosyalarından yeniden Vulkan çekimi ve mevcut kanıtla eşleştirme

```sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 4 python3 -B spike32.py
```

`--out` yalnız yeni dosya açar. Varsayılan çalışma [kanıt](evidence/spike32.json) içeriğini baştan karşılaştırır.
