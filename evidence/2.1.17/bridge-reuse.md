# 2.1.17 • Hızlı 2 Geçiş kaynaklarının tekrar kullanılması

## Görüntü ve bağlama ömrü

Köprü, kendi oluşturduğu RGBA8 renk, hareket ve varsa R32F ek güç rehberi için görüntü görünümünü ilk kullanımda oluşturur. Görünüm, ait olduğu görüntüyle aynı GPU ömrüne sahiptir. Serbest bırakılırken önce görünüm, sonra görüntü yok edilir. Her geçerli görünüme ayrı bir nesil numarası verilir. Aynı sayısal Vulkan tanıtıcısının tekrar gelmesi nesil eşleşmesi sağlamaz.

Optimizasyon renk girişinin doğrudan okunabildiği, iki yuvalı Hızlı 2 Geçiş yolunu kapsar. HDR, harici görüntüler, uyumsuz kaynaklar, Frame Reuse ve farklı yöntemler önceki davranışlarını korur. Karşılaştırma amacıyla işlem başlarken `LEMMY_217_INPUT_REUSE=0` verilebilir.

En fazla 32 değişmez küme ayrı bir havuzda saklanır. Eşleşmede kaynak nesilleri, iç tampon nesli, düzen, tüm görünüm ve tampon bağları aranır. Havuz dolarsa veya ayırma başarısızsa kayıt başına kullanılan havuza dönülür. Mevcut bir kümeye yeni bağ yazılmaz. Dolu havuzun tekrar kullanılabilmesi için en az 64 kayıt ve ilgili GPU işlerinin bitmesi gerekir. Ek GPU beklemesi veya yeni kuyruk yoktur.

## Ölçüm

[Giriş testi](../../tests/lemmylevni2/input_reuse217.py) gerçek köprü görüntü sahibini ve RenoDX aşamasını sahte Vulkan sürücüsüyle çalıştırır. 2128 × 1200, RGBA8, RG16F, 128 hazırlık ve ardından 1.000 kararlı kayıt kullanıldı.

| Vulkan çağrısı | Eski | Tekrar kullanım |
|---|---:|---:|
| Görünüm oluşturma | 2.000 | 0 |
| Bağlama kümesi tahsisi | 6.000 | 0 |
| Küme güncellemesi | 6.000 | 0 |

Bu değerler yalnız testin izlediği aşamaya aittir. İlk hazırlık, yeni kaynaklar ve yöntem değişimleri tahsis gerektirebilir. Sayılar CPU süresi, FPS veya gerçek oyundaki bütün Vulkan çağrıları olarak yorumlanamaz. [Yazılım Vulkan deneyi](../../tests/reno_gpu216_vk.cpp) gerçek shader çıktısını aynı girişle iki yolda kontrol eder.

## Kalıcı RenoDX işlem hattı önbelleği

Deney varsayılan olarak kapalıdır. Deney için oyun sürecinde `LEMMY_217_RENODX_CACHE=1` kullanılır. Dosyalar kullanıcıya ait `%LOCALAPPDATA%\Lemmylevni\RenoDX217` dizinine yazılabilir. İlk arka plan hazırlığında en fazla beş modül ve dosya başına en çok 16 MiB sürücü verisi işlenir. Model ve oyun önbelleklerine dokunulmaz. Shader, uzmanlaşma ayarları, cihaz, sürücü ve Vulkan önbellek kimliği doğrulanır. Eksik, uyumsuz veya bozuk dosyada normal derleme sürer.

Kabul edilen giriş bayt sayısı tek başına hızlanma kanıtı değildir. Sürücü hiç veri üretmeyebilir. `LEMMY_217_TRACE=1` ile aynı sürücü ve shader sürümünde soğuk ve sıcak açılışın işlem hattı süreleri ayrı kaydedilebilir. [Önbellek testi](../../tests/lemmylevni2/pipe_cache217.py) bozuk veri, uyumsuz anahtar ve sürücü reddini sınar.
