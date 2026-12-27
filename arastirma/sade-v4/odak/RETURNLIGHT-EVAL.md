# Returnlight · CPU değerlendirme düzeneği

[Değerlendirici](returnlight_eval.py) [sabit sahne girdisini](RETURNLIGHT-SCENE.md) 3,00 düzeyinde kullanmak için hazırlandı. Bu aşamada yalnız [sentetik testler](test_returnlight_eval.py) çalıştırıldı. Gerçek yöntem veya V3 sonucu üretilmedi.

## Bağlantı

Dış modül, `NAMES` dizisi ya da `PLAN` anahtar sırasını ve `apply(t)` ya da `batch(t)` işlevini sağlar. İşlev aynı sırada yöntem adı → (yükseklik, genişlik, 3) biçiminde NumPy dizisi eşlemesi döndürmelidir. Değerler sonlu ve [0, 1] aralığında olmalıdır. Birden fazla modül kullanılabilir. Adlar benzersiz olmalıdır. V3 çıkışını düzenek kendi karşılaştırma sütununa ekler.

`t` sırasıyla X, P, Q, boş alan, faz, karşı geçmiş, kendi geçmişi, güven, yaş ve hareket vektörünü içerir. Yaş 1 − güven olarak alınır. Diziler salt okunurdur. Gösterim aynı girdide aynı sonucu vermelidir. Aynı koşul içinde on girdinin tamamı tekrarlandığında önceki gösterim kullanılabilir. İlk iki puanlanan karede boş alana yapay değer verilerek bu alana bağımsızlık sınanır. Hedef, yüzey kimliği, maske, dönüş zamanı, eş akış veya V3 çıktısı yönteme verilmez.

Modül hazır olduğunda Python içinden `evaluate(apply, names, dependencies)` çağrısı bir sözlük verir. `dependencies` dış kod, plan ve ağırlık dosyalarının yollarını içermelidir. Komut satırında adaptör dosyaları otomatik eklenir. Aşağıdaki son iki satırda dosya adları örnektir. İlk komut aday gerektirmez.

```sh
source /workspace/scratch/env.sh
taskset -c 3 python3 -B test_returnlight_eval.py -v
taskset -c 3 python3 -B returnlight_eval.py --adapter model.py --dependency plan.py weights.json --out evidence/returnlight.json
taskset -c 3 python3 -B returnlight_eval.py --adapter model.py --dependency plan.py weights.json --check evidence/returnlight.json
```

`--check` tüm akışları tekrar hesaplayıp dosyayla birebir karşılaştırır. Sahne özeti ve kaynak dosyaların SHA-256 değerleri ölçümün başında ve sonunda denetlenir.

## Okunacak alanlar

`event` ana kayıttır. `lamp` ve `wall` kendi `cases` ve `peaks` alanlarını taşır. Her akıştaki 32 koşul boyut, hız, ağ vekili, başlangıç fazı ve hareket rehberiyle adlandırılır. İlk sütun V3, geri kalanı modüllerdeki yöntem sırasıdır. `raw` 255 ile ölçeklenir. `fp16_rgb8` için çıktı ve hedef ayrı ayrı FP16’ya, sonra en yakın RGB8 koduna yuvarlanır.

| Alan | Karşılaştırma |
| --- | --- |
| `mae`, `rgb`, `temporal` | Güncel X’e üç kez aynı ağ vekili uygulanarak bulunan hedefe göre ortalama mutlak hata, RMS ve doğru rehberle taşınmış önceki hatadan farkın RMS değeri |
| `rg`, `bg`, `luma` | R−G, B−G ve 0,2126 / 0,7152 / 0,0722 katsayılı parlaklık hataları |
| `detail`, `hue_detail`, `detail_loss`, `detail_gain`, `chroma_loss`, `chroma_gain` | Sağ ve alt iç komşularla kenar farkı, renk farkı, kenar genliği ve merkezdeki kanal açıklığının hedefe göre azalma ve artışı |
| `trail`, `pair_error`, `pair_colour` | Olay veya lamba eksi boş duvar. Doğrudan iz ile iki hedefin farkı çıkarıldıktan sonra kalan RGB ve renk hataları |
| `cause_rgb`, `cause_colour` | Olay eksi lamba. Özellikle `matched5` grubunda hem kapanışta hem bir önceki karede 5×5 ham RGB çevreleri aynıdır. `matched_guide` güncel vektör eşitliğini de ister |
| `cycle_rgb`, `cycle_colour` | Aynı fazdaki son ısınma karesinden gösterim farkı |
| `localref_rgb`, `localref_colour` | Her gidişin hemen öncesindeki yerel referanstan fark. İlkinde karşı faz, ikincide aynı faz |
| `between_rgb`, `between_colour` | İkinci kapanış eksi ilk kapanış ve izleyen üç karenin aynı zaman farkıyla eşleştirilmesi |
| `step_rgb`, `step_colour`, `new_step`, `new_colour` | Hareketsiz karelerde doğrudan çıktı değişimi. `clean` grubunda art arda açık kalan adreste eş farkının değişimi |
| `pixel`, `frame`, `patch`, `*_growth` | En büyük kanal hatası, kare RMS’i, 5×5 iç pencerede işaretli kanal ortalamalarının RMS’i ve aynı konumda V3’e göre en büyük artış |

Sürgü karaktere benzer örtücü rolündedir. `reveal` zemin yeniden göründüğünde, `odd_open0…3` ile `even_open0…3` aynı merkezlerde kapanıştan üç kare sonrasına kadar ölçer. `short` üç, `long` ve `final` sekiz hareketsiz kareyi kapsar. `last` yalnız son karedir. `short_mark`, `long_mark`, `short_flat` ve `long_flat` ince işaretleri ve düz zemini ayırır. Farklı sürelerin saf faz etkisi olarak yorumlanmaması gerekir. İkinci geçişte orta poz bir kare daha kalır.

V3’ün değişimi sıfırken yöntemin en büyük mutlak kanal veya renk farkı bir kodu aşarsa yeni olay sayılır. Yeni alan için V3 izi en fazla iki kodken yöntemin izi ikiyi aşmalıdır. Karşılaştırma payı 10⁻¹⁰ koddur. Sayılar toplanır. Ortalamalar merkezlerde `n`, kenarlarda `edges`, adımlarda `steps`, zamanda `time_n` ile ağırlıklandırılır. RMS birleştirilirken önce kareler alınır. `peaks` sırası ölçü, V3, yöntem, koşul indisi, kare, x ve y’dir. Adresler sıfırdan başlar. Kare ölçümünde (−1, −1) kullanılır.

Yedi test yalnız dosya özetlerini, kurmaca modülleri ve küçük yapay dizileri kullanır. Doğru çıktıda sıfır hata, referans fazları, örtüşen iki karedeki 5×5 eşitlik, yerel tepe adresi, RGB ile renk adımı ayrımı ve boş alan bağımsızlığı sınanır. Gerçek görüntü akışıyla uyumluluk yöntemin sabitlenmesinden sonra denetlenecektir.
