# Lemmylevni 2.2 · Hareket alanı, geçmiş ve aynı karede işlem paylaşımı

Karşılaştırma tabanı 2.1.17, `51c9e0a75cec923a9ffc1da4ad832c0cd858244f`. [Janblade #454](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/pull/454) hareket alanı için, [ShyVortex v0.10.16](https://github.com/ShyVortex/OptiScaler-NR-PreSR-MFG/blob/v0.10.16/docs/issues/NR/NR-UPSTREAM-PASS-BORROW-PORT.md) aynı karede işlem paylaşımı için karşılaştırıldı. Değişiklikler yerel D3D12 ve Mochizuki köprüsünde. Üçüncü taraf çekirdekler, model ağırlıkları ve FG zamanlaması değişmedi.

## Hareket alanı

`AmdBridge.cpp` artık kayık başlangıcın iki koordinatını, hareket ızgarasının boyutunu, ölçeğini, kaynak biçimini ve sınırlarını denetliyor. Eksik bilgi, sıfır ya da sonlu olmayan ölçek, çoklu örnek, dizi, çakışan kaynak veya sınır aşımında kare uzamsal yola dönüyor. Standart başlangıçta önceki biçim kabul kuralları korunuyor. Kayık derinlik ayrıca eleniyor. Renk başlangıcı desteği genişletilmedi.

`MochizukiBackend.cpp` ve `MochizukiNrRuntime.cpp` yeni iki alanı yalnız `MOCHIZUKI_NR_FEATURE_MOTION_ORIGIN` yeteneğiyle kullanıyor. Eski DLL 152 baytlık yapıyı alıyor ve kayık hareketi kullanmıyor. Yeni yapı x64'te 160 bayt. Yeni DLL eski yapıda başlangıcı sıfır alıyor. Runtime alanı yeniden doğruluyor. Kaynak koordinatı yalnız mevcut hareket kopyasının `D3D12_BOX` alanına gidiyor. Hedef, jitter birimi ve hareket ölçeği aktif ızgaraya bağlı kalıyor. Yeni kopya, doku veya kuyruk beklemesi eklenmedi.

Foveation ve Person hareket örneklerini doğru konumdan okuyor. Foveation çıktısı sıfır başlangıca dönüyor. Jitter dönüşümü mevcut kaynak boyutunu koruyor. Önceden derlenmiş residual stabilizer kayık hareket alanında önceki gibi devre dışı kalıyor. Ortak NR yolu XeFG ve AMD FG ile kullanılabilir, her FG motorunun kendi hareket girdisi ayrı.

### Piksel karşılaştırması

2560 × 1440 dokudaki 2128 × 1200 alan için X değerleri 0, 1, 96, 432, 433, UINT32_MAX ve Y değerleri 0, 1, 40, 240, 241, UINT32_MAX. Altı biçimde 216 kombinasyon. Her geçerli kopyada CPU komut listesi, üretim kodunun verdiği kutuyla tüm satırları kopyalayıp beklenen kaynak baytlarıyla karşılaştırdı. Her kabul için tek kopya ve iki kaynağın durumlarına geri dönüş doğrulandı.

| Biçim | 2.1.17 kabul | 2.2 kabul | 2.2 sınır dışı kabul |
|---|---:|---:|---:|
| RG16F | 1 | 16 | 0 |
| RG32F | 1 | 16 | 0 |
| RGBA16F | 1 | 16 | 0 |
| RGBA32F | 1 | 16 | 0 |
| RG16 SNORM | 0 | 0 | 0 |
| RG16 TYPELESS | 1 | 1 | 0 |

Geçerli alan kaybı 60'tan sıfıra indi. 65 kabulde içerik eşleşti. Belirli bir oyunun bu kaymayı kullandığı henüz doğrulanmadı.

## Geçmişin sıfırlanması

Süreklilik geçişinde geçmiş zaten temizlenmişse aynı çağrıdaki çözünürlük, ısınma veya aktif alan değişimi bunu ikinci kez istemiyor. 256 koşul birleşiminde sahne, kurtarma, boyut ve pozlama davranışı sınandı. Sadece hareketin dokudaki yeri değiştiğinde ızgara anahtarı sabit kalıyor. 65.536 karelik dizide 64 geçersiz giriş, 64 dönüş, 65 bekleyen sıfırlama, 32 eşzamanlı istek ve 16 süreklilik kesintisi toplam 81 ayrı sıfırlama verdi.

`LEMMY_217_TRACE=1` ile `LemmyHistory22` satırı her 256 hazırlamada birikimli sayaçları yazıyor. `spatial` zamansal hareket bulunmayan kareleri, `shifted` kayık kopyaları, `resumed` uzamsal yoldan dönüşleri sayıyor. `pending`, `requested` ve `gap` aynı karede örtüşebilir. `resets` bu nedenleri tek kez sayıyor. Bu kayıt hazırlanan NR işlerini izliyor. GPU tamamlanması, FG sunumları ve oyun içi gecikme ayrıca ölçülmeli.

## Vulkan ve gerçek çoklu geçiş

`nr_native_plan.cpp` ile 1920 × 1080, 2128 × 1200 ve 3840 × 2160 için iki modelin yerel planı üretildi. Her birinde sekiz ViT bloğu ve toplam 40 plan satırı denetlendi. CC_SMALL_FP8, 11–18 bloklarından sonra 19. blokta 10. bloğun verisini de okuyor. CC_SILVER_AARDWOLD, 31–38 sonrasında 39. blokta 30. bloğun verisini de okuyor. Bu ikinci girdi o anki geçişe ait olmalı.

`nr_graph.cpp` içindeki `ups_key(vit_last)` sınırında 2128 × 1200 için 720 token var. 32'ye hizalı FP8 alanı 753.664 bayt. Aynı hesabın 1080p sonucu 655.360 bayt, 4K sonucu 2.228.224 bayt. Bunlar yalnız tek ara alanın boyutları. Ayrı koruma alanı, bellek trafiği ve diğer ara girdilerin maliyeti bu hesaba dahil değil.

Gerçek `nr_renodx.cpp` komut kaydı Vulkan taklidiyle çalıştı. RGBA8 renk, RG16F hareket ve 2128 × 1200 girdi kullanıldı. 2,00 görüntü gücü. Model hesaplanmadan ağ çağrıları sayıldı.

| Yol | Kare | Tek çağrılı kare | Çift çağrılı kare | Toplam ağ çağrısı |
|---|---:|---:|---:|---:|
| Fast 2,00, kesintisiz | 65.536 | 65.535 | 1 | 65.537 |
| Fast 2,00, her 256 karede sıfırlama | 65.536 | 65.280 | 256 | 65.792 |
| Gerçek iki geçiş | 65.536 | 0 | 65.536 | 131.072 |

Fast 2,00 akışında ilk kareden sonraki kararlı karelerde paylaşılacak ikinci çağrı yok. Aynı karede ViT ara verisini yeniden kullanmak gerçek iki geçiş için araştırılabilir. Mevcut aktivasyon belleğinde ilk geçişin sonucu başka yazımlarla bozulabilir. Geçiş girdileri farklı olduğundan doğru ara alanı korumak bile eşdeğer görüntüyü garanti etmez. İkinci geçişin kendi kısa yol girdisi, ara belleğin yaşam süresi ve GPU senkronizasyonu doğrulanmadan paylaşım etkinleştirilmedi.

## Tekrarlama ve sınırlar

Linux, C++20, ASan ve UBSan kullanıldı. `LEMMYLEVNI_VULKAN_HEADERS` Vulkan-Headers include dizinini göstermeli. Yerel ortamda LeakSanitizer ptrace altında başlayamadığı için yalnız bu çalıştırmalarda sızıntı taraması kapatıldı.

```sh
python3 -B tests/lemmylevni2/mochi22.py --ref 51c9e0a75cec923a9ffc1da4ad832c0cd858244f
python3 -B tests/lemmylevni2/mochi22.py
python3 -B tests/lemmylevni2/mochi22.py --long
```

İlk komut eski kaybı yakalayarak başarısız olmalı. Varsayılan çalışma üç yolu 4.096'şar, uzun çalışma 65.536'şar kareyle deniyor. `input217`, `bridge217`, `reuse217`, `cronos216`, `keep217`, `drs217`, `fast_controls217`, `fast_warm217`, `origin216`, `capture216` ve `case218` denetimleri geçti. Windows derleyicisi `cl` burada bulunmadığından `compose214.py` çalışmadı. Fiziksel GPU, Windows WARP, oyun içi kare kalitesi ve giriş gecikmesi bu Linux sonuçlarının kapsamı dışında.

