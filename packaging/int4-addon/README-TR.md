# Lemmylevni 1.0 — INT4 Mixed (310.8) ek paketi

Bu ek paket, Mochi menüsünde görünen **INT4 Mixed (310.8)** seçeneğinin model ve shader dosyalarını tamamlar. Mevcut Lemmylevni kurulumuna uygulanır. Çalışan OptiScaler DLL'si ve kayıtlı görüntü ayarları korunur.

## Kurulum

1. Oyunu ve `OptiScalerDx9Host.exe` yardımcı sürecini kapatın.
2. ZIP dosyasını ayrı bir klasöre tamamen çıkartın.
3. `INT4-Ekle.cmd` dosyasını çalıştırın. Sorulduğunda oyunun `.exe` dosyasının veya kurulu oyun klasörünün tam yolunu yapıştırın. Oyun EXE'sini bu CMD dosyasının üzerine sürüklemek de mümkündür.
4. Kurucu, 32 bit köprü kurulumunda `OptiScaler64` klasörünü; doğrudan 64 bit kurulumda çalışma zamanı klasörünü bulur. Birden fazla uygun kurulum bulursa kullanılacak `OptiScaler64` klasörünü doğrudan seçin. Birbiriyle çakışan x64/alt klasör kurulumlarında aşağıdaki açık klasör seçimini kullanın.
5. Başarı mesajından sonra oyunu açın. **NR → Mochi → Ağ → INT4 Mixed (310.8)** seçeneğini seçin ve kalıcı kullanmak istiyorsanız ayarları kaydedin.

INT4 otomatik seçilmez; mevcut FP8/EXPERIMENTAL seçiminiz korunur. **ACO makine kodu** kapalıysa menüden açıp ayarları kaydedin ve oyunu yeniden başlatın. ACO zaten açıksa normal model seçimi kullanılabilir.

Komut satırından aynı işlem:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\int4-ekle.ps1 -Target 'D:\Oyun\t6sp.exe'
```

Birden fazla kurulum bulunan klasörde hedefi açıkça belirtmek için:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\int4-ekle.ps1 -Target 'D:\Oyun' -RuntimeDirectory
```

## Gereken yerel model

Kurucu, çalışan Mochi kurulumundaki `dlssnr-amd\dlssnr.bin` dosyasını kullanır. 32 bit köprüde tam göreli yol genellikle `OptiScaler64\dlssnr-amd\dlssnr.bin` olur.

Beklenen klasik 310.8 modelinin kimliği:

```text
Boyut: 147756560 bayt
SHA-256: 2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd
```

Dosya yoksa veya kimliği eşleşmiyorsa işlem açıklayıcı hatayla durur. Çalışan FP8 modeli tek başına klasik 310.8 modelinin yerine geçmez. Mevcut temel ACO `records`, `shaders` ve ortak shader klasörleri de gereklidir.

Paket NVIDIA model ağırlıklarını içermez. Paketle gelen doğrulanmış dönüştürücü, bilgisayarınızdaki klasik modelden `dlssnr-int4.bin` dosyasını yerel olarak üretir. Üretilen dosyanın beklenen SHA-256 değeri:

```text
22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c
```

## Neler eklenir?

| Bileşen | İşlev |
|---|---|
| `dlssnr-amd\int4\` | INT4 shader dosyaları ve yerel dönüşüm tabloları |
| `dlssnr-amd\aco\int4\` | INT4 için ACO pipeline kayıtları ve shader dosyaları |
| `dlssnr-amd\aco\shell-aliases.txt` | Gerekli shader adlarının mevcut özel eşleştirmeler korunarak birleştirilmesi |
| `dlssnr-amd\dlssnr-int4.bin` | Yerel klasik modelden üretilen ve hash'i doğrulanan INT4 modeli |
| Varsa `OptiScaler\h024-assets.json` | Yeni dosyaların mevcut motor seçici tarafından doğrulanması için kayıt güncellemesi |

Kurulum dosyaları ve çıktı modeli doğrulandıktan sonra hedef dosyalar yazılır. Dönüştürücü oyun görüntüsünü işlemez; model hazırlama aşamasında kullanılır.

ACO'nun dosya okuyucusu yorum satırlarını desteklemez. Mevcut alias dosyasında yorum veya UTF-8 BOM varsa eşleştirmeler okuyucunun kabul ettiği düz biçime çevrilir; özgün dosyanın tamamı geri alma yedeğinde saklanır. Aynı shader adına çelişen iki eşleştirme verilmişse kurucu işlemi durdurur.

## Geri alma

`INT4-Geri-Al.cmd` dosyasını çalıştırın ve aynı hedefi seçin. Ek paketin kaydettiği önceki dosyalar geri yüklenir. Sonradan değişmiş yönetilen bir dosya varsa geri alma, yeni değişikliği silmek yerine açıklayıcı hatayla durur.

Kurulumun yedek/işlem klasörünü geri alma tamamlanmadan silmeyin. İşlem kesilirse kurucuyu aynı hedef için yeniden çalıştırın; kayıtlı işlem durumu kontrol edilir.

## Hız ve model farkı

**INT4 Mixed, klasik 310.8 modelinin karma hassasiyetli seçeneğidir.** `CC_SMALL_FP8_EXPERIMENTAL` ile aynı model değildir. INT4 ismindeki daha düşük bit sayısı, seçili küçük FP8 modelinden daha yüksek FPS sağlayacağını göstermez. Görüntü ve hız karşılaştırmasını aynı sahne, çözünürlük ve Fast Pass ayarlarıyla yapın.

Menüde seçeneğin açılması dosya hazırlığının başarılı olduğunu gösterir. Gerçek ağın çalışması ayrıca GPU ve Vulkan sürücüsüne bağlıdır. Runtime logundaki `[nr] int4_mixed network (switch)` satırı ağın seçildiğini doğrulamaya yardımcı olur; yalnızca `building ...` satırı hazırlığın tamamlandığını göstermez.

## Teknik not

Ana kurucuda bulunan hazırlık döngüsü de kaynakta düzeltildi: klasik model mevcutsa INT4 dosyası, menüde INT4'ün önceden seçilmiş olmasına bağlı olmadan hazırlanır. Bu ek paket çalışan kurulum için aynı eksikliği tamamlar.

Bu ortamda dosya bütünlüğü, kurulum, hata durumları ve geri alma işlemleri doğrulanır. Kullanıcının Windows/GPU ortamında gerçek INT4 dönüşümü ve oyun içi FPS sonucu ayrıca gözlenmelidir; bu paket için ölçülmüş FPS artışı yoktur.

Mochizuki bileşenlerinin kaynak ve lisans bilgileri `licenses` klasöründedir. Ek kurucunun kaynakları ve doğrulama notları teslimatın `source` ve `verification` klasörlerinde bulunur.
