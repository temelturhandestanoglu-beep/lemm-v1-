# XeFG sahne değişimi duyarlılığı

**Varsayılan davranış korundu.** Gelişmiş menüde seçim yapılmadığında `[XeFG]` bölümüne `SceneChangeThreshold` anahtarı yazılmaz ve Intel’in eşik işlevi çağrılmaz. Özel değer seçme ve otomatiğe dönme, bir sonraki başarılı XeFG sunum zincirinde geçerli olur. Güvenilir geçiş için ayarı kaydedip oyunu yeniden başlatın. Mevcut zinciri bu amaçla yeniden oluşturmuyoruz.

## Değerin anlamı

Dalın sabitlediği [Intel SDK başlığı](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/inc/xess_fg/xefg_swapchain.h#L434-L446) `xefgSwapChainSetSceneChangeThreshold(handle, float)` için **0,0–1,0** aralığını ve **0,7** varsayılanını belgeliyor. Değer arttıkça algoritma sahne değişimini daha kolay algılıyor ve ara kare üretimini daha sık atlayabiliyor. Sıfır en düşük duyarlılığı seçiyor. Özel olarak 0,7 girmek her zaman SDK çağrısı ister. Otomatik seçim yüklü DLL’nin kendi varsayılanını korur.

Yüksek duyarlılık kesme anında iki farklı görüntünün karışmasını azaltabilir. Hızlı dönüş veya parlama sırasında yanlış algılama, akıcılık kaybı ve sunum aralıklarında dalgalanma riski var. Düşük duyarlılık gerçek kesmeleri kaçırabilir. [Intel kılavuzu](https://github.com/intel/xess/blob/8fe81bdbbaf00b3c1b733fd0d830c333dc84e6f0/doc/xess_fg_developer_guide_english.md#L883-L893) kesme ve ışınlanmada açık `resetHistory` bildirimi öneriyor. Bu sinyal, Sade 2.00, XeLL, çarpan, uyku ve FPS sınırı değiştirilmedi.

## Kapsam ve hata davranışı

[XeFG_Dx12](../../OptiScaler/framegen/xefg/XeFG_Dx12.cpp) iki oluşturma yolunda da zinciri başarıyla aldıktan ve `BeginCountSession` tamamlandıktan sonra açık seçimi bir kez iletir. Sabit ve dinamik çarpan aynı yolu kullanır. Geçici yetenek sorgusu, yalnız XeLL modu, diğer sağlayıcılar ve bağımsız yardımcı sunucular kapsam dışı. [Oyun girişini taklit eden tablo](../../OptiScaler/inputs/FG/XeFG_Inputs_Dx12.h) eşik çağrısına önceden olduğu gibi başarı döndürür. Oyun bu yoldan kullanıcı seçimini değiştiremez.

[Durum kaydı](../../OptiScaler/framegen/xefg/XeFG_SceneThreshold.h) yalnız SDK başarı döndürdüğünde uygulamayı doğrular. Simge eksikse veya işlev desteklenmiyorsa desteksiz durumu gösterilir. Diğer hata ve uyarılar başarı sayılmaz. Zincir korunur ve kare başına tekrar denenmez. Başarılı zincir bırakma işlemi durum kaydını temizler.

## CPU doğrulaması

`python -IB tests/lab222/xefg_scene.py` sabit Intel başlığını SHA-256 ile doğrular. Üretimdeki eşik uygulaması, vekil erişimi, iki oluşturma yolunun ortak bölümü, bırakma, çarpan ve geçmiş kodu geçici dizinde derlenir. GCC 14.2 ile `-O2 -ffast-math` altında geçti. DLL yerine çağrı kaydedici kullanıldı.

- Önceki `3b4cd40` oluşturma kodunda 0,9 seçimini simüle edince sıfır çağrı gözlendi. Yeni kodda aynı seçim bir, otomatik seçim sıfır çağrı üretti.
- Yalnız XeLL, farklı sağlayıcı, eksik simge, başarısız bağlam, sınır dışı değerler, sonsuz ve NaN durumlarında çağrı sayısı sıfırdı.
- 0,0 / 0,5 / 0,7 / 0,9 / 1,0 değerleri yeni zincir başına bir kez iletildi. Beş SDK hata veya uyarı dönüşü, aynı adresin yeniden kullanımı, başarısız ve başarılı bırakma, eşzamanlı menü okuması ve 10.240 karede geçmiş ile çarpan durumu denetlendi.

Gerçek SimpleIni ile `xefg_scene_config222.py` 66 kayıt ve yeniden yükleme çevrimini kapsar. Nokta ve virgül ondalıkları, boş veya hatalı giriş, çok küçük değerler, otomatiğe dönüş ve bağımsız Sade, zamanlama ve çarpan değerleri denetlenir. `menu_tr210.py` Türkçe denetimleri, gelişmiş görünürlük koşullarını ve dört SDK durumunun menüde gösterimini sınar.

Bu test Intel görüntü algoritmasını çalıştırmadı. Gerçek donanımda otomatik, 0,5 ve 0,9 ile kesme, ışınlanma, hızlı dönüş, parlama ve sabit kamera karşılaştırması gerekiyor. Sabit 2×, 3× ve dinamik modda yanlış atlama, kesme sonrası iki karede iz, sunum aralıkları ve giriş gecikmesi ölçülmedi. SDK’nın `framesPresented` sayısı tek başına kesmenin nedeni veya ekranda görülen kare sayısı için kanıt sağlamaz.
