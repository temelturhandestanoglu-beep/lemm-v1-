# FSR 1.4.1 SDK kayıt bağlantısı
> Uygulama: executing-plans; son bağımsız kod incelemesi.
## Hedef ve kapsam
Önceki FSR-DEVAM.md'deki resmî runtime bağlama adımının komut kayıt bölümünü uygulamak.
Bu teslim gerçek renderer adaptörü, kuyruk gönderimi veya fiziksel oyun doğrulaması değildir.
Mevcut final-image gözlemi bu yeni işlevi çağırmayacak.
## Tasarım
Yeni sdk_dispatch141.hpp/.cpp, doğrulanmış Frame + kaynak bağlarını AMD'nin gerçek
ffxDispatchDescUpscale yapısına dönüştürür; gerçek PfnFfxQuery ile kullanılan
bağlamın FSR 4.1.2 olduğunu sorgular ve gerçek PfnFfxDispatch çağrısını yapar.
Kaynak/adres/cihaz/kuyruk/biçim/boyut eşleşmesi, HUD ve float daraltma denetlenir.
SDK çağrısı başarısı yalnız komut kaydıdır. GPU tamamlama, sunum ve Controller::commit
bu katmanda gerçekleşmez. Kaynak tutma/barrier/fence ve context yaratma adaptörün
ayrı zorunlu sözleşmesidir; bağımsız bir kayıt yardımcı işlevi bunları üstlenmez.
SDK v2.4.0 başlıkları ayrı vendor dizininde sabitlenir; mevcut native FFX/XeMFG başlıkları değişmez.
## Kısıtlar
1.4.1 + nr-tone1 kaynakları korunur. Yeni FG yok; XeMFG/Mochi/MFG Unlocker değişmez.
4.1.1/3.x/kanıtsız sürüm sessizce 4.1.2 kabul edilmez. Yerel/Unknown sahiplikte dispatch yok.
Hareket tahmini gerçek nesne MV'si sayılmaz. Son görüntüden render boyutu türetilmez.
## İşler
- [x] 7771 dosyalık taban manifesti, ton yaması ve 93 C++ kontrolü doğrulandı.
- [x] RED: Geçerli sahne gerçek SDK sınırına tam parametreleri geçirir; eski kodda işlev yok.
- [x] GREEN: SDK kayıt işlevi ve gerçek D3D12 nesnelerini bağlayan dar wrapper.
- [x] Negatif durumlar: native/unknown, sahte/eksik kaynak, wrong device/queue, format,
       HUD, overflow/underflow, stale frame, sürüm sorgusu/dispatch hatası, alias, bağlam boyutu.
- [x] C++ CPU ve sanitizer; Windows hedef yeni birimleri derle; mevcut FSR regresyonu.
- [x] Bağımsız inceleme ve düzeltmeler; Windows max makrosu giderildi.
- [x] Tam DLL linki: 271 birim; max makro düzeltmesi ve BuildInfo yeniden derlenerek tamamlandı.

Kaynak arşivi, yeniden kurma kontrolü ve dosya karmaları teslimdeki
DOGRULAMA.json / DOSYA-SHA256.json dosyalarında tutulur. Oyun/GPU doğrulaması açık.
## İnceleme odağı
Borrowed GPU nesneleri kayıt sonrasında yaşamaya devam etmeli; başarı GPU tamamlanması değil.
Frame kanıtları gerçek adaptörden gelmeli; bu fonksiyon güven sınırı değil.
D3D12 kaynakları gerçek GetDesc/GetDevice ile okunmalı; metadata kendiliğinden güvenilir değil.
SDK ve uygulama renk/depth/motion convention eşleşmeli.
Sunum sonucu alınmadan temporal geçmiş ilerlememeli.

