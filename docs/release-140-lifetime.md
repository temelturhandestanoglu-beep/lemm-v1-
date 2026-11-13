# 1.4.0 — swapchain yaşam döngüsü

Bu değişiklik kaynakta doğrulanan son `Release` use-after-free hatasını, çalışmayan wrapped resize beklemesini, FG fence yanlış başarılarını ve sahipsiz COM referanslarını tüketen döngüleri giderir. E-Day kayıtları bu kusurlardan hangisinin oyunu kapattığını göstermiyor; E-Day'in çözüldüğü iddia edilmiyor.

- Son wrapper referansında `OwnedLockGuard`, nesne silinmeden önce yıkılır. Kuyruk veya menü temizliği başarısızsa wrapper'ın kendi referansları korunur; mevcut deferred collector sıfır süreli kuyruk kontrollerinden sonra temizliği yeniden dener. Menü temizliği mevcut sınırlı beklemeye girebilir; callback bütünüyle beklemesiz değildir.
- Fence kendi kuyruğundan alınan aygıtta oluşturulur. Kuyruk, fence ve event sahipliği açıktır. `UINT64_MAX`, timeout, stale event, Signal ve event-kayıt hataları tamamlanma sayılmaz. Bekleyen event/fence/queue, gerektiğinde mevcut fence tabanlı retirement yoluna aktarılır.
- Resize işlemi eski kuyrukları bekler; `ResizeBuffers1` yeni tampon kuyruklarının tamamını ancak başarılı native resize sonrasında benimser. Global son kuyruk veya aygıt başka swapchain'in tamamlanma kanıtı değildir. D3D11 passthrough D3D12 beklemesi yapmaz; bilinmeyen D3D12 kuyruk başarıya çevrilmez.
- FG resize ve replacement, bekleme/temizlik başarısızlığını döndürür. Native DXGI çağrısının HRESULT'u korunur. SpecialK/unwrapped yolunda aynı çağrı içinde iki ayrı resize yapılmaz.
- FG `Release` hook'u her çağrıda yalnız çağıranın tek referansını bırakır. GetBuffer referansları ve global borrowed wrapper referansı zorla tüketilmez; eski adresler için Release bastırılmaz. Son native Release sıfır döndürdüğünde eşleşen borrowed State işaretçileri yalnız kimlik karşılaştırmasıyla temizlenir.

## Preserve sözleşmesi ve sınırlar

`FGPreserveSwapChain=true`, provider bağlamının yeniden kullanım politikasını ve wrapper kaynaklı provider teardown'unun atlanmasını korur. Yeniden kullanılan swapchain, yeni factory çağrısının sonucuna karşılık tam bir caller referansı alır; yalnız `ResizeBuffers` yapılmışsa eski kuyruk sahipliği korunur. Gizli bir keepalive referansı eklenmez.

`FGPreserveSwapChain=false` için bilinen wrapper sahibi, tamamlanmış kendi kuyrukları sonrasında provider teardown'unu isteyebilir. Direct/unwrapped yolunda SDK'nın toplam COM sayısından son dış sahibi çıkarmak mümkün değildir. Bu yolun provider bağlamı açık replacement/provider shutdown sınırında temizlenir; oyun Release çağrısında sayıdan tahmin edilmez. Dolayısıyla bazı bağlamlar bu sınıra kadar daha uzun yaşayabilir. Evrensel sızıntısızlık iddiası yoktur.

Timeout veya Signal hatası kaynakların serbest bırakılmasına izin vermez. Aygıt kaybı da resize başarısı değildir. Tamamlanması kanıtlanamayan wrapper/context ve shutdown sırasında collector tarafından düşürülen retirement kaydı korunabilir. Yeni DllMain beklemesi veya kare başına GPU idle beklemesi eklenmedi. Native queue submission ile lifecycle çağrılarının mevcut çağıran-serileştirme sözleşmesi korunur; SDK'nın özel kuyruklarını bu helper denetlemez.

Doğrulama CPU'da üretim helper'ları ve doğrudan çıkarılan üretim kararlarıyla ASan/UBSan, mevcut Python testleri ve değişen Windows translation unit'lerinin çapraz derlemesidir. Fiziksel GPU, Windows oyunu, FPS, input latency ve gerçek görüntü kalitesi doğrulanmadı.

## Menü nesli ve COM arayüz kimliği

Ertelenmiş wrapper temizliği yalnız kendi menü neslinin retirement kaydını kullanır. A'nın temizliği B'nin FG `UpdateTarget`, `Deactivate` veya global `BeforeResize` işlemlerini çağırmaz. Eski menü kaydı ancak kendi kaynakları gerçekten temizlendiğinde tamamlanmış sayılır; adres uyuşmazlığı tamamlanma kanıtı değildir.

`Present` ve `Present1`, farklı COM arayüz adresleri kullansalar da menü sahipliği için wrapper'ın tuttuğu aynı native swapchain anahtarını (`_real`) taşır. Native çağrı kendi arayüzünden iletilir. Doğrudan DX11–DX12 ve recursive D3D10 yolları da aynı sahiplik sözleşmesini korur. Böylece Present1 sonrası son veya ertelenmiş Release canlı menü kaydını kaçırmaz; iki Present türü arasında geçiş tek başına renderer'ı yeniden kurmaz.

İç `CaptureRenderTargetGeneration` API'si HRESULT ve çıktı kaydı döndürür. Eksik sahip anahtarı `E_POINTER` üretir; hata kaynak yokluğu sayılmaz ve wrapper bırakılmaz. Başarılı yakalanan kayıt yeniden denemelerde korunur. Anahtar için ek COM referansı veya QueryInterface yapılmaz; çağıranın tuttuğu native sahiplik ve mevcut lifecycle serileştirmesi gerekir.

Bu ek düzeltme için kaydedilen hedefli native test sonucu 15 PASS, seçili Windows derlemesi üç translation unit'tir. Kurtarma öz incelemesinde ayrı COM arayüz adresleri regresyonu ASan/UBSan ile tekrar geçti. Bu sonuçlar fiziksel GPU veya E-Day doğrulaması değildir.

## Saklanan COM arayüz referansları

Ana swapchain ve reprojection sarmalayıcıları `IDXGISwapChain1–4`, factory sarmalayıcısı `IDXGIFactory1–7` için başarılı her `QueryInterface` çağrısından gelen referansı tutar. Aynı adrese dönen arayüzler de ayrı referans yükümlülükleri taşır. Ana swapchain, kuyruk tamamlanması, menü ve gerekiyorsa provider temizliği beklerken bu referansları korur. Son güvenli temizlemede her arayüz referansı bir kez bırakılır, ardından taban oluşturma referansı bırakılır. Menü sahiplik anahtarı taban swapchain'dir ve `Present1` kendi native arayüzüne iletilir.

Üretim kurucularını çalıştıran CPU testi, eski kodda taban nesne canlıyken ayrı arayüzlerin erken yıkıldığını dış yaşam döngüsü kaydıyla saptadı. Test, düzeltilen kodda çağrı iletimini ve son temizlemeyi ASan/UBSan ile denetler. Hangi sürücülerin ayrı arayüz nesneleri kullandığı ve bu kusurun E-Day kapanmasıyla ilişkisi bilinmiyor. [Microsoft COM referans sayımı](https://learn.microsoft.com/en-us/windows/win32/com/implementing-reference-counting)
