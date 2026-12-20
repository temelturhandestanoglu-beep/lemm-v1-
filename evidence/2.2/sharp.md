# FSR keskinliğinin tek aşamada uygulanması

Oyunun `enableSharpening=false` ve `sharpness=0.5` gönderdiği karede otomatik ayar, eski kodla FSR keskinliğini 0,5 olarak açıyordu. [Giriş dönüşümü](../../OptiScaler/inputs/FsrSharpness.h) artık kapalı durumdaki sayıyı okumadan her karede NGX tablosuna sıfır yazıyor. Açık olduğunda sonlu değerler 0–1 aralığına sınırlanıyor. NaN ve iki sonsuzluk için sonuç sıfır. Yeni bir ayar yok.

- FFX DX12, EXE içindeki FFX DX12 ve FFX Vulkan ile FSR 2’nin DX11, DX12 ve Vulkan yolları ve FSR 3 DX12 aynı dönüşümü kullanıyor. Eski FSR 2.0 ve Tiny Tina yapılarını da kapsayan 12 giriş noktası var.
- [FSR-RR DX12](../../OptiScaler/upscalers/fsr31/FSR31Feature_Dx12.cpp), üst katmanın seçtiği keskinliği kullanıyor. Önceden manuel 0,4 ve harekete duyarlı keskinlik açıkken, harici RCAS için sıfırlanan dahili keskinliği yeniden 0,4 yapabiliyordu. Harici RCAS başlatılamadığında dahili geçiş kullanılabiliyor.
- [DX12](../../OptiScaler/upscalers/IFeature_Dx12.cpp) ve [Vulkan](../../OptiScaler/upscalers/IFeature_Vk.cpp) üzerinde iki FSR yükselticisi art arda çalışıyorsa yalnız sonuncusu keskinleştirmeyi üstleniyor. İlk aşama oyunun değerini ve menüde görünen değeri koruyor. İkinci yükseltici kurulamadığında, uzamsal ölçekleyici seçildiğinde veya iki yükseltici farklı aileden olduğunda yeni koşul devreye girmiyor.

**İstisna** olarak DX12 FSR 4.0.2 ve sonrasında hata ayıklama görünümünün ihtiyaç duyduğu dahili 0,01 korunuyor. Bu görünüm açıkken harici RCAS ile birlikte çalışabilir. Manuel ayar ve harekete duyarlı keskinlik, oyunun kapalı bayrağından bağımsız kullanıcı tercihleridir.

## Deney

[sharp22.py](../../tests/lemmylevni2/sharp22.py) üretim kaynaklarından NGX yazımlarını, `GetSharpness` işlevini, üç API'nin RCAS karar ve sıfırlama satırlarını, FSR ailesi denetimini ve dokuz çıkışın keskinlik alanlarını derliyor. Yapılandırma, NGX tablosu ve RCAS hazırlık durumu CPU üzerinde benzetiliyor. Her denemede 44 giriş ve çıkış eşleşmesi için 160 güç değeri ile 1.024 durum birleşimi çalıştırıldı. Buna iki aşamalı seçim ve geri dönüş için ayrı 2.048 denetim eklendi.

| Kaynak | Giriş uyuşmazlığı | Tek yükselticide çift keskinleştirme | Tek yükselticide toplam çıkış uyuşmazlığı | İki aşamada da keskinleştirme | İki aşamalı testte toplam uyuşmazlık |
|---|---:|---:|---:|---:|---:|
| [2.1.17](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/51c9e0a75cec923a9ffc1da4ad832c0cd858244f) | 3.694.592 | 20.160 | 1.902.234 | 208 | 240 |
| Yalnız giriş düzeltmesi | 0 | 20.160 | 204.408 | 208 | 240 |
| Giriş ve FSR-RR düzeltmesi | 0 | 0 | 0 | 224 | 256 |
| Üç düzeltme birlikte | 0 | 0 | 0 | 0 | 0 |

Sayaçlar kesişir. Giriş denetimi aralık dışı değerleri de içerir. FSR-RR düzeltmesiyle önceki sürümde yanlışlıkla kapatılan dahili keskinlik geri gelince iki aşamadaki çakışma daha fazla örnekte ortaya çıktı. Son koşul bu çakışmayı gideriyor.

Depo kökünden `python3 -B tests/lemmylevni2/sharp22.py` komutu güncel kaynakları sınar. Karşılaştırma için komutun sonuna önceki kaynak ağacının dizini eklenebilir. GCC 14.2 ile ASan ve UBSan açıkken ve ayrıca `-O3 -ffast-math` ile her çalıştırmada 7.208.960 + 2.048 denetim geçti. Yerel ptrace kısıtı nedeniyle yalnız test ortamında LeakSanitizer kapatıldı. [Maske deneyi](../../tests/lemmylevni2/optional_inputs.cpp.in) için [kaynak kesitinin](../../tests/lemmylevni2/run.py) sonunu belirleyen işaret, eski ve yeni yazımda aynı 231 baytı seçiyor. Yol başına 72.000 çağrı, 20.000 FFX bağlamının yaşam döngüsü ve [FSR sağlayıcı testi](../../tests/lemmylevni2/fsr217.py) geçti.

Bu deneyler parametre yönlendirmesini ölçüyor. GPU üzerinde doku ayırma, shader yürütme, oyun görüntüsü ve FPS ölçümü kapsam dışı.
