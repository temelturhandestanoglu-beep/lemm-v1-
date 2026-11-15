# Lemmylevni 1.6.4 R1 — tam ana paket

Yeni kurulum ve mevcut kurulumu yükseltmek için ZIP'in tamamını kullan. Bu tam paket R4'ün F5 kurtarma davranışını korur. Paket sürümü `1.6.4`, ürün etiketi `1.6.4-lemmylevni`, derleme kimliği `R1` olur.

1. Oyunu ve ona bağlı OptiScaler işlemlerini kapat. ZIP'in tamamını bir klasöre çıkar.
2. `KUR.bat` dosyasını çalıştır ve oyunun ana EXE dosyasını seç. Black Flag için `AC4BFSP.exe` seçilir. Mevcut kurulumu yükseltirken aynı modla devam et.
3. Oyunda menünün sol üstünde `Lemmylevni 1.6.4` görünür. ANR ve XeFG seçimi mevcut menüden yapılır.
4. Önceki kuruluma dönmek için oyunu kapatıp `GERI-AL.bat`; tam kaldırma için `KALDIR.bat` kullan.

Komut satırı:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target "D:\Oyunlar\Black Flag\AC4BFSP.exe" -Action install -Mode auto
```

32 bit oyunun D3D9, DXGI veya OpenGL proxy DLL'i oyun köküne; x64 yardımcı host, çekirdek ve çalışma dosyaları `OptiScaler64` klasörüne yerleşir. Kurucu seçilen EXE ve mimariyi doğrular. Mevcut INI, ANR INI, kullanıcı model dosyaları ve ilgisiz oyun dosyaları yükseltme ve geri almada korunur. Eksilmiş paket çalışma dosyalarını onarmak için aynı paketle `KUR.bat` yeniden çalıştırılır. Kaldırma, mevcut ilk kurulum snapshot'ı politikasını uygular.

## Bu sürümde

- R4'te çalışan F5 kurtarma shader'ı ve reset politikası korunur. FG/NR algoritmaları, model seçimi, model ağırlıkları ve varsayılanlar değiştirilmez.
- Optimize klasik FP8 ağının tanılama kimliği mevcut `CLASSIC=2` ailesinde bildirilir; gerçek INT4 kimliği `4` kalır. Ağ seçimi, geçiş sayısı ve ABI yerleşimi değişmez.
- `SONUC.txt`, XeFG SDK hata ve uyarı sayılarını ayrı yazar. JSON alanları, özgün `InvalidMotion`, onarım sayaçları, bilinmeyen gruplar ve temiz test kabul koşulları korunur.
- Çekirdek, x64 host, üç x86 proxy ve Mochizuki NR runtime aynı nihai temiz commit'ten yeniden derlenir. ANR B18'in 21 dosyalı seti, shader/model/ACO/RenoDX varlıkları korunur. Derleme kimlikleri ve tam kaynak listeleri pakette bulunur.

CoD2 için kullanıcı R4'te `Interleaved=3/Fast=0` durumunda düşük FPS gördüğünü, ardından **Fast Passes** seçimine geçince düzeldiğini bildirdi. CoD2'de bu belirti varsa Fast Passes seçimini dene. Yeni Fast oturumunun günlüğü olmadığı için bu gözlemden bir FPS yüzdesi veya diğer oyunlar için başarı sonucu çıkarılmaz. Yükseltme mevcut kullanıcı ayarını korur; global varsayılan değiştirilmez.

R4'ün Black Flag/RX 9070 XT oyun gözlemi tarihsel kanıttır. Yeni 1.6.4 ikililerinin fiziksel oyunda sınandığı, belirli FPS kazancı sağladığı veya sıfır ghosting verdiği söylenmez.

## Oyun testi ve rapor

1. Oyunu aç, sağlayıcıyı (XeFG veya ANR), F5 ve görüntü ayarlarını seç. Oynanabilir sahnede yükleme bittikten sonra başla.
2. Gelişmiş menüdeki `Türkçe tanılama raporu` alanında `Oyun testini başlat` düğmesine bas.
3. Menüyü kapat. En az 60 saniye, tercihen 2–3 dakika sorunun yaşandığı sahnede oyna. Sağlayıcıyı, FG/F5/NR durumunu ve XeFG çarpanını test sırasında değiştirme; diğer görüntü ayarlarını da sabit tut.
4. Menüye dönüp `Testi bitir ve sonucu yaz` düğmesine bas. Bu işlem ölçüm toplamlarını dondurur ve yerel tanılama ZIP'ini oluşturur.
5. Önce `SONUC.txt` dosyasını oku. İnceleme için ZIP'in tamamını paylaş; `Rapor.json` ve günlükler ayrıntılı kanıttır. Dosya kendiliğinden gönderilmez.
6. Diğer sağlayıcı veya NR modu için ayrı bir test başlat. Aynı sahne, çözünürlük ve ayarları kullan.

32 bit kurulumda rapor genellikle `OptiScaler64/Lemmylevni-Raporlar` altında oluşur. Geçerli yol menüde gösterilendir; normal x64 kurulumda çekirdek DLL'in yanındadır. ZIP yazımı başarısız olursa tamamlanan ölçüm bellekte tutulur; oyunu kapatmadan raporu yeniden oluşturabilirsin.

Kısa, yarıda kesilmiş, ayarları değişmiş veya kanıtı eksik test olumlu temiz sonuç olarak gösterilmez. SDK sunum FPS'si bağımsız ekran tarama ölçümü değildir. ANR SDK FPS'si kaynak FPS'ye bölünerek kesin ara kare sayısı çıkarılmaz. `InvalidMotion` ile resetin aynı kayıtta bulunması tek başına nedensellik kanıtı değildir. SDK hataları/uyarıları ve bilinmeyen gruplar ayrıca değerlendirilir.

Otomatik son-kare kaydı varsayılan olarak açıktır; en fazla son 512 kareyi ve bir düşüş olayını tutar. Bütün test sayaçları bu halkadan ayrıdır. CPU bekleme süresi GPU çalışma süresi olarak yorumlanmaz.

`OLCUM.md` kapsamı; `BUILD-INFO.json`, `TEST-SONUCLARI.json`, `evidence/1.6.4/` ve `installer/release-manifest.json` kaynak ve dosya kimliklerini açıklar. R3 belgeleri `Tarihsel/1.6.3/` altında, daha eski geçmiş kendi dizininde korunur.
