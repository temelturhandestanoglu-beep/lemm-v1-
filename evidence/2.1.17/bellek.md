# 2.1.17 · Değişen renk biçimlerinde yedek tampon

Genişletilmiş VRAM yönetimi **varsayılan olarak otomatik** çalışır. Kurucu veya profil değişikliği gerekmez. Seçim her NR oturumunun başında bir kez okunur. `LEMMY_217_ADAPTIVE_VRAM` tanımsızsa veya değeri `1` ise otomatik kullanım seçilir. `0` veya geçersiz bir değer 2.1.16'daki 200 MiB sınırını korur. Değişikliği uygulamak için oyun yeniden başlatılır.

[MochizukiNrRuntime.cpp](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) en fazla bir tamamlanmış DXGI 10 veya 26 setini saklar. Ek set için önceden bellek ayırmaz. Otomatik modda bu tek yedeğin üst sınırı 256 MiB olur. Bu sınır tüm NR belleğini kapsamaz. 200 MiB’ı aşan setlerde aynı boyutlar ve biçim çiftinde 60 saniye dolmadan geri dönüş gerekir. İki set de bellekteyken işlem kullanımının üzerinde, bütçenin %90 sınırına kadar saklanacak setin en az üç katı alan kalmalıdır. 210,94 MiB için bu pay 632,81 MiB. Küçük setlerde önceki 512 MiB pay korunur.

Tek üretici ve iki tamamlanma sinyali şartı sürüyor. Bütçe saklarken, geri alırken ve bekleyen set için saniyede bir kontrol edilir. Bütçe belirsizse veya daralırsa yedek bırakılır. Kullanılmadan 60 saniye dolarsa sonraki denetimde bırakılır. Yeni kuyruk veya bekleme yok.

## Günlük dizisiyle sınama

[budget217.py](../../tests/lemmylevni2/budget217.py) Cronos 2.1.16 oturumunun 75 tampon satırından alınan 74 geçişi ve aralarındaki süreleri kullanır. İlk satır oyundaki boyutları, diğer satırlar aynı zaman dizisiyle oluşturulan senaryoları gösterir. Sinyallerin zamanında tamamlandığı varsayıldı. Sayılara ilk set dahildir. Değişken tanımsızken ve açıkça `1` seçildiğinde beş senaryoda aynı sonuç alındı. `0` ve geçersiz `1x` ise 2.1.16 ile aynı sayıları verdi.

| Giriş ve kapasite | 2.1.16 veya kapalı, set / isabet | Otomatik, set / isabet |
|---|---:|---:|
| 1708×960 giriş, 1440p hareket | 2 / 73 | 2 / 73 |
| 1440p giriş, 4K hareket | 38 / 37 | 2 / 73 |
| 1440p giriş, 4K renk kapasitesi ve hareket | 75 / 0 | 3 / 72 |
| Doğal 4K giriş | 75 / 0 | 75 / 0 |
| 1440p giriş, 4K hareket, bütçe bilinmiyor | 75 / 0 | 75 / 0 |

Sentetik bir yüzeyde 256 MiB tahmin edilen yedek yineleme ve bütçe koşulları sağlandığında kabul edildi. Yüzeye tek bir sütun eklenince 16 KiB artışla yedek reddedildi. Gerekli boş alan bir bayt eksik olduğunda da büyük yedek tutulmadı.

86.400 geçişte 24 kez bütçe daraltıldı. 24 tahliye, 86.376 isabet ve 25 set görüldü. [cronos216.py](../../tests/lemmylevni2/cronos216.py) ile bir milyon karışık geçişte önceki 364.412 isabet korundu. Linux üzerinde üretim kodu sayaçlı D3D12 ve Vulkan benzetimiyle çalıştı. Fiziksel kartta kare süresi ve gerçek bellek tüketimi ölçülmedi.

Oturum sonunda `float cache` satırında `hits` ve `misses` biçim geçişindeki aramaları, `pressure_evictions` düşük bütçeden bırakılan setleri, `unknown` bilinmeyen okumaları sayar. `peak_bytes` ve `resident_bytes` yedek setin en yüksek ve kapanış öncesi tahmini boyutudur.
