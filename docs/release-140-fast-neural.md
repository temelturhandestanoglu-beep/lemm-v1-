# 1.4 — Fast Passes içinde tek sonuçtan nöral ayrıntı

Mevcut Fast Passes seçicisine Method4 `Nöral ayrıntı (tek geçiş)` eklenir. Varsayılan yöntem değiştirilmez. Yeni güç0..1, başlangıç0,25; güç0 tek normal ağ sonucunu korur. Kayıtlı normal geçiş sayısı1/2/8 olsa da bu yöntem bir çıktı geçişi kullanır. Mevcut reset warm-up çalışmaları ayrı gerçek iş olarak sayılır. Fast kapalıyken normal geçiş tercihleri geri gelir.

Yeni yöntem ikinci ağ değerlendirmesi yapmaz. Eski hazırlık shader’ının ürettiği değişmez FineH ile kaynak P’yi kullanır; mevcut apply yerine kendi apply shader’ını çalıştırır. İki Fast dispatch vardır: prep ve apply. Yeni tam çözünürlüklü görüntü, history, kopya veya bekleme yoktur; mevcut doğrudan kaynak yolundaki P kopyası korunur. Komşu okumalar yalnızca değişmez P/FineH’dendir; yazılan N yalnızca aynı pikselde okunur. Ek P doğrulaması daha fazla komşu doku okuması yapar; daha az dispatch aynı FPS garantisi değildir.

İşlem, ağın mevcut farkıyla aynı yöndeki sınırlı ayrıntıyı güçlendirir. Sürekli destek ağırlığı `smoothstep(.125,.375,abs(Fq)/max(abs(F),.0005))`, toplam desteğin kapısı `smoothstep(1,3,sum)` olur. Sert `.25` sayma eşiği yoktur. Karanlık/düz/sert kenar/büyük model değişimi kapıları, yerel aralık ve nötr ham kimlik kuralları korunur. Hale ve parlama korumaları ek pozitif ayrıntıyı `(1-halo)*(1-glow)` ile azaltır; herhangi biri1 ise bu ek artış kapanır.

±0,10 durak sınırı ve tek pozitif RGB kazancı **çözülmüş ağ vekil görüntüsünün doğrusal RGB alanındadır**. Depolama kuantizasyonundan önceki bu sınır; RenoDX resolve, siyah/pedestal, çıkış codec’i veya son HDR/TV görüntüsü için garanti değildir. Yeni ağırlık, eğitim, düşük hassasiyet, iki gerçek geçişe veya Lecram’a eşdeğerlik iddiası yoktur.

## Uyumluluk

- Güncel runtime’da yeni shader/format/yol kullanılamıyorsa aynı karede tek normal geçiş kalır. Eski Fast0/3 shader’ları ve isteğe bağlı kernel hatalarının ayrımı korunur.
- Bit8 olmayan eski runtime, kendi250ms INI önbelleğini okur ve bilinmeyen yöntemi ekstrapolasyon sayar. Eski ABI’de bunu güvenle kapatan Fast kontrolü yoktur. Yeni host, Method4 seçiliyken bu runtime’a NR çağrısı yapmaz; özgün kareyi korur, güncelleme/eski yöntem seçimi mesajı gösterir. Zamanlayarak tahmin edilen bir250ms geçişi kullanılmaz. Bu kaynakla kanıtlanmış eski-runtime istisnası güç0 için de geçerlidir.
- Atomik Method4 kaydı `Fast Method=neural detail`, eski okuyucu için `Fast Strength=1`, normal ekstrapolasyon tercihi için `Fast Saved Strength`, yeni güç için `Fast Detail Strength` yazar. Yeni okuyucu kaydedilmiş gücü geri alır; eksik/bozuk yeni tercih2 olur. Eski0/3’e geçişte özgün güç geri yazılır. Bu dosya koruması eski runtime’a çağrı yetkisi vermez.
- Controls524 ve Info728 değişmez. Bit2 gözlenen iş, bit4 tamamlanmış Stage/bridge süresi; bit8 yeni istek desteğidir. Kernel/format uygunluğu seçili runtime ve karede ayrıca doğrulanır. Tarihsel Info616/624/728 capture düzenleri korunur. Capture kontrol bloğu INI tercihlerini içermez; bir hash’ten yöntem/güç uydurulmaz.
- Etkin Fast yöntem/güç hash’i mevcut hazırlanan ayar nesline girer; tamamlanmış süre pencereleri farklı yöntem/güç gruplarını karıştırmaz. Hazırlık, komut kaydı, başarılı submit ve tamamlanmış süre farklı kanıtlardır.

## Kaynak ve paketleme

Sahip olunan kaynak: `OptiScaler/dlssnr/backend/mochizuki_runtime/fast-single-shaders/st_detail.comp`.

Bu dizindeki manifest kaynak, MIT lisansı, sabitlenmiş glslang16.5.0 Linux derleyici/arşiv SHA-256’sı, seçenekler, üretilen SPIR-V boyutları/hash’leri ve yükleme yollarını içerir. Derleme `--spirv-val` ile doğrulanır. `st_detail.spv` ve `st_detail16.spv`14536 bayttır. Yükleyici `dlssnr-amd/shaders/runtime/st_detail[16].spv` yollarını kullanır. Eski upstream prep/apply/box dosyaları yeniden oluşturulmaz ve değiştirilmez.

Kaynağı yeniden derleyip kayıtlı baytları karşılaştırma:

```sh
python tools/build-nr-fast-single.py --glslang /workspace/scratch/8de66858c43f/work136/toolchain/glslang/bin/glslang --check
```

Yeni1.4 paketinin mevcut `installer/runtime-files.txt` haritası hazırlandıktan sonra, final paket mührü/hash ve kurulum testlerinden **önce**:

```sh
python tools/build-nr-fast-single.py --install-package /absolute/path/to/NEW-Lemmylevni-1.4-package
```

Bu komut iki shader’ı `compat-assets/dlssnr-amd/shaders/runtime/` altına; kaynak/manifest/LICENSE dosyalarını aynı dizinin `fast-single-source/` altına koyar. Aynı beş hedef için installer harita satırlarını günceller; diğer payload satırlarına dokunmaz. Kurulumda hedefler `dlssnr-amd/shaders/runtime/...` olur. Final release görevi bu komutu yeni paket üzerinde çalıştırmalı; eski1.3.9 paketi kullanılmamalıdır. Yalnız DLL cross-build bu ayrı payload kurulum adımının yerine geçmez. İki shader isteğe bağlıdır; eksik olmaları bütün NR/Fast0/3 kurulumunu reddettirmez.

## Doğrulama sınırı

SwiftShader gerçek değiştirilmemiş8/16 prep ve üretim apply shader’larını çalıştırır. Bağımsız double oracle, float32 prep sabitleri ve RG16F/çıktı kuantizasyonunu içerir. Finite[0,1] prep kanıtı dışında, eski prep önce `FMax(rgb,0)` uygular; invalid kaynaklarda sayısal eşitlik iddia edilmez. Yeni apply invalid P komşularını da reddeder; invalid N için sonlu P/zero fallback doğrulanır.

Nötr/değişmeyen/constant residual/doku/karanlık/sert kenar/impuls/gamut/invalid/alpha/tek piksel/tek olmayan boyut/tile sınırı/yeniden kullanım ve eski destek eşiğinin iki yanındaki küçük değişim örnekleri test edilir. Yazılım testleri gerçek model ağırlıklarını, tam RenoDX çıkış dönüşümünü, hareketli oyun görüntüsünü, yüz/ten görünümünü veya RX9070XT performansını kanıtlamaz. Tam release derlemesi, kurulum/geri alma/arşiv kapıları ayrıca yapılır.
