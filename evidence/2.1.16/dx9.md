# DX9 köprüsünde aktarım süreleri

19 Aralık 2026 · 2.1.16 geliştirme dalı

World at War ve Call of Duty 2'nin 2.1.15 günlüklerinde kaynak kareler paylaşımlı sistem belleğinden geçiyordu. Eski günlükler aşama sürelerini içermiyor. Aday sürümde [32 bit vekil](../../tools/dx9-x86/proxy.cpp) ve [64 bit sunucu](../../tools/dx9-x86/host.cpp), normal oynayış sırasında [QPC sayaçlarıyla](../../tools/dx9-x86/Transfer216.h) kendi çağrılarının duvar süresini ölçüyor.

## Okuma

Tanılama varsayılan açık. Yalnız DX9 köprüsü paylaşımlı sistem belleği kullanıyorsa `OptiScaler64/dx9-transfer.log` içine her 600 geçerli aktarımda her süreç bir özet ekler. 72 kaynak kare/sn hızında bu yaklaşık 8,3 saniye sürer. Ölçümü devreden çıkarmak için `OptiScaler64/OptiScaler.ini` dosyasında `[Dx9X86]` bölümüne `TransferTiming=0` yazılır. Yeniden açmak için `1` kullanılır. Değer paylaşımlı bellek kurulurken okunur.

| Alan | Ölçülen aralık | Yorum |
|---|---|---|
| `proxy read_us` | `GetRenderTargetData` | Önceden verilmiş GPU işlerini ve sürücüyü bekleme dahil olabilir. |
| `proxy lock_us` | `LockRect` | Sistem belleğindeki yüzeye erişme süresi. |
| `proxy copy_us` | `CopyPackedRows` | Gerçek piksellerin ortak belleğe kopyalanması. `UnlockRect` dışarıda. |
| `host submit_us` | `UpdateSubresource` | D3D11 çağrısının CPU üzerinde dönüşüne kadarki süre. GPU yüklemesi daha sonra bitebilir. |

Örneğin `copy_us=620/1750/8` satırı ortalama 620 µs, en yüksek 1.750 µs ve 1 ms'yi aşan 8 kopyayı ifade eder. Bu örnek temsili. `game` oyun sürecinin numarası, `n` geçerli örnek, `invalid` geçersiz saat, `dropped` kuyruğa verilemeyen özet sayısıdır. Başarısız okuma ve kilitleme çağrıları aktarım sayısına girmez. Yeni tampon kurulunca pencere sıfırlanır.

İki süreç kendi penceresini toplar. Zaman damgası, oyun numarası ve boyut birlikte okunmalı. Pencereler birebir kare eşleştirmesi sağlamaz. Çizim, `StretchRect`, kuyruk teslimi, ekran sunumu ve girdi gecikmesi bu sayaçlarda yoktur. Aşamaları toplamak FPS kazancını vermez.

## Sınırlar ve doğrulama

- Yeni GPU sorgusu, bekleme, kuyruk veya haberleşme alanı eklenmedi. Paylaşılan GPU dokusu kullanılan yol sayaçları atlar. Başka grafik arayüzlerinin kullandığı aynı sunucu, DX9 bağlantı öneki yoksa sayacı başlatmaz.
- Her tamamlanmış aktarımda vekil dört, sunucu iki saat okur. Özet başına bir yazı işi, Windows iş parçacığı havuzunda yürür. Süreç başına en çok bir bekleyen kopya tutulur. Disk yetişmezse o özet atlanır. Yazma izni yoksa, yol çok uzunsa veya oyun erken kapanırsa günlük eksik kalabilir. Tamamlanmamış pencereler kapanışta zorla yazılmaz.
- [Aşama testi](../../tests/lemmylevni2/dx9_transfer216.py) gerçek iki kaynak bloğunu sahte saat ve sürücü ile çalıştırdı. Sürelerin ayrılması, hata, ölçümün kapalı olması, yeniden kurulum, geciken yazı, kuyruk reddi ve DLL referansının bırakılması geçti. [Köprü testi](../../tests/lemmylevni2/bridge213.py) 400.000 kopya beklemesini ve 70 satır düzenini, [yeniden kurma testi](../../tests/lemmylevni2/bridge_rebuild.py) 24.000 geçişi doğruladı. Yerelde ASan ve UBSan kullanıldı. Ortamda LeakSanitizer çalışmadığından yerel sızıntı denetimi kapalıydı.
- `python3 -B tests/lemmylevni2/dx9_transfer216.py --bench` ile Linux üzerinde gerçek `CopyPackedRows` yordamı tek kaynak ve tek hedef RAM tamponu arasında çalıştırıldı. 20 ısınmadan sonraki 300 kopyada 1440p p50 1,020 ms, p95 1,506 ms çıktı. Önbellek ve makine yükü bu süreleri değiştirir. [Farklı bellek düzenleriyle karşılaştırma](../../arastirma/performans/dx9-compute-216.md).
- RX 9070 XT üzerinde yeni sayaçlarla oyun ölçümü yapılmadı. Bu makinedeki CPU kopyasından oyun içi aktarım süresi çıkarılamaz.

## Windows karşılaştırması

[Bağımsız test](../../tests/dx9_transfer216_win.cpp) 32 bit D3D9 okuma, kilit ve kopya süreleriyle 64 bit D3D11 WARP yükleme çağrısını ayrı ölçer. Her 1440p ve 4K denemesinde 12 ısınma ve 120 ölçüm karesi vardır. Her satır her turda değişir ve her piksel doğrulanır. Normal aktarım hatası testi durdurur. İkinci deney düz D3D9 ve D3D9Ex için paylaşılan belleğe doğrudan okumayı yoklar. Adayın adresi, satır adımı veya kilitten önce ve sonra okunan baytlar uyuşmazsa süre raporlanmaz. Bu deney ürünün aktarım yolunu değiştirmez.

### 0ec00597 ile ilk ölçüm

[19 Aralık Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50504250026/job/155835702051) Microsoft Basic Render Driver ile yapıldı. Aşağıdaki hücreler 120 ölçümün ortancası ve 95. yüzdelik dilimini milisaniye cinsinden verir. İki süreç ayrı çalıştırıldı. Toplam gecikme veya FPS bu değerlerin toplamından çıkarılamaz.

| Boyut | GetRenderTargetData | LockRect | CPU kopyası | D3D11 yükleme çağrısı |
|---|---:|---:|---:|---:|
| 2560×1440 | 0,0055 / 0,0084 | 1,415 / 1,500 | 0,479 / 0,540 | 0,537 / 0,628 |
| 3840×2160 | 0,0070 / 0,0095 | 2,959 / 3,058 | 1,350 / 1,472 | 1,390 / 1,509 |

Bu ortamda okuma sırasında başlatılan işin beklemesi kilitte görülebilir. Düz D3D9 iki çözünürlükte de kullanıcı belleğinden doku oluşturmayı 0x8876086C ile reddetti. D3D9Ex her iki çözünürlükte de kabul etti. Yalnız bu başarılı durumda doğrudan okuma ortancası sırasıyla 1,382 ve 3,022 ms çıktı.

Performans deneyi, düz D3D9 bölümünde mevcut kopyayı SSE2 akış yazmasıyla AB/BA sırasıyla karşılaştırır. Her yöntem yeni kareyle çalışır. SSE2 ve 64 bayt hizası yoksa deney atlanır. Yazmaların tamamlanma talimatı ölçümün içindedir. İki yöntemde de bütün satırlar doğrulanır. Bu deneme sürücü kilidini, diğer süreçteki okumayı veya oyun gecikmesini azaltmayı garanti etmez.
