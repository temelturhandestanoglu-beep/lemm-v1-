# 2.2.1 · Doğrudan x64 D3D9 ve D3D9Ex

2.2'de D3D9 köprüsü FG için yalnız XeFG sunum zinciri açıyordu. 2.2.1'de aynı D3D12 doğrudan komut kuyruğu, AMD son görüntü modunda da kullanılabiliyor. Buradaki kapsam 64 bit D3D9 oyunları. 32 bit oyunların ayrı konağı D3D11 köprüsünden geçiyor.

## Giriş ve yedek yol

Özel AMD sağlayıcısı kurulu olmalı. Aşağıdaki seçim başlangıçta okunur.

```ini
[FrameGen]
Enabled=true
FGInput=upscaler
FGOutput=AmdMfg

[DlssNr]
PresentWithoutUpscaler=true
```

- Pencere veya kenarlıksız pencere gerekir. Özel tam ekran ve D3D9Ex FLIPEX modlarında D3D12 sunumu açılmaz. Klasik D3D9'un sistem belleği üzerinden kopyası ve uyumlu D3D9Ex kaynaklarının paylaşımı korunur.
- Windows 11, bağdaştırıcı ve AMD sağlayıcısı için ortak başlangıç denetimi uygulanır. AMD uygun bulunmazsa oluşturma öncesinde XeFG seçilebilir. Yeni bir pencerede FG zinciri bağlanamazsa D3D9 sunumu ve varsa NR çalışmaya devam eder. Önceden DXGI flip modeliyle görüntü sunmuş aynı pencerede düz DXGI gerekebilir.
- AMD ancak oluşturulan zincir etkin FG zinciriyle aynıysa ve özel sağlayıcı bağlıysa işaretlenir. AMD bağlamı XeFG durum sorgusuna verilmez. Sunum sürerken sağlayıcı değiştirilmez.

## Kare akışı ve sınırlar

D3D9 köprüsü kopyadan sonra kılavuzları kendi üretir. Yerel D3D12 yolu aynı kareyi ikinci kez işlemez. AMD isteğinde NR kapatılıp FG açık bırakıldığında yalnız optik akış çalışır. AMD sağlayıcısı bağlıyken eski profilde `NrBackend=off` veya `none` seçilmiş olması bu akışı engellemez. Başlangıçta XeFG'ye dönen isteklerde mevcut motor koşulu korunur.

Ortak `LemmyAmd221::Feed` ekran boyutunda RG16F hareket ve sabit 0,5 değerli R32F derinlik ister. İki kabulden önce hazır işareti verilmez. Günlükteki `AMD guides 1` bu kabulü gösterir. Kaç karenin ekrana ulaştığını göstermez. Derinlik oyun geometrisinden gelmediği için örtüşmeler, hızlı kamera dönüşleri ve arayüz için gerçek oyun denemesi gerekir.

Kopya veya sunum hatası kılavuzları geçersiz kılar. Boyut değişiminde eski çift, yeniden boyutlandırma başarılı olana kadar tutulur. Aynı boyutlu Reset ve zincir kapatılırken kuyruklar denetlenir. Normal kare yoluna yeni bekleme veya hız sınırlayıcı eklenmedi. Mevcut aktarım maliyeti sürer.

## Tekrarlanabilir denetim

```bash
ASAN_OPTIONS=detect_leaks=0 python3 -B tests/lemmylevni2/dx9221.py
```

Test, üretim dosyasından sunum oluşturma, kare besleme, sorgu, hata ve kapatma işlevlerini ve ortak kılavuz kodunu alarak C++20 ile derler. D3D ve sağlayıcı çağrıları CPU üzerinde taklit edilir. 4.097 karelik dizide ek geçiş beklemesi görülmedi. Eksik çift, reddedilen kaynak, duraklama, uzun aralık, küçültülmüş pencere, boyutlandırma hatası ve yeniden deneme, kapatma hatası ve yeniden deneme, XeFG'ye dönüş ve SDK ayrımı geçti. Mevcut `check_legacy_frame_reuse` denetimi de geçti.

`194763e` sürümünde kapalı motor testi ilk etkin AMD karesinde kılavuz sunulamadığı için başarısız oldu. Düzeltmeden sonra gerçek `NrWanted` ve `NeedFlowOnly221` işlevleri ile iki motor kapatma değeri, NR anahtarının iki konumu, FG kapatma ve yeniden başlatma, eksik akıştan dönüş ve XeFG davranışı doğrulandı.

Linux'ta ASan ve UBSan açık, ptrace nedeniyle sızıntı taraması kapalıydı. Windows derlemesi, fiziksel kartta oyun çalıştırma, FPS, görüntü kalitesi ve gecikme ölçümü bu testin kapsamı dışında.
