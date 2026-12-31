# Bağımsız Vulkan oynatıcısı

Linux x86-64 üzerinde Debian trixie, GCC 14.2, Vulkan Loader 1.4.309, Mesa 25.0.7 lavapipe (llvmpipe, LLVM 19.1.7, 256 bit). Bu ortamda fiziksel Radeon yok. Çalıştırma için Vulkan 1.2, zaman damgalı compute kuyruğu, en az on storage buffer bağlama yeri ve uyumlu ana bellek gerekir. Varsa ilk ayrık cihaz seçilir. FP16 yolunda ayrıca `shaderFloat16` gerekir. Destek eksikse açık hata döner. Uygulama başka modele geçmez.

## Derleme ve test

CMake 3.20+, C++17, Vulkan SDK veya geliştirme başlıkları, yükleyici, uygun bir ICD ve PATH içinde `glslangValidator` ya da `glslang` kullanılır. Aşağıdaki Linux komutlarını araştırma kökünde çalıştırın.

```sh
cmake -S runtime -B .work/vkbuild -DLNR_VULKAN=ON -DCMAKE_BUILD_TYPE=Release
cmake --build .work/vkbuild --config Release -j2
export LNR_VK_EXE="$PWD/.work/vkbuild/vk/lnrvk"
python3 -m unittest discover -s tests -p test_vulkan.py -v
```

Sistem kurulumu olmayan ölçüm ortamında üretim dosyalarından bağımsız, geçici Debian paket ağacı kullanıldı. Bu ağaç depoya eklenmedi. Aynı yapı varsa yukarıdaki yapılandırma yerine aşağıdaki ayarlar geçerlidir. Gerçek kart deneyi lavapipe seçen bu ortam değişkenlerini kullanmamalıdır.

```sh
V="$PWD/.work/vulkan"
export PATH="$V/usr/bin:$PATH"
export LD_LIBRARY_PATH="$V/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export VK_DRIVER_FILES="$V/usr/share/vulkan/icd.d/lvp_icd.json"
export MESA_SHADER_CACHE_DIR="$V/mesa-cache" XDG_RUNTIME_DIR="$V" LP_NUM_THREADS=2
export LNR_VK_HEADERS="$V/usr/include" LNR_VK_LIB=/usr/lib/x86_64-linux-gnu/libvulkan.so.1
cmake -S runtime -B .work/vkbuild -DLNR_VULKAN=ON -DCMAKE_BUILD_TYPE=Release \
  -DVulkan_INCLUDE_DIR="$LNR_VK_HEADERS" -DVulkan_LIBRARY="$LNR_VK_LIB"
```

Khronos `glslang-tools` 15.1.0+1.4.309.0-1 (BSD ailesi ve bileşen lisansları), Vulkan başlıkları ve yükleyici 1.4.309.0-1 (Apache-2.0 ve MIT), Mesa `mesa-vulkan-drivers` 25.0.7-2+deb13u1 (MIT ve bileşen lisansları), SPIRV-Tools 2025.1~rc1-1 ve Vulkan doğrulama katmanı 1.4.309.0-1 (Apache-2.0), vulkan-tools 1.4.304.0+dfsg1-1 (Apache-2.0) Debian main arşivinden alındı. InRelease imzası ve paket özetleri doğrulandı. Üçüncü taraf kaynaklar, ikililer ve önbellekler dağıtılmadı. Üç shader çıktısı `spirv-val --target-env vulkan1.2` ile sınandı. CMake kendi SPIR-V çıktısını programa gömer.

## Veri ve yaşam süresi

`lnrvk MODEL INPUT OUTPUT MODE DEBUG [fp16|fp32] [repeat]` ikili girişini, modeli ve çıktı sırasını CPU ile paylaşır. Her tekrar temiz başlangıçtır. Aynı gerçek karenin birebir tekrarında yalnız sonuç yeniden sunulur, geçmiş ilerlemez. Çelişkili kopya reddedilir. Yeni çıkış çalışma dizini altında olmalıdır.

- `MODE` 0 tek kareyi, 1 düz geçmişi, 2 güven kapısını seçer. `DEBUG` 0 Y, 1 Y/Δ/hizalı geçmiş/RGB güven/son düzeltme yazar. 2 ölçümünde görüntü geri okunmaz. X zaten giriş kaydındadır. Yazma açıkken yalnız tamamlanmış tampon okunur.
- `net.comp` 8×8 iş grubunda yerel paylaşımlı bellek ile 4×4 ortalamaları çıkarır. Eksik sınır örnekleri kopyalanır. Tüm iş parçacıkları iki bariyeri geçtikten sonra boyut dışına taşanlar döner. RGB, komşu farkı ve ortalama dalları, ardından 9→12→12→3 tam çözünürlükte evrişim. FP16 yolu üç doğrusal katmanın ağırlıklarını ve birikimlerini yarım duyarlıkta hesaplar. Özellik hazırlama, kalıcı depolama, hizalama ve bileşim FP32 kalır.
- `compose.comp` önceki kareden girdiyi, derinliği ve düzeltmeyi okur. En fazla bir önceki düzeltme doğrudan örneklenir. Bileşim ve HUD kuralı CPU ile aynıdır.
- `ring.h` üç yuvada önceden ayırır. Geçmiş, ilk girişte okunmaz. Her yuvanın fence'i yalnız yeniden kullanım, yeniden boyutlandırma veya kalan işleri boşaltma anında beklenir. Aynı kuyruktaki bariyerler daha sonraki karelerin önceki yuvayı okuması bitmeden üzerine yazmayı önler. Hata halinde boşaltma koruması vardır.
- Ölçümde her yuva piksel başına 32 bayt CPU eşlemeli yükleme, 32 bayt girdi/kılavuz, 36 bayt üç RGB tamponu kullanır. Üç yuva yaklaşık 300 bayt/piksel, 1440p'de yaklaşık 1,03 GiB. Dosya oynatırken yuvaya ek 12, ara tensörlerle 84 bayt/piksel gerekir. Ham dosya okuma alanı ve zaman kayıtları ayrıca CPU belleğindedir. Vulkan sınırı `16 × W × H ≤ maxStorageBufferRange`, CPU boyut sınırlarına eklenir. Bu lavapipe sürümünde 3840×2160 sığar, 4096×2160 açık hatadır.

## Yorumlama ve hatalar

`init_ms` ve `compile_ms` başlangıç ile Vulkan pipeline kurulumunu ayırır. Sürücünün ilk dispatch sırasında derleme yapması mümkündür. `slot_alloc_ms` boyut başına kaynak kurulumlarının toplamıdır. Her karede beş gecikmeli zaman damgası yüklemeyi, ağı, son bileşimi ve varsa geri okumayı ayırır. `total_ms` ilk ve son GPU işareti arasındadır. Geri okuma kapalıyken `readback_ms` yalnız son iki işaret arasındaki farktır. `prep_ms`, `submit_ms`, `wait_ms`, disk okuma ve yazma CPU ölçümleridir. `wall_ms` dosya döngüsünü kapsar. Örtüşen süreler toplanmaz. `peak_alloc_bytes` eşlemeli alanlar dahil açık tampon ayırmalarının tepesidir. `heap_*` varsa VK_EXT_memory_budget ile cihaz yerel yığın kullanımıdır, yoksa −1. Yazılım sürücüsünde bu sayaçlar sistem belleğiyle ilgilidir. Son örnek, tamponlar bırakıldıktan ve cihaz kapanmadan öncedir.

[vulkan-regression.json](../evidence/vulkan-regression.json) iki hata grubunu saklar. İlkinde 1×1 sabit HUD kontrolünün 0. karesi sağlamdı, 1. karede ilk fark güven kanalında 1 yerine 0 beklenmesiydi. RGB doğru kaldı. HUD reddi her iki geçmiş moduna uygulandı. Genişlik 4097, negatif zaman ve derinlik 1,2 için ilk kare yanlış kabul ediliyordu. İkinci grupta özdeş tekrar reddediliyor, 32769 piksellik hareket ve 17 ağırlığı kabul ediliyordu. Ortak başlık/model yükleme, piksel aralığı kontrolü ve aynı yükte tekrarlanan sonuçla düzeltildi. Yukarıdaki beş test bu vakaları tekrarlar. 119 karelik değişken boyut kontrolü 1×1, 3×7, 27×19 ve 32×32 içerir. Ayrı bir denemede Khronos doğrulama katmanı ve senkronizasyon denetimi açıkken 119 FP32 kayıt ve 238 FP16 ölçüm karesinde doğrulama hatası görülmedi. Uzun süreli kaçak sonucu çıkarılamaz.

[vulkan-a1.json](../evidence/vulkan-a1.json) geliştirme kümesinden braid-0, 20 kare, ortak A1 ağırlığı, CPU FP32 karşısında üç mod ve iki hassasiyet. A1 ağırlığının geçmişli çalıştırmaları yalnız aritmetik kontrolüdür. Eğitilmiş zamansal adayın kalite tablosu ayrıca değerlendirilmelidir. Silver Optimized karşılaştırması bekliyor.
