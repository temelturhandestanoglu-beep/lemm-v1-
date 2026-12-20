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

## 2.1.17 önayar doğrulaması

Eski uygulama, model oluşturma çağrısının sonucunu beklemeden isteği etkin önayar alanına yazıyordu. Aynı kodu hata dönen bir model oluşturucuyla çalıştırınca önceki menü durumunun yanlış biçimde etkinleştiği doğrulandı.

- [Yeni izleyici](../../OptiScaler/fsr4/PresetStatus.h) bilgiyi ilgili yükseltici örneğinde tutuyor. DX12 ve Vulkan yollarında yalnızca aynı iş parçacığında, beklenen modülden gelen tek bir başarılı model oluşturma çağrısı ve ardından başarılı FFX işlemi birlikte doğrulama sağlıyor. Model oluşturma için sıfır dönüş kodu aranıyor. Geçerli önayar aralığı 0–5.
- Önbellekteki aynı model kullanılmaya devam ederken son doğrulama korunuyor. Başarısız işlemde, başarısız veya birden fazla model oluşturmada ve yeni bağlamda doğrulama sıfırlanıyor. Başka iş parçacığındaki veya başka bir modüldeki çağrı bu bağlama atanmıyor.
- Menü, seçili yükseltici örneğini okuyor. DX11 ve Vulkan üzerinden DX12 kullanan sarmalayıcılar içteki yükselticinin bilgisini aktarıyor. Desteklenmeyen durumda “Önayar doğrulanamadı” gösteriliyor. Doğrulanan önayar değişirse günlükte bir kez bildiriliyor. Bu, sürücünün fiziksel ekrana bastığı pikselin doğrulaması değildir.
- Mevcut otomatik düzeltme, kullanıcı tercihi, SDK geri dönüşü, FSR 4.1.2 seçme önceliği ve kare zamanlaması aynı kaldı. Ek GPU sorgusu veya bekleme yok.

[Genişletilmiş bağlam testi](../../tests/lemmylevni2/fsr217.py) gerçek model çağrısı ve DX12 gönderim gövdelerini taklit sağlayıcılarla çalıştırıyor. [Eşzamanlılık testi](../../tests/lemmylevni2/fsr_status217.cpp) iki bağlamı, iç içe çağrıları, başarısız işlemleri ve tekrar kullanımı her koşuda 300.000 tekrarlı gönderimle sınıyor. Yerelde GCC ile üç optimizasyon düzeyinde 105 ASan ve UBSan koşusu, bir ThreadSanitizer koşusu ve Türkçe menü sınaması geçti. Yerel ASan koşularında LeakSanitizer kapalıydı. Windows sürücüsüyle canlı doğrulama yapılmadı.
