# Mochizuki sahnelerinde hareketle taşınan katkı

[scene_score.py](scene_score.py) her S0 veya S1 koşusundaki üç onluk diziyi ayrı ele alır. V3 aynı girdideki kullanım kontrolüdür. Bu ölçüm, ağın eklediği katkının kareler arasında ne kadar değiştiğini ve bu değişime ne kadar doku değişiminin eşlik ettiğini gösterir. Aynı görünen yüzey, doğru renk, algılanabilir iz, performans veya sürüm kararı çıkarılamaz. Bir efektin kapanması da zaman farkını sıfırlayabilir.

## Çalıştırma

[Sahne hazırlığındaki](SCENES.md) özel Python ortamını kullanın. Tek bir kümenin, aynı ağırlığın ve aynı ayarın çıktılarını karşılaştırın. Yöntem adı ve SHA-256 kayıtlı olsa da ham RGBA dosyasından ağ veya shader kimliği belirlenemez. Bunların [koşucu kaydıyla](SCENE-HOST.md) ayrıca eşlenmesi gerekir.

```bash
D=/workspace/scratch/mochi40/scenes
P="$D/.venv/bin/python"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 0 "$P" -B -m unittest -v test_scene_score.py
taskset -c 0 "$P" -B scene_score.py S0 "$D/output/S0.npz" \
  --method V3 a.rgba --method spar b.rgba --out out.json
```

Her ham çıktı başlıksız 29.491.200 bayt, C sırasında `[3,10,384,640,4]` RGBA8 ve bütünüyle opak olmalıdır. En az V3 ve bir karşılaştırma beklenir. Aynı dosyaya iki ad, yinelenen yöntem, farklı küme, bozuk alfa ve uzunluk reddedilir. Var olan sonuç üzerine yazılmaz. [Girdi kaydının](evidence/inputs40.json) kimliği, NPZ özeti, sahne adları, RGB ve hareket baytları [arşivle](reference/sinav/karma.json) denetlenir. Yöntemlerin içerik özetleri de kaydedilir.

## Konumlar ve zaman

Her dizinin 0, 1 ve 2. kareleri ısınmadır. Yerel 3–9 kareleri ölçülür. İlk fark 2’den 3’e gider. Bir kümede 21 ölçüm karesi ve 5.160.960 piksel-kare vardır. Dizi sınırlarında hiçbir adım kurulmaz.

* `W` önceki kareyi güncel pikselin `(x+dx,y+dy)` adresinden çift doğrusal örnekler. FP16 vektörler dönüştürülüp hesaplar float64 yapılır. Ekran sınırı üzerindeki adres kabul edilir. Dışarıdaki adresler `outside` sayılır ve taşınmış ölçümlere girmez.
* `X` giriş, `Y` ilgili yöntem çıktısı, `D=Y−X` katkıdır. Temel adım `A=D[t]−W(D[t−1])`. Böylece `Y[t]−W(Y[t−1])` içindeki girdi hareketi `X[t]−W(X[t−1])` çıkarılır. Çıkarma öncesi işaretli dönüşüm yapılır, sonuç kodlara yuvarlanmaz.
* `quiet` geçerli adreste girişin taşınmış kareden ortalama mutlak RGB farkının en çok 10 kod olduğu bölgedir. `changed` diğer geçerli adresleri içerir. Bu ayrım, örtü açılması veya güvenilir vektör garantisi vermez. Çıktılar bu maskelere etki etmez. İki maskenin kare sırasındaki birleşik SHA-256 değeri yöntemler arasında doğrulanır.

## Kayıt alanları

`methods[ad].all` bütün küme için, `methods[ad].scenes[sahne]` dizi için aynı alanları taşır. İkincide ayrıca `frames` vardır. `sums` ham toplamları ve sayıları, `means` ortak paydada örnek başına ortalamaları verir. Geçerli örnek yoksa sonuç `null` olur.

| Alan | Yorum |
|---|---|
| `rgb_tv`, `rgb_rms` | A’nın mutlak bileşen ortalaması ve kare ortalamasının kökü. `sums.rgb_sq` kare toplamıdır. |
| `colour_tv`, `colour_rms` | Aynı ölçüler A’nın R−G, B−G bileşenlerinde. Ortak nötr kayma bu ölçüye girmez. |
| `quiet_*`, `changed_*` | İki giriş sınıfının ayrı RMS değerleri. |
| `screen_tv`, `input_screen_tv`, `unwarped_tv` | Tam ekranda aynı pikselde art arda Y, X ve D farkı. |
| `rgb_motion_tv`, `input_motion_tv` | Geçerli konumlarda taşınan Y ve X farkı. |
| `effect_rms` | Tam karede D’nin etkinliği. |
| `rgb_loss`, `rgb_gain`, `colour_loss`, `colour_gain` | Her konumda aday ve V3 adımlarının kare normları farkının pozitif ve negatif büyüklükleri. Toplam kayıp eksi kazanç, toplam enerjilerin farkına eşit olmalıdır. |
| `peaks`, `worst_frame` | En yüksek piksel kare normu ve varsa pozitif enerji artışı, ayrıca kare başına en yüksek RMS ve TV. Sıfır tabanlı yerel kare ve ekran koordinatları kullanılır. Eşitlikte ilk konum tutulur. |

Sıçramalar piksel başına en büyük mutlak bileşenle sayılır. `rgb_new` ve `colour_new` aynı adreste V3’ün ilgili A bileşenleri tamamen sıfırken bir kodu aşan yeni adımdır. `*_v3_stable` paydadır. `*_added` V3 en çok bir kodken adayın bir kodu aşmasını, `*_removed` tersini sayar. `output_` öneki A yerine hareketle taşınan Y adımını, `screen_` ise tam ekrandaki taşınmamış Y adımını gösterir. Bu sayılar alt kümeler içerdiğinden toplanmaz.

Doku için bütün yatay ve düşey komşu çiftlerindeki işaretli RGB farkları kullanılır. `source_gradient_rms` ve `output_gradient_rms` bileşen başına gradyan büyüklüğüdür. `weaker_than_v3` ve `stronger_than_v3` çiftlerin kare normlarını karşılaştırır. Girişteki sıfır olmayan farkın yok oluşu `lost`, girişle çıkış farklarının iç çarpımının negatif olması `reversed` olarak sayılır. `added_` karşılıkları V3’te olmayan olayları ayırır.

## Lab farkının sınırı

[iz_sinav.py](reference/iz-olcumu/iz_sinav.py) olaysız eş, derinlik ve bağımsız referanslarla çalışır. Bu girdiler burada bulunmaz. S0 ve S1 birbirinin olaysız eşi olarak kullanılamaz. Buraya yalnız 3×3 bulanıklaştırma, RGB’den Lab’a dönüşüm, Öklid uzaklığı ve iki özet işlemi alınmıştır. Güncel Y, `X[t]+W(D[t−1])` tahminiyle karşılaştırılır. İki görüntü de 0–255 aralığına kesilir. Yalnız bütün 3×3 komşuluğu geçerli merkezler kullanılır. `lab_fraction` uzaklığın en az 2,3 olduğu oran, `lab_excess` ise `max(uzaklık−1,0)` ortalamasıdır. Bunlar hareketle taşınmış sabit katkı varsayımından sapmayı ölçer.

## Denetim

13 birim testi geçti. Bunlar arasında bozuk girdi ve akışlar, sınır örneklemesi, hareketin işareti, sıfır destek, bir kod eşiği, nötr değişim, doku yönü ve geçmişin dizi sınırında kesilmesi bulunur. Ayrıca iki tam boy NPZ ile yapay RGBA akışları üzerinden komut satırı sınandı. Çıktı girdiye eşitken her iki kümede de RGB ve renk artıklarının TV ve RMS değerleri sıfır çıktı. Tek çekirdekli sürecin en yüksek yerleşik belleği 263.388 KiB oldu. Bu kontrollerde model çalıştırılmadı.

## İki bağımsız koşuyla kayıt

[scene_series.py](scene_series.py) aynı sahne dizisini, modeli, gücü ve gösterim ikilisini iki ayrı süreçte okur. `--execute` yalnız hiç açılmamış klasörleri başlatır. İçerik yarımsa tekrar yazmaz. Doğrulanmış V3 kaydı aday bulunmadığında da saklanır. Örnekteki ilk komut 2,00 V3 içindir. İkinci komut hem V3 hem Aralık için tam eşleşme gerektirir. İlk üç kareler klasik hareket hesabına katılmaz. Sıfırlama ve sonraki adımları tüm kayıtlarda denetliyoruz.

```bash
P="$lab/scenes/.venv/bin/python"
"$P" -B scene_series.py "$lab" small 2 S0
"$P" -B scene_series.py "$lab" small 2 S0 aralik
```

`switch` deneyi 1,00 / 2,00 / 3,00 sabit kayıtları ister. Her karenin o anki güçteki sabit karşılığından farkını raporlar. Bu fark geçmiş yoluna duyarlılığı içerir. Düşük fark yeterli görüntü kalitesi veya temiz üretilmiş kareler anlamına gelmez. Güç kısıtlı shader'lar canlı geçiş olarak çalıştırılamaz.
