# Call of Duty 2 • DX9, x86 köprü ve çözünürlük

## Hangi geçiş kayda girdi?

Kaynak, oyuncunun 00:21:31–00:32:52 oturumu. `OptiScaler.log:1` sürümü `decfce1` olarak bildiriyor. Bu kayıtta Sade 3,00 kullanılmış. Sade 2,00 ile yeni paketin oyun ölçümü bulunmuyor.

* `dx9-x86.log:115–124` ve `dx9-host.log:453–457,532` aynı 000A07D0 penceresini gösterir. Oyun 964, yardımcı süreç 13480. 32 bit D3D9, biçim 21 (A8R8G8B8), 2560×1440, sistem belleği, Pipelined=false, sunum aralığı 0. Yüzey 1 hazır olduğunda saat 00:21:32.004. İlk yardımcı sunumu .155 ve onayı .156. Aradaki 152 ms açılışa ait. Son 45.000 numaralı sunum başarılı.
* `dx9-transfer.log:2473–2922` boyunca nesil 1 sabit. Her iki uçta 75 × 600 aktarım, geçersiz veya düşen aktarım ölçümü sıfır. İkinci yardımcı süreç, başka DX9 boyutu, başarısız ResizeBuffers veya cihaz kaybı görünmüyor. Özgün sunuma dönen kare sayısı günlükten tam çıkarılamıyor.
* `mochizuki_nr.log:754–881` içinde aynı model oturumunda 17963385364513916, üç etkinleşme var. 785, 829 ve 864. Silver Optimized, her hazırlamada 34 ACO isabeti. Optik akış ve sentetik derinlik kullanılıyor, gerçek derinlik yok. Bu yol #503'e uygun değil.
* `OptiScaler.log:396–411` ve `mochizuki_nr.log:805,840` merkez ağırlıklı NR ağının iç boyut değişimini doğrular. İlk seçimden ilk ağ hazırlanıyor iletisine yaklaşık 96 ms geçti. Bunu tek başına shader derleme süresi sayamayız. Yeni ağ hazırlanırken çağrılarda yeni NR sonucu oluşmadı.

| İç boyut | Sonuçsuz çağrı | İlk doğru etkin boyut | Bildirilen süre |
|---|---:|---:|---:|
| 2560×1440 → 2240×1344 | 136 | 137. çağrı | 1.140 ms |
| 2240×1344 → 2560×1440 | 140 | 141. çağrı | 1.047 ms |

Toplam 276 çağrı. Görüntünün sunulamadığı ya da oyunun kare göndermediği süre bu sayıdan hesaplanamaz. `DX9Span217` içindeki 15.600–16.199 numaralı aktarım penceresinde P95 / P99 / en uzun süre, x86 tarafında 15,234 / 15,476 / 107,556 ms ve yardımcı süreçte 11,900 / 12,128 / 104,198 ms. `OptiScaler.log:420,422` içindeki ilgili 30 saniyelik pencerelerde NR çağrı aralığı en çok 108,316 ms, XeFG girdi aralığı 112,162 ms. Her birinde 50 ms üzerinde bir olay var, dolayısıyla 100 ms üzerinde de bir olay var. 33,3 ms üzeri sayısı bu özetlerde yok. NR, XeFG ve DX9 sayaçları ayrı. Bir çağrıyı başka akışın aynı sıra numarasıyla eşleştirmedik. İlk kararlı üretilen kare, tarama ve gerçek giriş gecikmesi bu kayıtlarla saptanamıyor.

## Gerçek DX9 sıfırlaması için ayrı düzeltme

Reset ve ResetEx öncesinde bekleyen sunumun yanıtı alınır ve yüzey bırakılır. Reddedilen reset aralığı ve pencere biçimini değiştirmez. Yeni geçerli girdi gerçek yüzeyin boyutuyla yeniden bağlanır. Başarısız yakalama sırasında aygıt kaybı doğrulanırsa yardımcı süreç korunur. Yeni bekleme, kuyruk boşaltma, son görüntüyü eski boyuttan çekme veya zamanlama değişikliği yok.

Köprü, doğru kare kimliğiyle birlikte güncel nesli de ister. Ana bilgisayar tek örnekli, tek düzeyli yüzeyi, boyutunu, biçimini ve paketli satır boyunu denetler. Ayrı DX9 yardımcı bağlamında boyut değişiyorsa önce eski görünüm bağlarını bırakır. Boyut ve tel biçimi aynıysa yeniden ResizeBuffers çağırmadan yeni nesil için geçmiş sıfırlama bildirimini gönderir. Diğer API'lere bu bildirim gitmez. Bildirimsiz boyut değişimi ve GPU tamamlanma eşikleri köprüde değiştirilmedi.

## Karşılaştırma ve tekrarlama

`python3 -B tests/lemmylevni2/dx9_reset222.py` gerçek Drop, Ensure, Answer ve Host::Build yeniden bağlama kodunu sınar. D3D nesneleri ve sürücü yanıtları CPU üzerinde benzetilir. Eski iş dalı kaynağı aynı testte `--root <d0cff78-kökü>` ile seçilebilir. 1.024 geçiş içerir.

| Başarısız kontrol sayısı | d0cff78 | Düzeltme |
|---|---:|---:|
| Aynı boyutta yeni neslin geçmişi | 257 | 0 |
| Bağlı eski RTV ile resize | 1 | 0 |
| Eski nesil yanıtı, kare ve bırakma | 2 | 0 |
| Yinelenen nesil veya geçersiz tanım | 8 | 0 |
| Toplam, 4.628 kontrol | 268 | 0 |

Bunlar ayrı üretilmiş hata koşullarıdır. Oyun günlüğünde bu hataların gerçekleştiğini göstermez. Ek olarak `dx9_overlap217.py`, `dx9_transfer216.py`, `bridge_wait216.py`, `cod220.py`, `hitch217.py`, `tests/latency219.cpp` ve `tests/latency220.cpp` çalıştırıldı. Son iki program C++20, -O2 ile derlendi. 2.991.000 benzetim karesinde 6.000 denemenin hiçbirinde kalıcı bekleme gözlenmedi. İsteğe bağlı geç başlatma açık / kapalı sentetik A→B→A karşılaştırmasında 6 çizelgenin 5'inde bir kare 6,6–7,0 ms daha geç geldi. Aynı boyut sıfırlamasında bu fark yoktu. Bu karşılaştırma paketler arası ölçüm değil.

Windows'ta `tools\test-x86-bridge.cmd` ile sanal reset reddini ve gerçek WARP bağlamında eski RTV bağlı 25 nesli sınayın. x86 MSVC ortamında açılmış tam ZIP ile aşağıdaki ikinci sınamayı çalıştırın.

~~~powershell
& tests\lemmylevni2\cod2_reset222.ps1 -Package $paket -Warp $warpBin
~~~

Her çalıştırma x86 klasik D3D9 ve D3D9Ex için ayrı kurulum yapar. Klasik yol sistem belleği ve eşzamanlı yanıt kullanır. Ex yolunda paylaşımlı doku desteği yoksa gerçek kullanılan yol raporlanır. 1024×768, 1920×1080, 2560×1440 ve geri, aynı boyut, biçim değişimi, tam ekran isteği, küçültme ve geri getirme, geçersiz reset ve yeniden deneme var. Uygulama sırası, yüzey tanımı, her yanıt, yardımcı süreç sayısı ve özgün sunuma dönüşü doğrular. Süreler QPC ile ölçülen uygulama Present çağrılarıdır. Otomatik köprü sınamasında NR ve FG test kopyasında kapalı. Gerçek Alt+Tab ve cihaz kaybı için ayrıca donanım denemesi gerekir.

Destekli bilgisayarda aynı komutta `-Warp` yerine `-Hardware -Flow 0 -FG off -Frames 180 -Rounds 4` kullanılabilir. Flow 0 FidelityFX, 1 F5. FG seçenekleri off, xefg ve openfg. OpenFG için yetkili yerel `-NvngxDlssg` yolu gerekir. Bu koşularda da bir köprü onayı NR sonucunu veya üretilen kareyi ispatlamaz. Yeni oyundan saatleri eşlenmiş gerçek ağ ve FG telemetrisi yokken 276 çağrının sıfıra düştüğü, görüntünün kesintisiz olduğu ya da yeni paketle oyunda gecikmenin düştüğü sonucuna varılamaz.

## Aynı girdide iç çözünürlük değişimi

Gerçek kayıttaki DXGI 16 hareket RG32F biçimindedir. Jitter düzeltmesi yüzünden bu biçimi kullanan yol yalnız RG16F kabul eden geçiş kontrolüne takılıyordu. `c34ff293` yalnız doğrulanmış 8 bit BGRA/RGBA geçişinde gereken hareket depolamasını da kapsar. Biçim, tutulan tamponlar, hareket ölçüsü, eşleşen geometri, bellek bütçesi, zaman aşımı ve kesim korumaları sürer. Bilinmeyen yerleşim reddedilir. Geçiş sırasında eski ağ o anki yeni girdiyi işler. Bu sırada son görüntü tekrarlanmaz. Yeni ağ hazır olunca atomik değişim yapılır.

`foveation210.py` derlemenin tamamlanma sırasını denetleyip gerçek uygunluk kararını verdi. Eski kabul denetimi iki isteği reddetti. Yeni durumda 136 + 140 geçerli çağrı güncel girdiyle işlendi, sonuçsuz çağrı ve en uzun kesinti sıfır, iki ağ değişimi gerçekleşti. İç boyut değişikliğiyle aynı çağrıda ilk eski ağ sonucu alınır. Yeni hedef ağın hazırlanma süresinin kısaldığını göstermiyor. Fiziksel çözünürlük değişirken eski görüntüyü büyütüp kullanma izni sağlamaz.

`present_skip.cpp.in` aynı boyuttaki reseti ilk geçerli karede bir defa tüketmeyi denetler. Geçersiz kare bunu tüketmez. `bridge_rebuild.py` 24.000 aşamada eski tanım, hatalı yanıt ve yanlış boyut değişikliği bulmadı. `nr_fence.py` 30.000 devralmada fazladan bekleme ve erken bırakma bulmadı. A→B→A zamanlama modelinde korunan yolda 0–1 geç kare ve en fazla 7 ms ek süre görüldü. Bilinçli hatalı yanıt alma seçenekleri ayrıca başarısız olmalıdır. Süreler sentetik model girdileridir. Fiziksel kartta P95, P99, en uzun geçiş ve eşikleri yeniden ölçmek gerekir.
