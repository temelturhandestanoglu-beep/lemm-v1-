# 2.1.17 · Değişen renk biçimlerinde yedek tampon

Varsayılan sınır 200 MiB. Denemek için oyunu başlatmadan önce `LEMMY_217_ADAPTIVE_VRAM=1` ayarlanır. Değişken kaldırılıp oyun yeniden başlatılınca eski sınıra dönülür.

[MochizukiNrRuntime.cpp](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) en fazla bir tamamlanmış DXGI 10 veya 26 setini saklar. Ek set için önceden bellek ayırmaz. Deney açıkken üst sınır 256 MiB olur. 200 MiB’ı aşan setlerde aynı boyutlar ve biçim çiftinde 60 saniye dolmadan geri dönüş gerekir. İki set de bellekteyken işlem kullanımının üzerinde, bütçenin %90 sınırına kadar saklanacak setin en az üç katı alan kalmalıdır. 210,94 MiB için bu pay 632,81 MiB. Küçük setlerde önceki 512 MiB pay korunur.

Tek üretici ve iki tamamlanma sinyali şartı sürüyor. Bütçe saklarken, geri alırken ve bekleyen set için saniyede bir kontrol edilir. Bütçe belirsizse veya daralırsa yedek bırakılır. Kullanılmadan 60 saniye dolarsa sonraki denetimde bırakılır. Yeni kuyruk veya bekleme yok.

## Günlük dizisiyle sınama

[budget217.py](../../tests/lemmylevni2/budget217.py) Cronos 2.1.16 oturumunun 75 tampon satırından alınan 74 geçişi ve aralarındaki süreleri kullanır. İlk satır oyundaki boyutları, diğer satırlar aynı zaman dizisiyle oluşturulan senaryoları gösterir. Sinyallerin zamanında tamamlandığı varsayıldı. Sayılara ilk set dahildir. 2.1.16 kaynakları ile 2.1.17 varsayılan ayarları beş senaryoda aynı sonuçları verdi.

| Giriş ve kapasite | Varsayılan set / isabet | Deney açıkken set / isabet |
|---|---:|---:|
| 1708×960 giriş, 1440p hareket | 2 / 73 | 2 / 73 |
| 1440p giriş, 4K hareket | 38 / 37 | 2 / 73 |
| 1440p giriş, 4K renk kapasitesi ve hareket | 75 / 0 | 3 / 72 |
| Doğal 4K giriş | 75 / 0 | 75 / 0 |
| 1440p giriş, 4K hareket, bütçe bilinmiyor | 75 / 0 | 75 / 0 |

86.400 geçişte 24 kez bütçe daraltıldı. 24 tahliye, 86.376 isabet ve 25 set görüldü. [cronos216.py](../../tests/lemmylevni2/cronos216.py) ile bir milyon karışık geçişte önceki 364.412 isabet korundu. Linux üzerinde üretim kodu sayaçlı D3D12 ve Vulkan benzetimiyle çalıştı. Fiziksel kartta kare süresi ve gerçek bellek tüketimi ölçülmedi.

Oturum sonunda `float cache` satırında `hits` ve `misses` biçim geçişindeki aramaları, `pressure_evictions` düşük bütçeden bırakılan setleri, `unknown` bilinmeyen okumaları sayar. `peak_bytes` ve `resident_bytes` yedek setin en yüksek ve kapanış öncesi tahmini boyutudur.
