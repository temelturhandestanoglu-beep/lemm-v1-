# Lemmylevni 1.4.0 çalışma zamanı performansı

Mochizuki, grafik kurulduğunda kontrol taşıyan dispatch indekslerini ve push depolarını hazırlıyor. Her kayıtta geçiş başına güncel kontroller bir kez çözülüyor. İlk geçişin push verisi yerinde güncelleniyor. Sonraki geçişler, ilk geçişin güncel baytlarını önceden ayrılmış depoya kopyalayıp kendi kontrollerini uyguluyor. Gürültü tohumu, komut kaydı sırasında geçişin push verisinin yerel kopyasına yazılıyor.

D3D12→Vulkan köprüsü, sağlanan derinlik yüzeyini seçilmiş runtime okuyorsa işe ekliyor. Yüzey işe eklenmediğinde D3D12 kopyası, Vulkan yüklemesi ve gerekiyorsa bucket kenar doldurması atlanıyor. Bu kazanç, derinlik sağlayan tam ABI istemcileri veya uygun replay çalıştırmaları için geçerli. Birleşik oyun hostu RenoDX yolunu seçiyor ve `fi.depth` alanını boş bırakıyor. RenoDX ağ çağrısı da derinlik alanını boşaltıyor. Birleşik oyun yolunda bu değişiklikle kaldırılan derinlik kopyası sayısı sıfır.

## Ölçüm

AMD EPYC 7763 üzerinde GCC 14.2 `-O2` ile sentetik 160 dispatch. İki düzen kullanıldı. İlkinde iki birleşik kernel kontrol taşıyor, ikincisi dört kontrol ailesini birden içeriyor. Her uygulama için 2.000 ısınma çağrısı ve yedi adet 20.000 çağrılık ölçüm örneği alındı. Her çağrı güncel stil ve tohum baytlarını kullandı.

| Kontrol taşıyan dispatch | Geçiş kapasitesi | Eski medyan, ns/çağrı | Yeni medyan, ns/çağrı |
| ---: | ---: | ---: | ---: |
| 2 | 1 | 1.513,8 | 15,9 |
| 2 | 2 | 2.647,4 | 37,7 |
| 2 | 4 | 5.043,4 | 86,6 |
| 2 | 30 | 36.878,7 | 661,7 |
| 4 | 1 | 1.537,4 | 27,4 |
| 4 | 2 | 2.760,8 | 84,4 |
| 4 | 4 | 5.104,3 | 196,7 |
| 4 | 30 | 39.122,1 | 1.611,3 |

Bu süreler yalnız host tarafındaki kontrol hazırlama çağrılarının geçen süresidir. Dört kontrol ailesiyle kararlı durumda 1/2/4/30 geçiş için eski çağrı başı tahsis sayıları sırasıyla 0/4/12/116, yenide her biri 0.

## Doğrulama

Yerel testler tüm dispatch push baytlarını önceki hazırlamayla karşılaştırdı. Geçişe özel kontrolleri, son geçiş yoğunluğunu, güncel tohum baytlarını, yeniden sıralanan ve boyutu değişen grafikleri ve beş ayrı tahsis hatasını kapsadı. Köprü testi gerçek iş hazırlama, kopya ve bağlama kodunu D3D12/Vulkan sınırlarında test ikameleriyle çalıştırdı. Bu test seçili runtime değişimini, eksik derinlik veya hareketi, kısa ABI'yi, bucket doldurmasını ve renk kopyasıyla geri dönüşü kapsadı.

```sh
PYTHONDONTWRITEBYTECODE=1 python tests/performance_140.py
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
  PYTHONDONTWRITEBYTECODE=1 python tests/performance_140.py --sanitize
PYTHONDONTWRITEBYTECODE=1 python tests/performance_140.py --benchmark
```

Dört yerel test ve ASan/UBSan çalışması geçti. Bu ortam LeakSanitizer'ın süreç incelemesine izin vermediğinden sızıntı taraması kapatıldı. Desteklenen pytest kapsamı 95 test ve 63 alt test geçti. Windows x64 runtime derlemesi ve bağlaması tamamlandı.

Tam 310.8 görüntü eşdeğerliği, Windows sürücüsünde interop ve RX 9070 XT kare süresi ölçümü açık. Yerel SwiftShader, klasik modelin gerektirdiği Vulkan özelliklerini sunmuyor. Yukarıdaki sentetik CPU değerleri oyun FPS ölçümü kapsamının dışında.
