# 21. seri öncesi · İlk açık karede iki katkı

**Koyu aydınlanmada ikinci katkının enerjisi küçüldü.** `n=g_new>0` ve `b=gap=0` iken diğer katkının toplam enerji içindeki payı düz duvarda medyan %48–51, aydınlanmada %7–11. Her iki düz duvar hızında ve aydınlanmada iki katkının renk iç çarpımı hiç negatif olmadı. Doku, ağ ve faz değiştiğinde enerji paylarının dağılımları örtüşüyor.

Bu [yerel denetimde](evidence/onsettrace.json) 3,00 gücündeki temiz Cedar üzerinden iki vekil ağda 960 yazılımsal Vulkan karesi çalıştırıldı. Aygıt llvmpipe, LLVM 20.1.2, Mesa 25.2.8. [Önceki Larch kaydındaki](FRESHTRACE.md) koyu dokulu duvar ve koyu aydınlanma ortak koşullarına [Freshgate’in](freshgate.py) iki hızdaki düz duvarı eklendi. Fiziksel GPU süresi, oyun kalitesi, yeni aday veya eğitim sonucu yok.

## İlk açık kare

Cedar’ın `v4_picture` işlevine giren P ve Q kırpıldıktan sonra, f güncel fazın katkısı, r diğer fazın `otherH` katkısıdır. Faz 0’da f=P−X ve r=Q−P, faz 1’de yer değiştirirler. Buradaki katkılar gösterim yolundaki mevcut iki tahmindir. Güven veya ham ağ çıkışı olarak yorumlanamazlar.

* Ortak parlaklık hatası `|ort(r−f)|`. Bu hesap üç kanalın eşit ağırlıklı ortalamasını kullanır.
* O(z)=(R−G,B−G). Renk hatası `max|O(r−f)|`. Enerji `E=‖f‖²+‖r‖²`. Pay `‖r‖²/E`, E sıfırken sıfır.
* Eşe göre renk bozulması `max|O((f+r)−(f₀+r₀))|`. ₀ aynı ağda, karede ve konumda olaysız eşi belirtir. Bu ölçüm son RGB çıkışındaki hatayı vermez.

Her satır medyanı, son sütun medyan / 95. yüzdeliği verir. Enerji kod², pay birimsiz, diğerleri kod cinsinden. Satırlar olay başına ilk tam açık karede yalnız `n>0,b=0` merkezlerini içerir. Hepsinde geçmiş geçersizdi.

| Ağ ve olay | Merkez | Parlaklık | Renk | RMS f | RMS r | Enerji | Pay | Eşe göre renk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| base düz 30 | 11.172 | 0,521 | 1,844 | 2,924 | 2,913 | 52,45 | 0,497 | 0,078 / 0,250 |
| base düz 60 | 4.746 | 0,510 | 1,750 | 2,905 | 2,823 | 47,94 | 0,482 | 0,094 / 0,328 |
| base dokulu 30 | 11.172 | 0,630 | 2,438 | 4,425 | 4,416 | 118,73 | 0,472 | 0,719 / 2,125 |
| base ışık | 36.082 | 1,531 | 4,906 | 4,690 | 1,673 | 74,66 | 0,112 | 2,453 / 3,891 |
| alt düz 30 | 11.172 | 1,505 | 5,234 | 4,587 | 4,460 | 138,50 | 0,509 | 0,234 / 1,125 |
| alt düz 60 | 4.746 | 1,458 | 5,047 | 4,436 | 4,331 | 123,72 | 0,491 | 0,219 / 0,813 |
| alt dokulu 30 | 11.172 | 1,359 | 4,328 | 4,833 | 4,563 | 143,03 | 0,497 | 1,188 / 4,297 |
| alt ışık | 36.082 | 2,417 | 8,844 | 6,082 | 1,524 | 118,20 | 0,066 | 3,484 / 5,328 |

Aydınlanmada iki ağda da seçilen 36.082 merkezin hiçbirinde r, f’ten güçlü değildi. Ancak aydınlanma ilk karede yalnız faz 0’da ölçüldü. Düz duvarda iki fazın her biri merkezlerin yarısını kapsadı. Ayrıca ışığın toplam 77.044 merkezinin 40.962’si ilk karede sıfırdan büyük boşluk nedeniyle tablonun dışında kaldı.

## Aynı işaretlerle ne kadar ayrılıyor?

Dar karşılaştırma `same` içinde faz 0, n=1, b=0, geçersiz geçmiş ve merkez Trust=0 birlikte aranır. Ağ başına ışıkta 3.880, düz 30’da 5.581, düz 60’ta 2.358 ve dokulu 30’da 5.558 merkez kaldı. Örneğin bu dar grupta düz 30 / ışık için pay medyanları base’de 0,347 / 0,142, alt ağda 0,221 / 0,069.

Örtüşme katsayısı iki normalize histogramın her kutusundaki küçük olasılıkların toplamıdır. Sıfır ortak kutu bulunmadığını, bir dağılımların aynı olduğunu gösterir. Aşağıda her duvar aynı grubun ışığıyla karşılaştırılıyor. Pay kutuları 0,05 genişlikte. Diğer sınırlar ve ham adetler kayıtta.

| Dar grup | Parlaklık | Renk | Pay |
|---|---:|---:|---:|
| base düz 30 | 0,087 | 0,000 | 0,000 |
| alt düz 30 | 0,016 | 0,000 | 0,227 |
| İki ağ düz 30 | 0,306 | 0,366 | 0,159 |
| İki ağ düz 60 | 0,245 | 0,413 | 0,156 |
| İki ağ dokulu 30 | 0,527 | 0,217 | 0,256 |

Tek tek ağlarda düz duvar ile ışığın renk hatası ayrışsa da ağlar birlikte ele alındığında ortak kutular var. Ortak histogramların sonucu seçilen kutulara ve örnek yoğunluğuna bağlı. Özellikle beş boyutlu histogramda seyrek hücreler örtüşmeyi küçültebilir. Buradan evrensel bir eşik veya görsel kazanım çıkarılamaz.

## Kayıt ve tekrar

[Ana düzenek](onsettrace_capture.py) ve [düz duvar eki](onsettrace_flat.py) geçici klasörde çalışır. Dört vaka × iki ağ × olay ve eş × temiz kontrol ve dört sayısal kopya × 12 kare. V3 ikilileri geçici klasöre kopyalanır. Sadece geçici Cedar gösterim dönüşü sayısal okuma için değiştirilir. Aynı koşulun dört ayrı çalışmasında f ve r’nin alt ve üst baytları alınır. Ölçüm sayfa başına ayrı yürütüldüğünden aynı girdinin tekrarlanabilirliğine dayanır. Temiz kontrolle ağ girdileri, olay maskeleri, çekirdekler, sürüm, sıfırlama ve tanı kopyalarında 256 değerlik renk aktarımı denetlenir.

Her bileşen ±255 kod aralığında 1/64 adımla en yakın çifte yuvarlanır. Gerçek sayılarda bileşen başına en fazla 1/128 kod, iki katkı farkının renk ölçüsünde 1/32, olaysız eşle farkta 1/16 kod çözünürlük hatası oluşabilir. İşaretler doğrudan FP32 koşullarından kaydedildi. Denetlenen ortak iki vakada iki ağın olay ve eşlerinde altı kare boyunca boşluk sıfırken n=0, n>0 ve n=1 için geçerli/geçersiz adetleri, Trust sıfır alt sayımları ve merkez sayıları önceki kayıtla eşleşti. Düz duvar eski kayıtta bulunmuyor.

[Okuyucu](onsettrace.py) ilk kare için `first`, `slot0`, `unit` (n=1), `empty` (Trust=0) ve `same` kesitlerini ayrı tutar. `metrics` ortalama, uçlar, 5/25/50/75/95 yüzdelikleri ve histogram içerir. `counts` iç çarpım işaretleri ile olay sayımlarını verir. `overlap` ağları ayrı, `pooled` her olayın iki ağdaki kayıtlarını birleştirerek karşılaştırır. [Test](test_onsettrace.py) depodaki kayıtla tek başına çalışabilir. Tam tekrar için [yerel Vulkan ortamında](LAVASTUDY.md) Odak dizininden çalıştırın.

```bash
source /workspace/scratch/env.sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
export TMPDIR=/workspace/scratch/onsettrace
mkdir -p "$TMPDIR"
taskset -c 3 python3 -B onsettrace_capture.py /workspace/scratch/v3 \
    /workspace/scratch/init20/cedar_clean.comp | tee "$TMPDIR/primary.log"
first=$(head -1 "$TMPDIR/primary.log")
taskset -c 3 python3 -B onsettrace_flat.py "$first" | tee "$TMPDIR/flat.log"
second=$(head -1 "$TMPDIR/flat.log")
taskset -c 3 python3 -B onsettrace.py "$first" "$second"
taskset -c 3 python3 -B test_onsettrace.py
```
