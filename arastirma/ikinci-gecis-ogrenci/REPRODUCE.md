# Deneyi yeniden çalıştırma

> **Eski büyük model için [Silver FP8 çalışmasını](large/README.md) kullanın.** Aşağıdaki ilk deney Small FP8 içindir. Büyük ağla yeniden eğitilen dört çıktıyı almak için `python apply.py pair.npz predictions.npz --silver` çalıştırın.

Komutlar depo kökünden başlar. Tüm geçici çıktıları ayrı bir çalışma dizininde tutun. Klasör altındaki mevcut sonuç dosyalarını değiştirmeniz gerekmez.

## Sabit model ile kör karşılaştırma

Yalnız Python ve NumPy yeterli. Ağırlık dosyasına, GPU'ya ve eğitim verisine gerek yok. `apply.py` tek bir NPZ içinden sadece `src` ve `p1` anahtarlarını okur. Her iki giriş float32 RGB, 0–1, H×W×3 veya T×H×W×3 olmalı. T ekseninin ilk boyut olduğuna dikkat edin. Çıktı yeni bir dosya olmalı. Aynı komut yeni kareler için de geçerlidir.

```bash
cd arastirma/ikinci-gecis-ogrenci
python apply.py pair.npz predictions.npz
```

Claude'un ölçüm tarafına tek işlev olarak bağlamak için aynı dizini Python modül yoluna ekleyin ve her dizi için bir kez `arms = candidates()` çağırın.

```python
from score import candidates
arms = candidates()
for method in ('student', 'adaptive', 'scalar', 'double_delta'):
    rgb = arms[method](src, p1)
    # Score rgb with your independent reference and unchanged masks.
```

P2 yalnız ölçümde kullanılmalı. İki tarafın da birebir aynı `src`, `p1`, `p2`, model, kadraj, tohum ve zaman adımıyla puanlandığını doğrulayın. Farklı öğretmenlerin ölçtüğü mutlak hataları doğrudan sıralamayın. Çıktıları ayrı ayrı raporlayın. Katsayı, ağırlık, maske veya görüntü ayarını beş kaynağa göre yeniden seçmeyin.

## Tam deney

Kullanılan ortam Linux x86-64, Python 3.12.16, CPU PyTorch 2.16.0+cpu, NumPy 2.3.5, Pillow 13.0.0, scikit-image 0.26.0, Matplotlib 3.10.8 ve pytest 9.2.0. Başka sürümlerde özellikle FP8, örnekleme ve indirgeme farkları ölçülebilir. Depo içindeki iki örnek ekran görüntüsünün ve yerel Small FP8 dosyasının özeti okunurken doğrulanır. `NR_SMALL` değişkenini kendi 2.1.17 kurulumundaki `dlssnr-amd/dlssnr-small.bin` yoluna ayarlayın. SHA-256 değeri `7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33` olmalı.

```bash
cd arastirma/ikinci-gecis-ogrenci
export OPENBLAS_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q
mkdir -p local/fit
python dataset.py "$NR_SMALL" local/data --split train
python dataset.py "$NR_SMALL" local/data --split valid
python fit.py local/data local/fit
python gain.py local/data local/fit
python shader.py local/fit/model.json local/fit/student.comp
cmp model.json local/fit/model.json
cmp gain.json local/fit/gain.json
cmp fit.json local/fit/fit.json
cmp student.comp local/fit/student.comp
python dataset.py "$NR_SMALL" local/data --split test
python dataset.py "$NR_SMALL" local/data --split motion
python score.py local/data local/results.json
python extra.py "$NR_SMALL" local/data local/extra.json
python motion_stress.py "$NR_SMALL" ../.. local/stress.json
python bench.py "$NR_SMALL" local/data local/cpu.json
```

`gain.py` önsel katsayıyı sabit `fit.json` içinden alır. `score.py`, `extra.py`, `motion_stress.py` ve `bench.py` karşılaştırma için depoda sabitlenmiş modelleri okur. Test çıktısı ile eğitimi birbirinden ayırmak için özel çiftleri ve çekim geçmişini yalnız yerelde saklayın.

İlk kümedeki `banishers.png` ve `upsidedown.png` ürün deposunda önceden bulunan görsellerdir. Aynı dosyalar burada yeniden dağıtılmıyor. `motion_stress.py` ikinci görselin sol üst tarafında kendine ait bir kırpma kullanır. Hareketler yapaydır. Aynı kaynağa dayanan varyantlar tek bir kaynak ailesi olarak değerlendirilmelidir. 640×640 ek test, 4K çalışma alanının temsilcisi sayılmaz.

## Vulkan doğrulaması

C++17, Vulkan SDK, glslc ve bir Vulkan sürücüsü gerekir. `CXX`, `CXXFLAGS`, `VK_LIBS` ve `GLSLC` ile standart olmayan SDK konumları seçilebilir. Bu deneyde SwiftShader yazılım cihazı kullanıldı. Shader'lar iki adet RGBA32F giriş tamponu, bir çıktı tamponu, iki uint boyut sabiti ve 8×8 çalışma grubu kullanıyor.

```bash
python vulkan_test.py local/vulkan.json
```

`vulkan_test.py` modeli eğitmez. Her üç kaynak shader'ı derler, sentetik RGB çiftleri üzerinde NumPy ile karşılaştırır ve alfa kanalını tam eşitlik için denetler. `check.cpp` CPU'da çağrı ve bekleme süresini yazabilir. İçindeki bekleme ve dosya okuma adımları uygulama yoluna taşınmamalı. Ölçülmüş oyun FPS'i, ekran kartı zamanı, giriş gecikmesi veya VRAM sonucu yoktur.

## Kaynak eşlemesi

- [Özellikler ve görüntü girişi](../../third_party/mochizuki/windows/shaders/rdna4/include/image_input.glsl), [gürültü](../../third_party/mochizuki/windows/shaders/rdna4/include/image_noise.glsl) ve [çıkış](../../third_party/mochizuki/windows/shaders/rdna4/fswin_t.comp)
- [Katman planı](../../third_party/mochizuki/windows/src/core/nr_native_plan_data_cc_small_fp8.hpp), [ağırlık düzeni](../../third_party/mochizuki/windows/src/core/nr_graph.cpp) ve [geçmiş katsayısı](../../third_party/mochizuki/windows/src/core/nr_runtime.cpp)
- [Geçişler ve katsayılar](../../third_party/mochizuki/windows/src/core/nr_renodx.cpp), [hızlı uygulama shader'ı](../../third_party/mochizuki/windows/shaders/renodx-fast/st_apply.comp), [ayarlar](../../OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc)
- [Mochizuki bağlantısı](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp). Ürünle doğrulama için aynı istekte iki gerçek geçişi ve `MZ_NR_FRAME_FLAG_FIRST_PASS` alanını seçin. İlk ve son çıktının aynı kareye ait olduğunu, iki geçişin gerçekten çalıştığını ve aynı renk uzayını kullandığınızı doğrulayın. Kayıt noktası ekrandaki son çıktı ile ağın girişini karıştırmamalı. Ürün bağlantısı bu dalda değiştirilmedi.
