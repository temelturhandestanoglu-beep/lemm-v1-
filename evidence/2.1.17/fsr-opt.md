# DX12 FSR 4 sağlayıcısı ve model önayarı

Black Flag kaydında 02:40:12’de yerel `amd_fidelityfx_upscaler_dx12.dll` içinde önayar denetimi için tek bir çağrı doğrulanamadı. 02:40:13’te sürücünün `amdxcffx64.dll` modülünde denetim kuruldu. Ardından `4.1.2 *` otomatik seçildi ve üç bağlam başarıyla oluşturuldu. Bu kayıt, belirli bir model önayarının hangi karede kullanıldığını göstermiyor.

## Değişiklikler

- [Önayar desteği](../../OptiScaler/fsr4/FSR4Presets.cpp) her modül için ayrı sorgulanıyor. Sıfır veya birden çok adayda modül kendi önayarını seçiyor. Günlükte modül adı ve aday sayısı kalıyor.
- [Bağlam oluşturulduktan sonra](../../OptiScaler/upscalers/ffx/FFXFeature_Dx12.cpp) etkin DX12 sağlayıcısının önayar desteği kaydediliyor. Kullanıcının seçtiği önayar uygulanamıyorsa günlükte istenen değer ve sağlayıcının kendi seçimine dönüldüğü gösteriliyor. Kayıtlı tercih korunuyor. Tanınmayan SDK sürümlerinde zorla önayar seçimi eklenmedi.
- [Otomatik sürücü seçimi](../../OptiScaler/fsr4/AutoProvider.h) başarısız olursa sürücü listenin başında olsa bile ilk uygun SDK sürümü bir kez deneniyor. Harici sağlayıcılar ve FSR 3 veya 4 sürümü bildirmeyen girdiler atlanıyor. Elle seçilmiş sağlayıcıda, kısmen oluşan bağlamda veya sürücü dışı bir sağlayıcı başarısız olduğunda yeniden deneme yok. FSR 3’e dönüşte özgün pozlama bayrakları geri alınıyor.
- Desteklenmeyen bir önayar tek başına sağlayıcı değişimine neden olmuyor. FSR 4.1.2 seçme önceliği, kare üretimi ve gecikme ayarları korundu.

## Denemeler

[Sağlayıcı sıralama testi](../../tests/lemmylevni2/fsr_sdk217.cpp) üç sürümün altı sıralamasını, elle seçimi, kısmi bağlamı, geçersiz indeksleri ve yinelenen kimlikleri kapsıyor. [Bağlam testi](../../tests/lemmylevni2/fsr217.py) üretim kodunun yeniden deneme ve önayar denetimi bölümlerini taklit sağlayıcılar üzerinde çalıştırıyor. Başarılı sürücü, erişilemeyen SDK önayarı, FSR 3 ve 4'e dönüş, ikinci başarısızlık ve eski önayarın taşınmaması sınandı.

Yerelde iki test ve mevcut `fsr_choice.cpp.in` ASan ile UBSan altında geçti. Ortamın ptrace kısıtı nedeniyle yalnız bu yerel çalıştırmalarda LeakSanitizer kapatıldı. Test kaynakları CI’da sızıntı denetimini kapatmıyor. Yeni kodla gerçek Windows sürücüsü veya oyun çalıştırılmadı.
