# Lemmylevni 2.2.1 · Kurulum ve paket denetimi

Yükseltme tabanı yayımlanmış `Lemmylevni-2.2-Tam-Kurulum.zip` dosyasıdır. SHA-256 değeri `5241967f519e155b5288c122d2826bf1a65f3634c8ff70b3bf748bf98355f605` olarak doğrulandı.

## Kurulum

KUR.bat üzerinden mevcut ayarı korumak için Enter kullanılır. Yeni 32 bit kurulumda XeFG varsayılanı sürer. Yeni 64 bit kurulumda paketin kare üretimi ayarları korunur. İki yolda da AMD sağlayıcısı ve FSR 4.0.2 dosyası kurulur. 32 bit oyunlarda ikisi de `OptiScaler64\OptiScaler\AmdMfg` altında kalır.

64 bit Direct3D 9 oyunları için yedinci bağlantı dosyası seçeneği `d3d9.dll` oldu. Komut satırında `-Proxy d3d9.dll -KareUretimi AmdMfgLegacy` kullanılır. Kurucu, 64 bit OptiScaler.dll dosyasını bu adla kurar. İlk altı seçeneğin sırası ve yeni kurulumdaki `dxgi.dll` varsayılanı korunur. Güncelleme sırasında kurulum kaydındaki bağlantı dosyası varsayılan olarak seçilir.

| Açık seçim | Kare üretimi çıkışı | Son görüntü | RunBeforeSR |
|---|---|---|---|
| `AmdMfg` | AmdMfg, 64 bit DX12, oyun yükselticisi | Kapalı | Açık |
| `AmdMfgLegacy` | AmdMfg, deneysel, yükselticisiz oyun | Açık | Korunur |
| `XeFG` | XeFG | Korunur | Korunur |

Üç açık seçim de `[FrameGen] Enabled=true` ve `FGInput=upscaler` yazar. Ayrı NR açma tercihi, Hızlı 2 Geçiş 2,00, çarpan, kare sınırı ve gecikme ayarları korunur. Oyunda Insert ile FG bölümüne erişilir. AMD MFG için Windows 11, uyumlu RX 9000 ve DX12 sunum yolu gerekir.

## Yerel sonuçlar

- PowerShell 7 üzerinde `installer_migration.ps1` geçti. Eski profiller, AMD ve XeFG arasında geçiş, kapalı NR, 2,00 değeri, zamanlama, eksik kopyayı geri alma ve kullanıcı dosyasını koruma denendi.
- 64 bit Direct3D 9 isteğini eski betik parametre denetiminde reddetti. Düzeltilen kurucuda başka bir uygulamaya ait `d3d9.dll` korundu. Temiz hedefte 64 bit çekirdeğin kopyası, `proxy=d3d9.dll` kaydı ve son görüntüden AMD MFG ayarları doğrulandı.
- Geçici klasörlerde gerçek kurucu ve 2.2 model dosyalarıyla iki mimari için ilk kurulum, profil koruma, eski sağlayıcıyı reddetme ve çıkışı değiştirme denendi. Bu denemede sağlayıcının 2.2.1 dışa aktarım tablosu ve NR kopyalama listesi için test verisi kullanıldı. DLL yüklenmedi.
- Gerçek 2.1.17 ve 2.2 kurulumları arasındaki karşılaştırma 2.2 Windows derleme arşiviyle geçti. 2.2 tabanlı geçici 2.2.1 paketinde 2.472 kurulu dosya korundu. 2.088 NR dosyası aynı kaldı. 2.2.1 için bu yerel karşılaştırmada iki yeni DLL yerine test verisi kullanıldı.
- Küçültülmüş pakette `paket215_bozuk.py` 56 bozuk örneği reddetti. Özet listesi her denemede yeniden üretildi. Direct3D 9 desteği olmayan eski 64 bit kurulum betiği ve işlev adının DLL içinde kalıp dışa aktarım tablosundan silindiği örnekler de reddedildi. Eksik CI arşivi ve yanlış sürüm çiftleri ayrıca reddedildi.
- `auto_cont217.py` ile 384 ayar işlemi ve `pins221.py` ile 17 kaynak denetimi geçti.

Windows PowerShell 5.1 üzerinden gerçek yayımlanmış 2.2 kurulumu, derlenmiş 2.2.1 ile yükseltme, geri alma, model onarımı ve kaldırma adımları CI için `installer_test.ps1` içindedir. Yerel deneylerde Windows üzerinde oyun veya fiziksel GPU ölçümü yapılmadı.
