# Lemmylevni 1.6.3 R2 — tam ana paket

Yeni kurulum, mevcut 1.6.2 kurulumu veya ilk 1.6.3 derlemesini yükseltmek için ZIP'in tamamını kullan. R2, ikinci test turunda düzeltilmiş 1.6.3 derlemesidir; paket kimliğinde `release_build=R2` ve yeni kaynak commit'i bulunur.

1. Oyunu ve ona bağlı OptiScaler işlemlerini kapat. ZIP'in tamamını bir klasöre çıkar.
2. `KUR.bat` dosyasını çalıştır ve oyunun ana EXE dosyasını seç. Black Flag için `AC4BFSP.exe` seçilir. Mevcut kurulumu yükseltirken aynı modla devam et.
3. Oyunda menünün sol üstünde `Lemmylevni 1.6.3` görünür. ANR ve XeFG seçimi mevcut menüden yapılır.
4. Önceki kurulum sürümüne dönmek için oyunu kapatıp `GERI-AL.bat`; tam kaldırma için `KALDIR.bat` kullan.

Aynı kurucunun komut satırı:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target "D:\Oyunlar\Black Flag\AC4BFSP.exe" -Action install -Mode auto
```

32 bit oyunun D3D9, DXGI veya OpenGL proxy DLL'i oyun köküne; 64 bit yardımcı host, çekirdek ve çalışma dosyaları `OptiScaler64` klasörüne yerleşir. Kurucu seçilen EXE ve mimariyi doğrular. Mevcut INI ayarları, kullanıcı model dosyaları ve kaydetme dosyaları yükseltme/geri alma akışında korunur. Eksilmiş paket çalışma dosyalarını onarmak için aynı paketle `KUR.bat` yeniden çalıştırılır.

## Bu sürümün değişiklikleri

- R2'de ANR sunum ölçümü gerçek Present çağrısından sonraki SDK sorgusunun sonuna kadar izlenir. Çakışan çağrılar aynı son kare grubunu iki kez sayamaz; bu aralıkta `Ölçülemedi` gösterilir ve temiz akışta ölçüm yeniden başlar. SDK hatasından sonraki 200 ms bekleme ve günlük sıklığı korunur. Bu sayaç düzeltmesi belirli bir oyun FPS kazancı iddiası taşımaz.
- F5 hareket üretimindeki `SmoothRegion` ortalaması düzeltilir. Hareketli komşuların ağırlığı kullanıldığında yalnız aynı komşuların hareket toplamı bölünür. Çok küçük hareketten büyük ve geçersiz vektör üretilebilen pay/payda uyuşmazlığı giderilir. Mevcut güvenlik ve reset eşikleri korunur.
- ANR'nin SDK kare adedi her sahip `Present` grubundan biriktirilir; 200 ms aralık yalnız oranı yayınlamak içindir. Son grubun adedini uzun bir pencerenin toplamı gibi yorumlayan hesap düzeltilir. Oyun FPS ve SDK sunum FPS ayrı satırlarda gösterilir. Geçersiz, eksik veya eskimiş SDK kanıtı başarı veya sıfır FPS olarak doldurulmaz.
- F5 kılavuz tanısı hedef hareket, ham hareket, confidence ve mask hatalarını ayrı sayaçlarla gösterir. Aynı piksel birden fazla hata sınıfına girebilir; toplam invalid piksel sayısı yine birleşimdir.
- x64 çekirdek, x64 yardımcı host ve üç x86 proxy aynı nihai kaynak sürümünden yeniden derlenir. Taşıma kaynak davranışı değişmez. NR runtime ve ANR B18'in 21 dosyalı sağlayıcı seti 1.6.2'deki baytlarını ve derleme kökenini korur.

SDK sunum FPS, sağlayıcının bildirdiği karelerden hesaplanır; bağımsız ekran tarama ölçümü değildir. Bu sürümün fiziksel Windows/RX 9070 XT oyun oturumunda belirli FPS kazancı veya bütün düşüşleri giderdiği doğrulanmamıştır.

## İsteğe bağlı XeFG kılavuzları

`FSR yükseltmede küçük XeFG kılavuzları (deneysel)` seçeneği varsayılan olarak kapalıdır. Yalnız FSR yükseltmesinin zaten etkin olduğu `nrFirst` yolunda, eşleşen düşük boyutlu hareket/derinlik kılavuzlarını kullanır. Hareket vektörü ölçeği bu boyutlara uyarlanır; çıkış ve NR çözünürlüğü korunur. Bu seçenek ANR'a uygulanmaz.

INI karşılığı:

```ini
[XeFG]
LegacyNativeGuides=false
```

## Düşüş kaydını alma

Otomatik bellek kaydı varsayılan olarak açıktır. Menüde `FPS düşüş kaydı` bölümünü aç; sorun oluştuğunda mevcut yerel tanı raporu düğmesiyle ZIP dışa aktar. Kaynak FPS, SDK sunum kanıtı ve bağımsız ekran FPS ölçümü ayrı bilgiler olarak değerlendirilir. CPU bekleme süresi GPU çalışma süresi olarak yorumlanmaz.

```ini
[Menu]
FrameDropTraceEnabled=true
```

`OLCUM.md` test kapsamını; `BUILD-INFO.json`, `TEST-SONUCLARI.json`, `evidence/1.6.3/` ve `installer/release-manifest.json` kaynak, derleme ve dosya kimliklerini açıklar. 1.6.2'den devralınan belgeler `Tarihsel/1.6.2/` içindedir.
