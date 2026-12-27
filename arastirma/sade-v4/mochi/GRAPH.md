# Tek ağ koşusunu kaydetme

[graph.py](graph.py) bu araştırmanın belirli derleme kimliklerini yeniden denetler. Başka bir sürücü, aygıt, ekran çeşidi, program veya kayıt dizininde kendiliğinden yeşil sonuç üretmez. [Wave32](evidence/wave40b.json), [aralık testinin iki tekrarı](evidence/range40.txt), [sabit ağırlıklar](ASSETS.md), 43 shader dosyası ve [çalıştırıcı](evidence/cpu40.json) asıl koşudan önce doğrulanır. Ağ kökü açıldıktan sonra çalışma kodunun yazdığı 32 baytlık boş Mesa önbellek başlığı yalnız bu çalıştırıcıda, birebir SHA eşleşmesiyle kabul edilir. Arşiv doğrulaması değişmez.

```bash
cd /workspace/sade/arastirma/sade-v4/mochi
source /workspace/scratch/env.sh
lab=/workspace/scratch/mochi40
export LD_LIBRARY_PATH="$lab/deps/root/usr/lib/x86_64-linux-gnu:/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
ulimit -c 0
taskset -c 1,2 python3 -B graph.py "$lab" small v3 stripe repeat 8
taskset -c 1,2 python3 -B graph.py "$lab" small v3 stripe repeat 8 --verify
taskset -c 1,2 python3 -B graph.py "$lab" small v3 bare twin 8
```

Yeni koşular için her yöntem ve ağda ayrı, boş etiket seçilir. Diskte var olan kayıt hiçbir zaman üzerine yazılarak yenilenmez. Etiket `c` araç tamamlanmadan önce başlatılan sekiz karelik iki V3 şerit koşusudur. Bu ikisinde de komut öncesinde ikili, shader ve ağırlık özetleri alınmıştır. Diğer tüm koşular bir de `launch.json` içerir.

* Ağ adı `small` veya `silver`. Çalışan kodda tanınan model adı, katmanların tamamı, 77 veya 153 adım, yüklenen shader çifti ve 3,00 düzeyi eşleşmeli. Small ve Silver sonuçları ayrı tutulur.
* [Şerit ve ikiz](STRIPE.md) için giriş `stripe` ya da `bare`, 4–28 kare. [Sahne dizileri](SCENE-HOST.md) için `S0` ya da `S1`, 30 kare. İlkinde yalnız 0, ikincisinde 0, 10 ve 20. kareler sıfırlanır. Sıfırlanan karede iki, öbürlerinde bir gerçek ağ çağrısı beklenir. Her çağrıda tüm adımlar, her dizide geçmiş tüketimi gerekir.
* Vulkan doğrulaması ve eşzamanlama denetimi açık tutulur. Atlanan, yarım, desteklenmeyen, yanlış ağa düşen veya hata içeren işlem reddedilir. Kod çıkışını, çerçeve sayısını, toplam baytı, alfa kanalını, R uçlarını ve dosya kimliklerini ayrı ayrı doğrular. Çıktı özeti her kare için saklanır.
* Bu koşul yalnızca yürütme kaydıdır. Ölçümde her yöntemin olaysız ikizi ayrı alınır. Birebir tekrar, yerel kayıplar, görünür ayrıntı, renk, NVIDIA hedefi ve kart testleri bağımsız değerlendirilir.
