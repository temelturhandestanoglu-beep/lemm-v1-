# FSR 4.1.2 — gerçek runtime ve bağlam oluşturma

Taban: 972d0ac (FSR SDK bağlantısı 02). Kullanıcı Phantom Blade incelemesini
erteledi; oyun için düzeltme yapıldığı iddia edilmeyecek.

## Sözleşme

1. Mevcut OptiScaler FFX yükleyicisinin yüklediği SR DLL'sinin gerçek Detours
   trampoline işlevleri alınır; ikinci DLL veya ikinci hook zinciri kurulmaz.
2. Gerçek GetVersions sorgusunda yalnız tam 4.1.2 sürümü seçilir. Context
   oluşturulduktan sonra provider kimliği ve adı tekrar doğrulanır.
3. Create descriptor zinciri context ömrü boyunca sabit adreste yaşar.
4. SDK create/destroy kodu portable testlerde gerçek başlıklarla çağrılır.
5. Windows bağlayıcı DLL/device/Direct queue referanslarını tutar. Borrowed context
   kullanan adaptör tüm kaydedilmiş listeleri ya göndermiş ya iptal etmiş olmalı;
   Close bunun ardından kendi fence'iyle kuyruğu boşaltır. Başarısız fence/destroy
   kaynakları serbest bırakmaz. Bu bir oyun renderer adaptörü değildir.

## İşler
- [x] SDK sürüm seçimi, descriptor ömrü, hata/cleanup testleri RED→GREEN: 11 grup.
- [x] Windows gerçek runtime snapshot, device/queue ve fence emekliliği uygulandı.
- [x] CPU/sanitizer ve 274 birimli temiz Windows hedef derlemesi/linki başarılı.
- [x] Bağımsız inceleme: kritik/önemli bulgu yok; callback reentry ve native GPU testleri açık.
- [ ] Kullanıcının son isteği: manuel ton yaması dahil 1.4.5 tam kurulum teslimi.

Temiz derleme kaynak kimliği fca79ba287632acb345eecca429a821bc48e6ba8.
Sürüm etiketi 1.4.5 için yalnız BuildInfo/resource yeniden derlenecek; bu etiketin
başka C++ tüketicisi yok (resource.h başlık kullanım taraması doğrulandı).
Teslim kaynakta FSR altyapısını içerir; gerçek oyun renderer adaptörü henüz yok.

## İnceleme odağı
Sıfır/değişen provider sayısı, sahte 4.1.2 öneki, create sonrası sağlayıcı
değişmesi, kısmi context, destroy hatası; descriptor adreslerinin korunması;
Close sırasında henüz gönderilmemiş command list sözleşmesi; DLL ve COM
referanslarının erken bırakılmaması. Kapanış DllMain/loader lock altında yapılmaz.
