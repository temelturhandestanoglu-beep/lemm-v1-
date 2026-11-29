**Important — Kesirli kalan sürenin yukarı yuvarlanması — ADDRESSED.** `OptiScaler/dlssnr/amd/PresentExperimental.h:216` kalan nanosaniyeyi hesaplayıp yalnız kalan süreye sığan tam milisaniyeleri döndürüyor. `:225` bir tam milisaniye kalmadığında mevcut çit örneğini kullanıyor. `:243` olay kaydı ve günlük kapsamı açıldıktan sonra aynı kare başlangıcına göre yeniden hesaplıyor. Süreli bekleme için en az 1 ms gerekiyor ve son çit okuması `:252` satırında yapılıyor. Ortak süre yardımcısı `:202` ve `MotionEvidence.h:8` satırlarında korunuyor. Yeni hesap yalnız bağımsız kaydı ve gönderim kanıtı olan yoldan çağrılıyor (`PresentExperimental.h:2493`).

### Düzeltme farkında yeni bulgular

Yok. Düzeltme farkı `5fc5292c068091ea2f38618b58526d76f52d329b..59b6e3fafdfe567ba7519316fe1c5b5722b4ba91`.

### Kapsam dışı gözlemler

Yok.

### Test kanıtı

- `tests/present_guide_safety_fixture.cpp.in:489` ve `:513` üç sınırı doğruluyor. Başta 0,1 ms kalınca olay kaydı ve zamanlı bekleme sayısı sıfır. Kayıt sonrasında 0,1 ms kalınca bir olay kaydı ve sıfır zamanlı bekleme var. Kayıt sonrasında 1,9 ms kalınca istek tam 1 ms.
- Uygulayıcının `build/focused/fix1-red/results.json` kaydında derleme kodu 0, 27 senaryonun 24'ü başarılı ve üç yeni senaryo beklenen davranış kontrollerinde başarısız. `fix1-green/results.json` 27/27 ve `fix1-context/results.json` 50/50 başarılı. İki başarılı kayıttaki üretim başlığı SHA-256 değeri incelenen dosyayla eşleşiyor. Ortak süre yardımcısının çıkarım SHA-256 değeri RED ve GREEN kayıtlarında eşleşiyor.
- Sonuç kayıtları ve düzeltme farkı denetlendi. Testler yeniden çalıştırılmadı.

### Kalan doğrulama

Test kanıtı modellenmiş Win32 olay ve GPU sınırını kapsıyor. Fiziksel Windows/D3D12 olay teslimi, sürücü zamanlaması ve gerçek oyun kabulü açık. Tüm CPU iş akışı, temiz çekirdek derlemesi, export/import karşılaştırması, HF4 runtime SHA doğrulaması ve teslim ZIP denetimi kontrol sahibinin sonraki aşamasında.

**Düzeltme turu.** Önceki Important bulgu giderildi. Yeni Critical veya Important bulgu yok.
