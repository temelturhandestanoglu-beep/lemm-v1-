# Aynı karede oyun, ham NR ve son görüntü

**Insert → NR → Model → Lemmylevni görüntü koruması (eski oyunlar) → Karşılaştırma için tek kare kaydet** düğmesine bir kez basın. Kaydetme tamamlandığında durum bilgisi düğmenin altında görünür. Dosya Gezgini'nde `%LOCALAPPDATA%\Lemmylevni\Kareler` yolunu açın. En yeni tarihli klasördeki `karsilastir.html` dosyası tarayıcıda çalışır. İnternet veya başka bir uygulama kurulumu gerekmez.

**Oyun**, **Ham NR** ve **Sonuç** seçenekleri aynı konumdaki görüntüyü değiştirir. Tam boyut kutusu görüntüyü pencereye sığdırma işlemini kapatır. Üç dosya da kayıpsız 24 bit RGB BMP olarak ayrı açılabilir.

| Dosya | İçerik |
|---|---|
| `oyun.bmp` | Oyundan alınan, NR öncesi renk |
| `nr.bmp` | Mochizuki çıktısı, son sabitleyici ve görüntü korumasından önce |
| `sonuc.bmp` | Görüntü koruması ve 8 bite yuvarlama sonrasında oyun tamponu, OptiScaler menüsü ve kare üretiminden önce |

Sayfadaki tablo, **oyunun kendi parlaklığına göre** pikselleri üçe ayırır. Gölgeler 32 ve altı, parlaklar 192 ve üstü, diğerleri orta tonlardır. Her grupta NR ve sonucun oyundan ortalama farkı 0–255 ölçeğinde verilir. Parlaklık katsayıları 0,2126 / 0,7152 / 0,0722. Günlükteki LemmySDR satırı örnekleme yapar. Bu tablo tüm pikselleri kullanır. Sabitleyici açıksa onun etkisi de Ham NR ve Sonuç arasındaki farka dahildir. Kaynak görüntü de işlenmiş sonuç da aynı oyunun tek bir anına aittir.

## Sınırlar ve kaynak kullanımı

- Yükseltmesiz Mochizuki, 8 bit SDR RGBA veya BGRA ve aynı zamana ait görüntüler gerekir. Foveation, zorla Present, etkin bir yükseltici, gecikmiş kare verebilen çift yönlü Frame Reuse, NR yanıtı olmayan kare ve 10 bit/HDR kapsam dışında. Uygun olmayan isteği atlar. Oyun ayarı değiştirmez.
- İstek tek kullanımlıktır. İki saniye içinde işleme alınmazsa düşer. Dosya yazma sürerken ikinci bir iş başlatılmaz. Oyun içindeki HUD ve sohbet görüntüde bulunabilir. Dosyalar yerelde kalır. İstenmedikçe görüntü kaydı yapılmaz.
- Üç kopya aynı komut listesinde, NR zaman damgasından sonra kaydedilir. Var olan GPU tamamlanma işareti kontrol edilir. Ek bekleme, sinyal veya kuyruk yoktur. Arka plan iş parçacığı yalnız okuma tamponunu ve işlem boyunca modül referansını tutar. Kaybolan aygıttan veri okunmaz.
- Mochizuki bir ağ hatasında oyun görüntüsünü doğrudan geri verebilir. Yalnız istek yapılan karede son kabul edilen model ayarı ve ağ çağrısının hata bilgisi denetlenir. Model etkisi kapalıysa veya doğrulanamıyorsa oyun kaynağı ham NR diye kaydedilmez. Ağ çıktısı doğrulanamazsa GPU kopyası bittikten sonra tampon bırakılır ve hiçbir dosya yazılmaz.
- Komut listesi gönderilmeden yakalama kesilirse tampon hemen bırakılır. Gönderim başladıktan sonra GPU tamamlanma sinyali kurulamazsa istek hata ile kapanır. Bu durumda canlı aygıtın hâlâ kullanabileceği tampon, durmuş bağlamda aygıt kaybı doğrulanana veya süreç kapanana kadar tutulur.
- Tek yakalamada 1440p için yaklaşık 42 MiB, 4K için 95 MiB geçici okuma tamponu kullanılır. Üst sınır 128 MiB. Diskte sırasıyla yaklaşık 32 veya 71 MiB gerekir. Kayıt başlatıldığı karede ek kopya maliyeti vardır. Oturum aniden kapanırsa dosyalar eksik kalabilir. Eski klasörlerin üzerine yazılmaz.
- `tests/lemmylevni2/capture216.py` sahte aygıt ve ağla başarısız aktarımı, kayıp cihazı ve NR yerine kaynak görüntü dönmesini sınar. Ayrıca seçim koşullarını, istek süresini, kanal ve satır düzenini, dolgu baytlarını, parlaklık gruplarını ve klasör çakışmasını denetler. `tests/capture216_warp.cpp` gerçek D3D12 okuma yolunu sentetik 643×367 ve 3840×2160 dokularla sınar. Bu testler RX 9070 XT oyun ölçümü sağlamaz.
