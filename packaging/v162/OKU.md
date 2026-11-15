# Lemmylevni 1.6.2 — tam ana paket

Yeni kurulum ve mevcut 1.6.1 kurulumunu yükseltmek için ZIP'in tamamını kullan.

1. Oyunu ve ona bağlı OptiScaler işlemlerini kapat. ZIP'in tamamını bir klasöre çıkar.
2. `KUR.bat` dosyasını çalıştır ve oyunun ana EXE dosyasını seç. Black Flag için `AC4BFSP.exe` seçilir. Mevcut kurulumu yükseltirken aynı modla devam et.
3. Oyunda menünün sol üstünde `Lemmylevni 1.6.2` görünür. ANR ve XeFG seçimi mevcut menüden yapılır.
4. Önceki kurulum sürümüne dönmek için oyunu kapatıp `GERI-AL.bat`; tam kaldırma için `KALDIR.bat` kullan.

Aynı kurucunun komut satırı:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\h024\install.ps1 -Target "D:\Oyunlar\Black Flag\AC4BFSP.exe" -Action install -Mode auto
```

32 bit oyunun D3D9, DXGI veya OpenGL proxy DLL'i oyun köküne; 64 bit yardımcı host, çekirdek ve çalışma dosyaları `OptiScaler64` klasörüne yerleşir. Kurucu seçilen EXE ve mimariyi doğrular. Mevcut INI ayarları, kullanıcı model dosyaları ve kaydetme dosyaları yükseltme/geri alma akışında korunur. Eksilmiş paket çalışma dosyalarını onarmak için aynı paketle `KUR.bat` yeniden çalıştırılır.

## Bu sürümün değişiklikleri

- ANR sağlayıcısının resmi B18 addon seti 21 dosyanın tamamıyla kurulur. Sağlayıcı DLL'i, adapter paketi, yol tablosu ve sürüm belgeleri birlikte güncellenir. B16'dan gelen 12 program paketi aynı baytlardır. Projenin kendi kurucusu, XeFG/XeLL/MFG eşleşmesi ve NR runtime'ı korunur.
- DX11→DX12 kopyası, GPU fence'i tamamlanmış bir allocator varsa onu kullanır. Kaynak kare slotu ayrı tutulur. Güvenli slot yoksa sınırlı bekleme uygulanır; süre aşımı GPU tamamlandı anlamına gelmez.
- Geçici köprü/taşıma hataları gerçek cihaz kaybından ayrılır. Sağlıklı NR durumu korunur; ertelenen kareye başarılı görünür sunum sayacı yazılmaz.
- Gerçek derinlik yakalama geçici hatadan sonra sınırlı aralıklarla yeniden denenir. Boyut/cihaz değişimi yeni deneme dönemi açabilir. Tamamlandığı kanıtlanamayan GPU kullanımı için kaynaklar yeniden kullanılmaz.
- FPS düşüşü kaydı bellekte en fazla 512 kaynak kare ve tek sınırlı olay tutar. Kare aralıkları, sağlayıcı, NR/F5 isteği, CPU bekleme süreleri, kılavuz durumu ve mevcut SDK kanıtı birlikte kaydedilir. Dosya yalnız tanı raporu dışa aktarılırken yazılır.
- Menü sürümü çekirdeğin ortak sürüm tanımından gelir.

B18'in AMD Windows D24 düzeltmesi, F5 yolundaki düşüşün kanıtlanmış nedeni değildir: bu projenin F5 derinlik yolu R32 kullanır. Bu sürümde yeni bir genel HUD/nişangâh maskesi eklenmemiştir; mevcut kanıta dayalı UI davranışı sürer.

## İsteğe bağlı XeFG kılavuzları

`FSR yükseltmede küçük XeFG kılavuzları (deneysel)` seçeneği varsayılan olarak kapalıdır. Yalnız FSR yükseltmesinin zaten etkin olduğu `nrFirst` yolunda, eşleşen düşük boyutlu hareket/derinlik kılavuzlarını kullanır. Hareket vektörü ölçeği bu boyutlara uyarlanır; çıkış ve NR çözünürlüğü korunur. Bu seçenek ANR'a uygulanmaz.

INI karşılığı:

```ini
[XeFG]
LegacyNativeGuides=false
```

## Düşüş kaydını alma

Otomatik bellek kaydı varsayılan olarak açıktır. Menüde `FPS düşüş kaydı` bölümünü aç; sorun oluştuğunda mevcut yerel tanı raporu düğmesiyle ZIP dışa aktar. Kaynak FPS, SDK kuyruğu/sunum kanıtı ve bağımsız ekran FPS ölçümü ayrı bilgiler olarak değerlendirilir. Bilinmeyen değerler sıfır veya başarı olarak doldurulmaz.

```ini
[Menu]
FrameDropTraceEnabled=true
```

`OLCUM.md` test kapsamını; `BUILD-INFO.json`, `TEST-SONUCLARI.json`, `evidence/1.6.2/` ve `installer/release-manifest.json` kaynak, derleme ve dosya kimliklerini açıklar. Fiziksel Windows/RX 9070 XT oyun FPS veya görüntü eşdeğerliği ölçümü bu ortamda yapılmamıştır.
