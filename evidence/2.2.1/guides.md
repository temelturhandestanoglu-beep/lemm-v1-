# 2.2.1 · AMD MFG için son görüntüden hareket ve derinlik

Temel sürüm `8c747e7a8a5c932aa93c804cdf5f04defe63a5f1`. 2.2'de D3D11 köprüsü ve yerel D3D12 sunumu, son görüntüden üretilen hareketi yalnız XeFG, DLSS-G ve OpenFG için etiketliyordu. İlk denetim AMD giriş bağlantısını bulamadı.

## Kapsam

`OptiScaler/dlssnr/AmdFinalGuides221.h` yalnız FSRFG çıkışı, başlangıçta seçilmiş AMD son görüntü modu, bağlı özel AMD sağlayıcısı ve Upscaler girişi birlikte etkinse çalışır. Oyunun gerçek yükselticisi çalışıyorsa mevcut giriş yolunu korur.

- D3D11 köprüsü, ortak yüzey kopyası sunum kuyruğunda sıralandıktan sonra ve D3D12 sunumundan önce kılavuzları hazırlar. D3D11 köprüsünü kullanan eski oyun konakları aynı noktadan geçer.
- Yerel D3D12 yolunda iş, `FGHooks::FGPresent` içinde `FinalImageFrameGen` çağrısında yapılır. D3D11 veya D3D9 köprüsü kareyi hazırlamışsa yerel yol ikinci kez çalışmaz.
- Doğrudan x64 D3D9 köprüsü aynı `Feed` işlevini kendi kopya ve NR kaydından sonra çağırır.
- Görüntü güç ayarı, NR shader'ları, XeFG zamanlaması ve mevcut sunum sınırlayıcıları değiştirilmedi. AMD girişi `SpaceFrameGeneration`, yeni bir bekleme veya ikinci bir FFX dispatch çağrısı eklemez.

`AmdPresentExperimental::Render` optik akış geçerli olduğunda kılavuzları döndürür. NR kapalı ve FG açıkken yalnız hareket ve derinlik hazırlanır. Hareket tam ekran çözünürlüğünde RG16F piksel vektörleridir. R32F derinlik, oyun derinliği bulunmayan bu yollarda 0,5 değerli sentetik düzlemdir. Kamera için 0,1–1000 aralığı ve 90° dikey açı kullanılır. Gerçek geometri ve perde arkasındaki nesneler bu girdiden geri kazanılamaz.

Önceki kurulumdan kalan `[DlssNr] NrBackend=off` ya da `none` seçimi korunur. AMD son görüntü modunda `Enabled=true` kalsa bile NR motoru yüklenmez. Geçerli hareket ve derinlik varsa FG çalışabilir. FG de kapalıysa kılavuz hesaplanmaz.

## Sıra ve geçersiz kareler

`StartNewFrame` geçerli çift geldiğinde bir kez çağrılır. Sağlayıcı ısınırken sayaç ilerler. Kare aralığı 1–100 ms ile sınırlandırılır. Veri yoksa veya geçersizse 1000/60 ms kullanılır. D3D11 köprüsü önceki sunum dönüşünden geçen süreyi, yerel D3D12 girişi gerçek kaynak sunumlarının aralığını kullanır.

`EvaluateState` ardından etkin sağlayıcıya `DisplayResolutionMVs`, birim hareket ölçeği, sıfır jitter ve tam ekran alanı iletilir. Kaynakların biçimi, boyutu, doku tipi, örnek sayısı, mip sayısı ve shader erişimi denetlenir. Hareket ve derinlik aynı karede `COMMON` ve `UntilPresent` olarak işaretlenir. `amdGuides221` ancak iki kabulden sonra doğru olur. Hazırlama ve üretim çağrıları sağlayıcının kendi `Present → Dispatch` yolundadır.

İlk geçerli kare, sahne kesilmesi, boyut değişimi, 250 ms ve üzeri boşluk, geçersiz süre veya eksik giriş sonrası dönüş geçmişi sıfırlar. Kararlı karelerde geçmiş korunur. Isınma, görünmez pencere, eksik veya reddedilen girdiler ve kapalı FG ile üretim yapılmaz. Önceki karenin kılavuzları yeni kareye aktarılmaz.

## Doğrulama

`python3 -B tests/lemmylevni2/guides221.py` üretim işlevlerini C++20 ile derler. CPU taklitleri sağlayıcının durumunu, çağrı sırasını, kaynakları ve zaman değerlerini denetler.

| Denetim | Sonuç |
|---|---|
| Yönlendirme koşullarının 16 birleşimi | Tek uygun birleşim |
| Yerel D3D12 ve D3D11 köprüsü | İki yol geçti |
| Eksik kaynağın, biçimin, boyutun ve erişimin bozulduğu 16 durum | Üretim yapılmadı |
| Duraklama, boyut, kesme, geri dönüş, etkinleştirme, kısmi ret ve zaman sınırları | Geçti |
| `NrBackend=off` ve `none`, NR ile FG anahtarları, eksik akış ve geri dönüş | İki yolda da NR yüklemeden kılavuz üretildi |
| 65.536 karelik dizi dahil testin toplamı | 65.608 başlangıç, 65.596 kabul edilmiş çift, 123 kapatma |

`194763e` üzerinde yeni kapalı motor senaryosu, geçerli kılavuz çifti sağlayıcıya ulaşmadığı için başarısız oldu. Düzeltmeden sonra test gerçek `ParseKind`, `PresentRuntimeSupported` ve `PresentExperimental.h` içindeki ilk kare motor oluşturma koşulunu da çalıştırdı. Fiziksel GPU ve model çağrıları CPU testinde taklit edildi.

`legacy221`, `finaldispatch221`, `queues22`, `windows22` ve `auto_cont217` ayrıca geçti. Linux'ta adres ve tanımsız davranış tarayıcıları etkin, ptrace nedeniyle sızıntı taraması bu yerel çalıştırmalarda kapalıydı. Windows derleyicisi, fiziksel AMD kartı ve gerçek oyunla çalışma bu denetimlerin dışında. Bu sayılar üretilmiş fiziksel kare sayısı, görüntü kalitesi ya da gecikme ölçümü olarak yorumlanamaz.
