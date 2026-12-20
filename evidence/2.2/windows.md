# 2.2 · Streamline ve pencere başına menü davranışı

Karşılaştırma kaynağı [2.1.17, 51c9e0a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/51c9e0a75cec923a9ffc1da4ad832c0cd858244f). Aşağıdaki sonuçlar Windows sürücüsü ve eklenti kullanmayan yerel işlemci testlerinden elde edildi.

## Tekrarlanan dört hata

| Yol | 2.1.17 davranışı | 2.2 denetimi |
|---|---|---|
| Streamline | İkinci çağırıcı ilk başlatma bitmeden aynı işi başlatabildi. | Aynı anda tek yükleyici ve tek başlatma, başarılı başlatmadan sonra yalnız başarısız aygıt bağlamasını yeniden deneme |
| D3D11 oluşturma | 2 × 2 dışında küçük yüzeyler yakalanabildi. Gerçek oyun 0 × 0 istiyorsa ekran ölçüsü sıfır kalabildi. | DXGI ile aynı 100 piksel eşiği, gerçek pencerenin ve oluşturulmuş yüzeyin boyutu, çağıranın özgün isteğini koruma |
| DX menü | İki farklı pencere sırayla görüntü sunduğunda her biri menüyü yeniden kurabildi. | Görünür FG penceresine öncelik, mevcut pencere kapanınca veya gizlenince devir |
| DX12 menü komut alanı | Eski bir sinyal uyandırdıktan sonra hedef tamamlanmadan alan yeniden kullanılabildi. | Hedefe ulaşana kadar aynı süre sınırı içinde yeniden denetim, aygıt kaybında yeniden kullanımı reddetme |

[Streamline başlatması](../../OptiScaler/proxies/Streamline_Proxy.h) tam olarak çözümlenmiş modülü yayımlar. Eklenti aynı iş parçacığında başlatmayı tekrar isterse iç çağrı başarısız döner. Başka iş parçacığındaki başlatma çakışmasında kilit edinme süresi iki saniye ile sınırlıdır. Başlatılmış D3D12 yolu tekrar bu kilidi almaz. Geçerli bir başlatmanın ardından aygıt bağlanamıyorsa seçim aynı API'de kalır.

[D3D11](../../OptiScaler/hooks/D3D11_Hooks.cpp) için otomatik boyutun sınıflandırılmasında var olan [DXGI yordamı](../../OptiScaler/hooks/DxgiSwapchainSizing.h) kullanılıyor. Yardımcı bir pencerenin oluşturulması sırasında diğer iş parçacıklarının aygıt ve fabrika yakalaması kapanmıyor. İsteğe bağlı aygıt çıkışı boşsa işaretçi okunmuyor.

[Menü](../../OptiScaler/menu/menu_overlay_dx.cpp) pencere kararını NR ve ekran yakalama adımlarından sonra, aygıtı ve ImGui durumunu değiştirmeden önce verir. Önceki DX12 çizimi sürüyorsa pencere devrini sonraki sunuma erteler. [Ortak bekleme yordamı](../../OptiScaler/hooks/Fence22.h) yalnız yeniden kullanılacak menü komut alanının mevcut denetiminde devreye girer. Kare çarpanı, gecikme ayarları, VSync ve 2,00 görüntü ayarı değiştirilmedi.

## Doğrulama

[windows22.py](../../tests/lemmylevni2/windows22.py) üretimdeki C++ yordamlarını ayıklayarak Linux üzerinde GCC, AddressSanitizer ve UndefinedBehaviorSanitizer ile derler. Yerel ortamda LeakSanitizer işlem izleme kısıtı nedeniyle çalışmadığından yalnız yerel koşuda `ASAN_OPTIONS=detect_leaks=0` kullanıldı. Test betiği CI ortamında bu ayarı uygulamaz.

- Eski kaynağın ayrı bir dizine çıkarılmış dosyalarında aynı testin başlatma, boyut, pencere ve bekleme gruplarının dördü de beklendiği gibi başarısız oldu.
- Düzeltilen sürümde üç ardışık koşu geçti. Her koşuda 512 eşzamanlı başlangıç, farklı API kullanan 128 çağrı çifti, iç içe çağrı, yeniden deneme ve ikinci aygıt istisnası kontrol edildi.
- 196 doku ve pencere birleşimi, ayrı iş parçacıkları, 2 milyon pencere sahipliği kararı, gizli ve kapalı pencere, UWP istisnası ve altı DX12 menü bekleme durumu sınandı.
- İlgili geçmiş kontrollerden `streamline_cronos.py`, `menu_pages.py`, `rect217.py`, `input217.py`, `xell217.py`, `xefg_al2_217.py`, `projection217.py` ve `menu_tr210.py` geçti.

Tekrar çalıştırmak için depo kökünde `python3 -I -B tests/lemmylevni2/windows22.py` yeterlidir. Eski davranışı tekrarlamak için komutun sonuna 2.1.17 kaynak dizini eklenebilir. Yükleyici, aygıt, pencere, eklenti ve GPU sinyalleri test ikizleridir. Bu deneyler gerçek bir oyun oturumunda FPS, fiziksel giriş gecikmesi veya pencere geçiş kalitesini ölçmez.
