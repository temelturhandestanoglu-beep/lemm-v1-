# 42 • V3'e göre görüntü karakteri

[Okuyucu](character.py), [resmî sahne serisi](../scene_series.py) ve [zamansal ölçümlerin](../scene_score.py) yanına sabit karelerdeki farkları ekler. Üç dizi ayrı tutulur. Her birinde sıfır tabanlı kare 3–9 kullanılır. Bütün ölçüler tam 5 × 5 çevresi bulunan aynı 636 × 380 merkezlerdedir. İki koşunun aynı olması gerekir. Tekrarlar örnek sayısını artırmaz.

Aynı gerçek ağ, güç ve sahneyle üretilen V3 karşılaştırma temelidir. V3 bir doğruluk hedefi değildir. Girdi ve görüntüler RGB8 kod uzayında değerlendirilir. Doğal görünüm, algısal doğruluk, NVIDIA eşliği veya gerçek oyun başarısı bu kayıtlardan belirlenemez. Yeni geçme sınırı yoktur.

## Nasıl okunur?

- **Etkinin korunması.** B = V3 − girdi ve A = aday − girdi olsun. `aligned` toplam A·B / toplam B·B, `norm_ratio` iki artımın norm oranıdır. Oran 1'e yakınken yön korunmayabilir. `retreat_fraction` ve `excess_fraction` her merkezde B·B − A·B farkının pozitif ve negatif büyüklüklerini ayrı toplar, V3 enerjisine böler. Böylece yerel kayıplar başka yerdeki artışla gizlenmez. `off_reference_rms`, topluca en iyi tek çarpanı çıkardıktan sonra kalan RGB RMS'dir. `under_half`, `erased`, `opposite` ve `novel` sırasıyla yarı büyüklük altını, tam kaybı, karşı yöne dönmeyi ve V3 etkisizken doğan etkiyi sayar. Paydasız oranlar boş kalır. İlk sıfır denetiminde iki büyük kayan nokta enerjisinin farkı yapay bir kalıntı üretti. Bu yüzden artık enerji hesaplanırken RGB8 iç çarpımlarının determinantı tam sayıyla bulunur ve en son bölünür.
- **Renk.** Girdinin en açık ve en koyu kanalları arasındaki fark 24 kod veya üstündeyse `rich`, en fazla 4 ise `neutral`. RGB'nin griye dik düzlemdeki uzunluğu renklilik göstergesidir. `aligned_delta` girdinin renk doğrultusunda değişimi, `offaxis_delta` buna dik büyüklük farkını verir. `chroma_gain` ve `chroma_drop` karşılıklı kayıpları ayrı tutar. Doygunluk artışı tek başına iyileşme anlamına gelmez.
- **Siyah ve gölge.** Girdi parlaklığı `(2126R+7152G+722B)/10000` için 16 kod altı `black`, 16'dan başlayıp 64'ün altına kadarı `shadow`. `new_black` V3'te en az 1 olan parlaklığın 1'in altına düşmesini, `lifted_black` tersini sayar. `level_delta` parlaklık, `contrast_delta` yerel 5 × 5 standart sapma farkıdır. `contrast_drop` ve `contrast_gain` yerel azalma ile artışı tüm merkez sayısına bölerek ayrı verir.
- **Kenarlar.** Girdide eksen boyunca merkezin iki yanındaki komşular arasından mutlak parlaklık farkı büyük olan eksen seçilir. Eşitlikte yatay eksen alınır. En az 24 kodluk fark `edge` alanını belirler. `span_delta` bu konum ve yöndeki imzalı açıklık farkıdır. `new_reverse` V3'te girişle aynı yönlü kenarın sıfırlanması ya da tersine dönmesidir. `new_extremum` merkezde, iki uç aralığını bir koddan fazla aşan ve hem girdide hem V3'te bulunmayan yeni taşmadır. Bu bir hale tanısı için işarettir.

`all.zones` merkez sayısına göre birleşik sonuçları, `scenes` dizi ve kare ayrımını içerir. Alanlar örtüşebilir. Birim değişimlerde pozitif işaret adayın V3'ten büyük değer ürettiğini belirtir. Sayımlarda aday ve V3 aynıysa bütün yeni olaylar sıfırdır.

## Kullanım

Bu dizinde, sabit güçle ölçülmüş iki özgün V3 kaydını denetlemek için aşağıdaki komutlar yeterlidir.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 0 nice -n 15 python3 -B -m unittest test_character
taskset -c 0 nice -n 15 python3 -B character.py /workspace/scratch/mochi40 small 2 S0 v3 --verify
```

Aralık için önce asıl serinin iki tekrarı ve `evidence/real/small-2-S0-v3-aralik.json` kaydı gerekir. Ölçüm bu koşulları sağlamadan aday görüntülerini okumaz.

```bash
taskset -c 0 nice -n 15 python3 -B character.py /workspace/scratch/mochi40 small 2 S0 aralik --save
taskset -c 0 nice -n 15 python3 -B character.py /workspace/scratch/mochi40 small 2 S0 aralik --verify
```

Sıra ağ, sabit güç, sahne grubu ve yöntemdir. Çok adaylı kayıt için `--evidence` ile yalnız `evidence/real` içindeki dosya adı verilebilir. Program kayıtlı başlatma kimliklerini, ağırlık ve shader özetlerini, günlükleri, sayaçları, girişleri ve iki RGBA8 kopyasını doğrular. Yeni görüntü üretmez. `--save` yalnız yeni yerel dosya açar, `--verify` birebir yeniden hesaplar.
