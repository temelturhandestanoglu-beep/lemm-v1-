# Lemmylevni 1.5.7 — FG ve Phantom Blade

Taban: yayımlanmış 1.5.6, d534b7083ad0b2836b5a7cc6d2436064376d9678.
Kapsam: ANR/XeMFG ara kare hataları, swapchain kararlılığı ve kullanıcının son talebiyle genel hata/stabilite taraması. NR modeli, renk, ayrıntı ve bağımsız pacing yenilikleri değiştirilmedi.

## Kodda giderilen hatalar
- DX9/DX11/DX12/GL/Vulkan son-görüntü FG yollarında geçmiş sıfırlama bilgisinin korunması. Güvensiz geçişte mevcut gerçek kareyle geçmiş tohumlanır; sağlayıcı yeniden kurulmaz. Kullanıcının FGSkipReset tercihi korunur.
- Duraklama/başarısız sunum boyunca reset isteği sağlayıcıya bağlı olarak saklanır. Yalnız doğru kare/ring/reset nesli ve başarılı FG hazırlığı + özgün Present S_OK onayı tüketir. Eski/gecikmiş, yabancı sağlayıcılı, OCCLUDED veya başarısız sunum onayı yeni reseti silemez.
- Hazırlanan derinlik yönü FG kılavuzuyla taşınır; ANR'nin ters Z verisini düz Z sanması giderildi. x86 host protokolünün near=1 verisi istenen yöne dönüştürülür.
- Native 1x optik akış, önceden dilation yapılmış hareket alanı diye tanıtılmaz. Kör bir dilation filtresi eklenmedi; SDK sürümündeki çelişkili HIGH_RES sözleşmesi araştırma notunda kayıtlıdır.
- FFX input frameID=0 geçerli ilk kare olarak kaydedilir. Oyun sayacı sıfırlanınca eski input/ring eşlemesi temizlenir; sağlayıcı sayacı geriye alınmaz.
- FFX context kendi swapchain arayüzünü tutar ve yalnız kendi COM referansını bırakır. Eski context yeni swapchain'i yok etmez. Statik DLL kapanışında yeni kayıt yapısının COM Release çağırması önlenir.
- Korunan swapchain yeni bir çağırana verilirken AddRef yapılır; ResizeBuffers başarısızsa ödünç arayüz dışarı verilmez.
- Genel reset onayı XeFG'nin gerçekten kabul ettiği kaynak seri/ring'e bağlanır. Yabancı swapchain, değişmiş kaynak nesli ve eski ring sunumu güncel reseti tüketmez.
- Post-upscale, hazırlanmış depth yönünün snapshot'ını kullanır; işlem ortasında değişen ayar geçmiş girdiyi yeniden yorumlamaz. Guide shader'ının kısmi 8x8 grupları çıkış sınırında durur.

## Kanıtın sınırı
Üretim gövdesinden çıkarılan CPU testleri gerçek kontrol/metadata davranışını çalıştırır; GPU ve SDK sınırları modellenir. Bunlar render edilmiş ara karelerin kalitesini kanıtlamaz. Windows sanal makinesinde D3D12 WARP yazılım aygıtı çalıştırıldı; fiziksel Radeon veya oyun çalıştırılmadı. Ghosting'in tamamen bittiği veya Phantom Blade'in oyunda kesin düzeldiği doğrulanmadı.

Yeni core ve düşük bellek hata düzeltmesi içeren Mochizuki runtime DLL'leri kaynaktan derlenir. x86 host/proxy, ANR/XeFG DLL'leri, modeller ve diğer bağımlılıklar hash ile sabitlenmiş 1.5.6'dan korunur; yeniden derlendi diye gösterilmez. Paket manifesti ve BUILD-INFO.json gerçek kaynak/binary kimliklerini taşır. Kurulum, yükseltme, tekrar kurulum, geri alma ve değiştirilmiş/eksik dosya reddi gerçek PowerShell ile sınanır; oyun fixture'ları çalıştırılmaz.

Araştırma ve sonraki ölçümlü adaylar: FG-1.5.7-Arastirma.md. Gerçek aynı-çift ileri/geri akış güveni ve FG'ye özel aynı-yüzey donor seçimi henüz ürün özelliği değildir. Kapalı ANR/XeFG sentezinin değiştirilmiş olduğu iddia edilmez.

## Reddedilen kalite deneyi ve kalıcı test ortamı

Derinliğe göre ikinci motion resample adayı siluet karışımını azalttı; ancak gerçek shader'ı analitik geometriye karşı çalıştıran sahneler eğik ve eğri tek yüzeylerde doğru affine hareketin bozulduğunu gösterdi. Aday varsayılan koda alınmadı. `docs/experiments/fg-depth-weighted157.hlsl` ve aynı adlı constants sidecar, yeniden üretilebilir negatif deneydir; ürün tarafından yüklenmez. `tests/test_fg_scenes_157.py --candidate` bu gerilemeyi yakalayıp başarısız olmalıdır. Varsayılan test yalnız mevcut davranışın korunmasını doğrular ve kalan siluet hatasını açık raporlar.

Kullanıcı talebiyle Windows sanal makinesinde gerçek D3D12/WARP test düzeneği eklendi. `tools/run-fg-warp157.ps1`, üretim HLSL'sini dosyadan çıkarır; cs_5_0 derleme, gerçek yazılımsal Direct3D dispatch/readback ve varsa debug-layer kayıtlarını üretir. Çalıştırma sonucu ayrı kanıttır: dosyanın bulunması testin geçtiği anlamına gelmez. WARP, fiziksel Radeon sürücüsü/oyun veya kapalı ANR/XeFG interpolator testi değildir.

## Genel stabilite turunda tekrarlanan ve düzeltilen hatalar

- Streamline factory tespiti zaten QueryInterface referansını dengeliyordu. Üç çağırandaki ikinci Release kaldırıldı; factory'nin erken yok edilmesi önlenir.
- FFX yeni context'i, başka HWND'deki mevcut FG sağlayıcısına yanlışlıkla bağlayamıyor. Başarılı normal swapchain fallback'i FG olarak benimsenemiyorsa yalnız bu çağrının creation referansı bırakılıp çıkış null yapılır; eski aktif context korunur.
- Mochizuki queue registry'si büyürken bellek ayırma başarısızlığında geçici Producer ve registry kopyasının COM referansları sızıyordu. Kapasite kopyalamadan önce ayrılır; geçici sahip exception yolunda da bırakılır. NR model/görüntü işlemi değiştirilmez.
- x86 kurulum doğrulayıcısı, tekrar kullanılan gerçek 1.5.6 helper'ın orijinal build/kaynak/binary/paket kimliklerini açık pin ile doğrular. Keyfi yeni hash kabul edilmez.
- Aynı dosyalarla tekrar kurulum, son gerçek yükseltmenin geri alma işlemini boş işlemle örtmez. Ayrı PowerShell oturumlarında model kaynağı, bileşen ve varlık kayıtlarının JSON alan/dosya sırası değişse de değerleri aynıysa önceki baytlar korunur; gerçek model/kaynak/sürüm/boyut değişikliği yeni kayıt üretir. Varlık kaydının components_sha256 bağı korunan gerçek bileşen dosyasından hesaplanır.
- DX11 köprüsünün son dış referansı bırakıldığında GPU kopyası tamamlanmamışsa bütün wrapper kaynakları tutulur. Bekleyen emeklilik sırasında yeni FG context oluşturulmaz ve özel busy sonucu normal factory fallback tarafından yutulmaz. Başarılı yeni swapchain eski wrapper'dan ayrılır; eski wrapper yeni menü/derinlik takibini temizlemez. Kanıtlanamayan SDK sahipliği veya başarısız SDK emekliliğinde kaynaklar zorla serbest bırakılmaz. Bu terminal hata yolu için sınırsız yeniden oluşturma iddiası yoktur.

## Çalıştırılmış Windows kanıtı

GitHub Actions: https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/43527622614

`docs/validation157/windows-warp-results.json`: Microsoft Basic Render Driver (WARP), gerçek D3DCompile cs_5_0, üç shader derlemesi, 23 dispatch/readback. 11 üretim vakası ve 11 önceki shader karşılaştırması geçti. Eğik yüzey hareketini bozan deneysel aday 16 uyuşmazlıkla reddedildi. Debug layer ve info queue etkindi; D3D12 debug hatası raporlanmadı.

CI checkout'u CRLF, yerel kaynak LF kullandığı için ham dosya hashleri farklıdır. `windows-warp-equivalence.json`, bu satır sonu dönüşümünden sonra kaynak ve shader'ın birebir aynı olduğunu doğrular; kaynak/çıktı hashleri saklanır. Bu kanıt yalnız test edilen shader ve yazılım D3D12 yolu içindir; ANR/XeFG motor sentezi, gerçek oyun veya fiziksel GPU başarısı değildir.
