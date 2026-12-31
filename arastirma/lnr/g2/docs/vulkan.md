# G2-S ve G2-F hesap yolu

Bu testte Vulkan bağımsız çevrimdışı çıkarım yapar. Neverball içi canlı yol OpenGL kullanır. Her iki yol aynı G2-S için `LNG2` sürüm 2, G2-F için `LNG2` sürüm 3 dosyasını okur. Kayıt eşliği, kalite, sahneye müdahale ve donanım hızı ayrı sınavlardır.

## Biçim ve bağımsız yürütme

- Girdi ve çıktı HWC, piksel sırası üst soldan satır öncelikli RGB, little endian FP32, doğrusal tam aralık BT.709 [0,1], aynı boyut. Alfa, ses, etiket ve ileri kare gerekmiyor. Boyutlar pozitif ve en çok 4096, alan en çok 4096×2160. Yeniden boyutlandırmada veya model değiştiğinde yeni oyuncu süreci başlatılır. Oturumlar arasında veri kalmaz. Tek kareli ağın zamansal durumu yok.
- G2-S model başlığında beş little endian 32 bit sözcük var. Dört bayt `LNG2`, sürüm 2, gizli genişlik C (8, 16, 32), parametre sayısı 9C²+32C+3, yükün FNV-1a 32 değeri. Taşınan dosya ayrıca SHA-256 ile tanımlanır. Yük FP32 OIHW sırasıyla 3→C 3×3 evrişim ve C ofseti, C→C 3×3 evrişim ve C ofseti, C→3 1×1 başlık ve üç ofset. İlk iki katmanda ReLU. İşlem, kenar kopyalama, X + Δ ve [0,1] kırpma ile tamamlanır. Giriş ya da ağırlık sonlu değilse, ağırlıklar ±8 dışındaysa, sürüm, şekil veya sağlama özeti uyuşmazsa yükleme durur.
- `g2vk MODEL W H [layers|bench] [fp32|fp16] [stripe=64] [fuse]` standart girdiden kareleri okur. Varsayılan çıktıda yalnız Y, G2-S için `layers` ile sırasıyla ilk ve ikinci ReLU sonrası HWC özellikleri, Δ ve Y ikili olarak gelir. Tanıda kare başına çıktı 1 GiB ile sınırlıdır. `bench` görüntü geri okumasını ve stdout yazımını kapatır. Başarıda stderr JSON ölçümü, hatada sıfır dışı dönüş kodu ve açıklama alınır. `g2cpu MODEL W H [layers]` aynı veri düzenini kullanır.
- CMake'te Vulkan seçeneğiyle `runtime/vk` eklenir. Derleme için CMake 3.18+, C++17, Vulkan başlıkları ve yükleyici, glslang veya glslangValidator gerekir. CMake kendi SPIR-V dosyalarını ikiliye gömer. Khronos doğrulama katmanı ile ek denetim yapılabilir. Bu çalışmada Debian 13, GCC 14.2, Vulkan 1.4.309, glslang-tools 15.1.0, Mesa 25.0.7 lavapipe (LLVM 19.1.7) kullanıldı. Khronos bileşenleri Apache-2.0, MIT veya glslang'ın BSD ailesi bileşen lisansları, Mesa ilgili bileşen lisansları kapsamındadır. Önceki deneyin yerel SDK'sı yalnız okundu. Kaynak ağacında SDK dağıtılmıyor. Aygıt ve tampon yönetimi, ilk nesilde yazdığımız genel Vulkan kurulum kodunun bağımsız G2 uyarlamasıdır. Derleme A1 kaynak dosyalarını açmaz.

## Bellek, hassasiyet ve ölçüm

`device.h` hesap kuyruğu, zaman damgası desteği ve altı storage-buffer bağlama yeri gerektirir. İşlem ilk ayrık aygıtı, ayrık aygıt yoksa listede ilk aygıtı seçer. FP16 seçeneği `shaderFloat16` olmadan hata döner. FP16 ürünleri FP32 toplanır. Girdi, ara depolama ve bileşim FP32. G2-S için dört ağırlık tek vektörde, son grupta kullanılmayan kanal sıfır. Dönüşüm model yüklenirken yapılır. `convolve.comp` tam çözünürlükte şeritler işler. İlk özellikte şerit başına ve sonuna birer ek satır, komşu örneklerde küresel koordinat ve gerçek kare sınırı kullanılır. Böylece ikinci evrişim şerit birleşimini sınır sanmaz.

G2-S için W×H=P, şerit yüksekliği S, son şeritte gerekirse daha az. Görüntü geri okumasız yaklaşık tampon gereği model ve hizalama dışında 72P + 4WC(2S+2) bayt. Üç ayrı konak yükleme alanı ve cihazda X, Δ, Y birer 12P bayt. İki paylaşılan ara tensör yüksekliği S+2 ve S. Yalnız Y kaydında üç yuvaya 36P bayt, tüm ara tensörler kaydediliyorsa üç yuvaya toplam 3P(8C+24) bayt eklenir. Kuyruk bariyerleri önceki okumalar tamamlanmadan paylaşılan alanın yeniden yazılmasını önler. Üç komut tamponu bir kez kaydedilir. Konak yalnız dolmuş yuvayı yeniden kullanırken veya sonda kalan sonuçları boşaltırken fence bekler.

Beş gecikmeli GPU zaman damgası yükleme, ağ, bileşim ve geri okumayı ayırır. `layers` içindeki ara özellik kopyaları ağ süresini etkiler. `bench` modunda son iki işaret arasındaki fark gerçek bir geri kopya değildir. `total_ms` ilk ve son aygıt işareti arasındadır. `read_ms`, `validate_ms`, `submit_ms`, `wait_ms`, `write_ms` ve tüm dosya döngüsünü kapsayan `wall_ms` konak ölçümleridir. Örtüşen süreler toplanmaz. `heap_*`, VK_EXT_memory_budget ile yerel yığın tahminidir, desteklenmezse −1. `heap_end` tampon bırakıldıktan sonra, cihaz kapanmadan okunur. `peak_alloc_bytes` yalnız uygulamanın kendi tamponlarını, CPU eşlemeli alanlar dahil gösterir. Sıfır canlı tampon sayısı uzun süreli sızıntı kanıtı sağlamaz.

## Tekrarlama ve kanıt

`G2_VULKAN_EXE` denenecek ikilinin yoludur. `python3 -m unittest discover -s tests -p test_vk.py -v` 133 satırlık tek sayılı boyutta 1, 17, 64 ve 128 satırlık bölmeleri, yalnız Y, ara tensör, geri okumasız ölçümü ve bozuk verileri sınar. `vk_check.execute(model, cpu, vk, work)` önceden yazılmış `configs/thresholds.json` eşiklerini okur. PyTorch modeli gönderilen parametrelerden çözüp yeniden dışa aktarınca bayt eşitliği arar. 1×1, çift, tek ve şerit sınırını geçen boyutlarda 2, 4, 127 ve 5 kare işler. Sonunda ilk girdinin yeniden verilmesiyle geçmiş sızıntısını denetler. Sayısal eşlik, ufak oyunda görülen etkinin ya da eğitim verisindeki başarının ölçümü değildir.

- [Tüm özetler](../evidence/vulkan-summary.json) ve [sıkıştırılmış ham tensör hata kayıtları](../evidence/vulkan-parity.json.gz). `control16` ve `control32` rastgele çıkarım denetimleri. Pilot, s8, s16, s32 eğitilmiş modeller. Eğitimli s8/s16/s32 için PyTorch–CPU maksimum 1,073×10⁻⁶, CPU–Vulkan FP32 ölçülen tüm tensörlerde sıfır. Karma FP16 iç tensörlerde en çok 0,001192, Y'de en çok 0,000338. Bunlar lavapipe sonuçlarıdır.
- [Maliyet hipotezi](../evidence/vk-plan.md) ve [kısa ölçüm](../evidence/vulkan-profile.json). `vk_profile.measure(model, vk, work)` üç koşulda aynı girdiyi kullanır. Bir ilk kare, iki ölçüm karesi ve eşzamanlı yazılım işleri nedeniyle istatistikler yalnız ön incelemedir. Gerçek kartın VRAM'i, oynanış FPS'si, Silver maliyet farkı ve girişten ekrana gecikme bu Vulkan çalışmasıyla ölçülmedi.

## G2-F ve sürüm 3

Başlık sırasıyla `LNG2`, 3, 8, 41, yükün FNV-1a 32 değeridir. 20 baytı izleyen 164 bayt FP32 little endian dizinin ilk 24 elemanı [8,3] OI ağırlık, ardından 8 ofset, ortak [1,8] çıkış ağırlığı ve bir ofset gelir. Görüntü biçimi G2-S ile aynı. Merkez X ve sol, sağ, üst, alt komşular L,R,T,B alınır. Her renk kanalında ayrı işlem yapılır. D = (L+R+T+B)/4 − X ve z = (|D|, |L−R|+|T−B|, |(L+R)−(T+B)|). Gizli katman ReLU, doğrusal çıkış g ise [0,1] aralığına kırpılır. Δ = gD ve Y = kırp(X+Δ). Aktarım eğrisi uygulanmaz. `layers` çıktısında her karenin sırası H×W×3×8 gizli aktivasyon, H×W×3 g, Δ ve Y. Son üçü aynı H×W×3 biçimindedir.

`gate.comp` üç kanalı birlikte yürütür. Özellikleri hedef boyutta hesaplar ve tanı dışında geçici tensörlere aktarmaz. FP16 yalnız eğitimli katmanların çarpımlarına uygulanır. Ağırlık, ofset, toplam, komşu farkı, gD ve Y işlemlerinin kalanı FP32. Şerit dışındaki komşular tüm kareden okunur. G2-F'ye özel isteğe bağlı `fuse`, Y üretimini ağ ile birleştirir. Bu durumda model süresi bileşimi de içerir. Bileşim aralığı yalnız işaret maliyeti içerir. Geri okumasız temel ayırma 72P + 172 bayt, birleşik yol 60P + 176 bayt. Hizalama ve sürücü ek masrafı hariç. Aynı şeritte 1080p ve 1440p denemeleri sırasıyla 24.883.196 ve 44.236.796 bayt tasarrufu doğruladı.

- [Sayısal karşılaştırma](../evidence/vulkan-v3.json) ve [ham ölçümler](../evidence/vulkan-v3-parity.json.gz). Aynı derlemede G2-S dört modelle yeniden doğrulandı. `mock-f` tohum 777 ile rastgele tanı ağıdır. Eğitimli `fast.g2` için bütün aktivasyonlarda en büyük mutlak fark PyTorch–CPU 1,193×10⁻⁷, CPU–Vulkan FP32 sıfır, karma FP16 0,001282, yalnız Y'de 0,000313. İlk dört dizide 138 kare, birleşik ve ayrı yollar iki hassasiyette bit eşit.
- [Kontrol noktası ve uzun dizi](../evidence/vulkan-fast-chain.json). İlk ağ çıktılarının yeniden dışa aktarımla eşitliği test edildi. Birleşik yolda 1201 karelik ayrı sentetik dizide her 50 karede aynı girdi bütün tensörlerde aynı çıktıyı verdi. Karma FP16 için en yüksek hata gizli tensörde 0,001302 ve Y'de 0,000318 altında kaldı.
- [G2-F kısa maliyet deneyi](../evidence/vulkan-fast-profile.json). 1080p / 1440p toplam cihaz süresi p50, 64 satır FP32 172,56 / 306,80 ms, FP16 526,91 / 570,00 ms, 128 satır FP32 150,66 / 283,29 ms, 64 satır FP32 birleşik 98,38 / 330,26 ms. FP16 azalma hipotezi başarısız. Birleşim iki boyutta tutarlı hız kazancı göstermedi. Eşzamanlı yük altında her koşul için yalnız iki ölçümle varsayılan yöntem değiştirilmedi.

G2 dizininde yerel Vulkan SDK yüklüyse aşağıdaki komutlar iki ağı da sınar. `G2_STUDY` için G2-S deney dizini, `G2_FAST_STUDY` için `fast-391` eğitim dizinini içeren klasör verilirse kontrol noktaları da doğrulanır.

```sh
cmake -S . -B .work/vk-build -DG2_VULKAN=ON -DCMAKE_BUILD_TYPE=Release
cmake --build .work/vk-build -j2
export G2_CPU_EXE="$PWD/.work/vk-build/g2cpu"
export G2_VULKAN_EXE="$PWD/.work/vk-build/runtime/vk/g2vk"
python3 -m unittest discover -s tests -p test_vk.py -v
python3 - <<'PY'
import os, vk_check, vk_profile
cpu, vk = os.environ['G2_CPU_EXE'], os.environ['G2_VULKAN_EXE']
for model in ['pilot','s8','s16','s32','fast']:
    vk_check.execute('models/'+model+'.g2', cpu, vk, '.work/check')
vk_profile.measure('models/fast.g2', vk, '.work/profile')
PY
```
