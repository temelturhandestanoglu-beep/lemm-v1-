# 16 piksel aralıklı ton farkı kontrolü

[Ek test betikleri ve çıkarma komutu](YONTEM.md)

Bu deney, hareketli bir siluetin dışındaki aynı yüzeyde 16×16 hesaplama gruplarının sınırlarında görülebilecek düzenli ton sıçramalarını ölçer. Bir oyunun görüntüsünü veya genel iz kaybını ölçmez.

## Sürümler

| JSON anahtarı | Sürüm | Kaynak |
|---|---|---|
| ref217 | 2.1.17 | 51c9e0a |
| ref22 | Eski 2.2 | 0aecc09 |
| ref221 | 2.2.1 | dc3148b |
| candidate | Yeni 2.2 | 8955f90 |

Yeni paketin il.comp dosyasının SHA-256 özeti `3316a7ecabb9356131a7caa0ded0dc5850671af7806af3f14cbc340b5352dfd3` ve nr_renodx.cpp dosyasının özeti `39df7ee405b774fbb471015dddbed15053deb7013f26cf124fe58ea5b47c1f0d`. Diğer kaynak ve gölgelendirici özetleri [results.json](results.json) dosyasında yer alır.

## Tekrar

Her sürümün kendi RenoDX çekirdeği ve SPIR-V dizini kullanılır. Klasörleri sırasıyla 51c9e0a, 0aecc09, dc3148b ve 8955f90 kaynaklarından hazırlayın. Son kaynak ağacındaki tests/fast_compare.py, tests/fast_scenes.py, tests/fast217.cpp ve tests/reno_gpu216_vk.cpp gereklidir. Gölgelendirici dizinleri tam olmalıdır. Betik, il.comp dosyasını iki seçenekle yeniden derler ve verilen iki SPIR-V dosyasıyla birebir karşılaştırır.

Linux üzerinde Python 3.10+, NumPy, g++ ve GNU ld, Vulkan yükleyicisi ve başlıkları, lavapipe, glslangValidator 15.2.0 ve spirv-val 2025.1 gerekir. Başlıklar standart konumda değilse LEMMYLEVNI_VULKAN_HEADERS değişkenini ayarlayın. Vulkan doğrulama ve eşzamanlama denetimi açıkken, sürücüyü lavapipe olarak seçin.

```sh
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
python3 -B fast_seams217.py --tests aday/tests \
  --ref217 v217 v217/spv --ref22 v22 v22/spv \
  --ref221 v221 v221/spv --candidate aday aday/spv > results.json
```

Her sürümde iki gerçek geçiş ve üç gerçek geçişin çıktıları da hesaplanır. Deney, gerçek geçişte aynı koşuldaki diğer sürümlerle tek bayt fark oluşursa veya Vulkan doğrulaması hata verirse durur. Dört sürüm boyunca iki sentetik filtre, iki güç ve iki renk biçiminde toplam 64 Vulkan işlemi çalışır. Çalışma sırasında en fazla iki test işlemi aynı anda çalıştırılır. Göreli HDR’nin uyarlama zamanını eşitlemek için ölçüm programı 60 Hz sabit kare saati kullanır.

## Ölçüm

192×112 çözünürlükte 16 karelik iki sahne vardır. Her ikisi de 7 piksel yatay ve 5 piksel dikey kaydırılmış ikinci bir başlangıçla tekrar edilir. Siluet düz duvarda kare başına 4,25 piksel, dokulu duvarda 3,5 piksel sağa hareket eder. Hareket vektörleri vardır, derinlik kapalıdır. İzler için ayrı deneylerde kullanılan ikinci renk geçmişi bu ölçümün dışındadır. İki yapay filtre gerçek RenoDX aşamasında eğitilmiş modelin yerini alır. Bu filtreler önceki model görüntüsünü işlemez.

İlk dört kare, ekran kenarları ve siluete 7 piksel veya daha yakın ya da 34 piksel veya daha uzak bölge dışarıda bırakılır. Her renk kanalı için aynı sürümde, aynı güçteki Hızlı ile Gerçek geçiş arasındaki işaretli fark ölçülür. Bu farkın yan yana iki piksel arasındaki mutlak değişimi sınırda (grid) ve hemen yanında (control) karşılaştırılır. Her dört piksel de maskenin içinde olmalıdır. Dikey ve yatay sınırlar aynı şekilde işlenir. İki filtre birlikte alındığında düz duvarda 101.712, dokulu duvarda 102.438 kanal çifti vardır.

- excess, grid eksi control değeridir. Sıfıra yakınsa bu testte düzenli bir ek sıçrama ölçülmemiştir. Negatif de olabilir.
- mae_real, tüm ölçüm bölgesinde aynı güçteki Gerçek geçişten ortalama mutlak sapmadır.
- temporal, ardışık karelerde aynı ekran pikselindeki işaretli farkın ortalama mutlak değişimidir.
- mae_217, aynı alanda Hızlı 2.1.17’den ortalama mutlak sapmadır. same_217, bu karşılaştırmada aynı çıkan kanal oranıdır.
- Ölçüler 0–255 ölçeğindedir. Göreli FP16, clamp(x / 2,5375, 0, 1)^(1/2,2) × 255 ile görüntü ölçeğine çevrilmiştir. same_217 da bu dönüşümden sonra ölçülür.

Bu kontrol oynanış, sürücü performansı, eğitilmiş NR modeli, kare üretimi veya FSR sonuçları hakkında tek başına karar vermez.
