# Candidate.4 birleşik kaynak incelemesi

**Kaynağın dondurulması kabul edildi.** İncelenen revizyon `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`, değişmez candidate.3 tabanı `7b63c219e046db6ba07d78cfc6395f727526dff4`. Açık kritik, önemli veya küçük bulgu yok.

## FG24-INT-1 kapandı

Reddedilen `b4610141a8ff1448be442df6a1d885ac69f917f2` sürümüne göre tek üretim değişikliği `DLSSG_Dx12::EvaluateStateUnderLock` içinde. Daniel için ham ve etkin FG kapalıyken, normal değerlendirmeye girilemeyen dal artık tutulan rehberlerin ve bekleyen formatın mevcut güvenli kapatma yordamına ulaşmasını sağlıyor.

İlk ret kararındaki bağımsız tekrar betiğini değiştirmeden hem candidate.3 hem de incelenen son revizyonda yeniden çalıştırdım. İki vaka için iki sürümün sayımları birebir eşleşti.

| 121 kabul edilen sunum | Candidate.3 ve son candidate.4 sonucu |
|---|---|
| Rehber tutulurken geç gelen kalıcı Daniel hatası | Bir kuyruk beklemesi, bir tam Off, bir SDK kaynak bırakma. Rehber tutma sonlandı. |
| Format beklenirken geç gelen kalıcı Daniel hatası | Bir tam Off, format beklemesi temizlendi. SDK kapalı kaldı. |

Yeni kaynak denetimleri, kuyruk beklemesi reddedildiğinde rehberlerin korunmasını ve daha sonraki başarılı beklemede bırakılmasını da doğruladı. Reddedilen tam Off, format beklemesini korudu ve sunumu engelledi. Başarılı yeniden deneme formatı temizledi. Çalışma zamanı yokken kapatma isteği beklemede kaldı. Yalnız yerel swapchain yokken kullanılabilir SDK tam Off aldı. Her iki durumda bağlam geri geldiğinde kapanış tamamlandı.

Sağlıklı DX11 köprüsü, native D3D12 ve D3D9 köprüsünde ilk kapalı kare bir DLSSG ve bir Reflex Off gönderdi. İzleyen 120 kare ek Off göndermedi ve oyunun sonradan açtığı Reflex korundu.

## Kapsam ve kanıtlar

Önceki kapsam incelemesi derinlik sahipliği ve örneklemeyi, Daniel tam Off ve kaynak bırakma sözleşmesini, FSR komut/kabul ömrünü, Vulkan/XeLL güvenliğini, mevcut test koşullarını, candidate.3 installer dosya kimliklerini ve performans iddialarının sınırlarını içeriyor. Bu kapanışta düzeltme farkı, sekiz yeni vaka, fixture bildirimi ve üç belge açıklaması denetlendi. İlk ret raporu ve ilk karşılaştırma sırasıyla `review-integrated-rejected-b461014/` ve `review-integrated-repro/` altında korunuyor. Yeni bağımsız tekrar `review-integrated-closure-repro/` altında.

Son revizyondaki üç gerçek workflow adımının betikleri, çıkış kodları ve günlük özetleri doğrulandı. Derinlik 43/43, Daniel 71/71 ve FSR 41/41 geçti. Sekiz yeni Daniel vakasının tamamı eski görev revizyonunda başarısız olmuştu. Dosya ve kaynak kimlikleri `review-integrated.json` içinde.

Dondurma sonrasında tam CPU iş akışı, altı Windows PE derlemesi, son SM5 derlemesi, çevrimdışı kaynak geri yükleme, gerçek C3 yükseltme/kurulum matrisi, bağımsız paket denetimi ve teslim kayıtları bekliyor. Fiziksel GPU, FPS, giriş gecikmesi veya görüntü kalitesi ölçülmedi.
