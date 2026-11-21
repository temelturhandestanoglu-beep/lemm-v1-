# XeFG host geçişi geri dönüş bütünlüğü

## Amaç ve kapsam

Mustafa'nın Lemmylevni çalışmasına devam etme talebi kapsamında, 2.2.0 candidate.1 tabanı `6746634143d6690866a6d5a352a854d1686fe65a` üzerinde bulunan iki bağlı geri dönüş kusurunu düzelt. XeFG SDK kapanışı reddederken eski swapchain yeniden elde edilebiliyorsa `Kept` sonucu gerçekten çalışabilir eski sağlayıcıyı korumalıdır. Yeni özellik, bağımlılık/sürüm değişikliği ve ürün paketi yayımlama bu işte yoktur.

## Bulgu

- `ResetHostFGHooks()` eski hook'ları sökerken `fgIdleQueues` ve `fgQueueOwner` kayıtlarını siliyor. Başarısız SDK kapatma sonrasında `SetFGSwapchain()` yalnız hook ve State kaydını geri getiriyor. Sonraki resize `WaitForFGOwner()` içinde `E_NOINTERFACE` alabiliyor.
- `DestroySwapchainContext()` SDK onayından önce `ResetPublishedState()` çağırıyor. Başarısız/yapılmamış destroy canlı bağlamı bırakırken `_presentOwnerIdentity` ve kapasite bilgisini siliyor. Eski kaynak yeni Present hazırlığına kabul edilmeyebiliyor.

## Davranış sözleşmesi

1. Başarısız XeFG kapatma + aynı eski swapchain'in başarılı yeniden edinimi, eski yaratma kuyruğunu ve önceki başarılı ResizeBuffers1'den gelen bütün kuyrukları güçlü sahiplikleriyle korur. Geçiş `Kept` diyorsa sonraki resize gerçek native HRESULT'a ulaşabilmelidir.
2. Kapanış sırasında swapchain'e yeni uzun ömürlü COM referansı tutulmaz. Hook/queue kaydı canlı SDK bağlamı ve eski COM kimliğiyle eşleşmeli; null/farklı swapchain, eksik getter veya başarısız hook geri bağlama güvenli native fallback'e gider. Eski kuyruklar farklı swapchain'e bağlanmaz.
3. Başarısız/yapılmamış destroy canlı bağlamın kaynak kimliğini, kabul edilmiş kapasitesini ve başlatma kurallarını kaybetmez. Geçiş öncesi hazırlanmış kareler ve gecikmiş biletler yeni dönemin geçerli karesi sayılamaz. Başarılı destroy eski bağlam anahtarı altında metadata ve kaynakları yalnız bir defa temizler.
4. Hook sökme reddi, SDK destroy başarısı, sonradan başarılı tekrar deneme, başarısız tekrar edinim ve önceden değiştirilmiş ResizeBuffers1 kuyrukları kapsanır. Başka sağlayıcı ve mevcut terminal fallback davranışı korunur.
5. Geçmiş ürün/kanıt dosyaları, pinli bağımlılıklar, özel Daniel host/model ve kullanıcı ayarları değiştirilmez. Yeni kanıt CPU/controlled SDK veya PE çapraz derleme ise açıkça böyle etiketlenir. Gerçek RX 9070 XT/Windows oyunu kabulü açık kalır.

## Uygulama sınırı

Değişiklikler FG_Hooks, Dx11wDx12SC host geçişi, XeFG durum temizliği ve bunları doğrudan sınayan testlerle sınırlıdır. Kuyruk sahipliği için küçük bir geçici kayıt kullanılabilir; bütün Present mimarisi veya COM modeli yeniden tasarlanmaz. Semantik test, gerçek üretim gövdelerini kullanmalı; yalnız test double'ının davranışını doğrulamak yeterli değildir.
