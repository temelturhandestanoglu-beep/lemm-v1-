# Kaynak ömrü ve kararlılık

**Geometri önbelleğinde ve işaretleri tamamlanan köprülerde eşdeğer dönüş noktalarında sürekli artış gözlenmedi.** x86 sunum aralığı tablosundaki [şüpheli RAM tutma](KOPRU.md) ayrı bir bulgudur. Oyun ve x64 yardımcısının fiziksel bellek kullanımı ölçülemedi. Bu kaynak ölçümlerinden N’ye eklenen ürün hatası yok.

## Kapsam ve tekrarlama

Denetim 2.1.22 için `63312fbb6eed0e4ce8f803119dc171c88f5ac9be`, ortak geçişler için 2.1.21’de `9532cdcd5d791e10b106ff6b1c886a3a044bd35a` kaynaklarının ayrı arşiv kopyalarını kullandı. Linux x86-64, Python 3.12.14 ve GCC 14.2.0 ile tek mantıksal çekirdeğe sabitlenen denemeler başka derlemelerle eşzamanlıydı. Süreler yük altında geçen duvar saatidir. Karşılaştırmalı hız sonucu çıkarılmamalı.

```sh
# İki özgün ağaçta ömür testi için yalnız yeni omur222.py dosyası eklenir.
D="$(mktemp -d)"
python3 -IB tests/lemmylevni2/omur222.py "$D/omur.csv"
# Aşağıdaki komut denetim dalında analiz aracını sınar.
python3 -IB tests/lemmylevni2/kaynak222_test.py -v
```

[Ömür testi](../../../tests/lemmylevni2/omur222.py) üç ayrı CPU çalıştırılabilir dosyasını ASan ve UBSan ile derler. LeakSanitizer çıkışta açıktır. Her birinde 20 bağımsız süreç, 60 saniyelik süreç zaman aşımı ve çıkış kodu denetimi uygulanır. Aynı girişleri tekrarlayanlar ek kapsam sayılmaz. Denetim dalındaki ürün dosyalarına yazılmaz.

- **Olay dizisi.** [soak220.cpp](../../../tests/soak220.cpp) her açılışta aynı 864.000 kaynak dönemi ile 1.080.000 ek denetleyici dönemi benzetir. NR bayrağı 500, FG bayrağı 200 kez değişir. 100 boyut değişimi, 100 devam, 1.000 yapay eksik sonuç ve toparlanma, 2.052 geçersiz referans reddi ve ek yükte 300 eksik olay doğrulanır. Girdi sabittir. 20 tekrar için yeni tohum kapsamı yoktur.
- **Geometri.** [cronos216.py](../../../tests/lemmylevni2/cronos216.py) içindeki gerçek `RetireGeometry`, `FreeBuried`, `CheckAlternate` ve `RestoreAlternate` kesitleri sahte GPU zaman çizelgeleriyle çalışır. İlgili [ürün kaynağında](../../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) 2977, 3620, 4144 ve 4239. satırların çevresine bakın. A, DXGI 10 ve B, DXGI 26’dır. Üç çözünürlüğün her birinde sabit boyut, B’de 2240×1344’e geçiş ve yüksek bellek baskısı ayrı tutuldu. Bunlar geometri ve biçim denemeleridir. CoD2 iç ağ geçişi için ayrı test kullanılır. Tohumlar 1–20, aralıklar 1–1.000 sanal ms. Her koşulda bir ısınma turu ve 100 A→B→A karşılaştırması var. 20 × 9 × 100 = 18.000 karşılaştırma, her birinde iki geçiş. Her iki kuyruk zaman çizelgesinde tamamlanma doğrulandıktan sonra A örnekleri alınır. Kapanışta sahte referansların tamamının sıfıra indiği ayrıca doğrulanır.
- **Köprüler.** [bridge221.py](../../../tests/lemmylevni2/bridge221.py) denetimleri ardından, süreç başına 100 döngüde sahte DX11 ve Vulkan tamamlanma işaretleri geciktirilir. DX11’de her seferinde aynı anda 1–16 bekleyen nesne bulunur. Döngü başına 100 sorguda kanıt gelmedikçe hiçbiri bırakılmaz. Vulkan’da aynı cihaz, geri kopya ve aygıtın boşta olduğuna dair başarılı bir sorgu gerekir. Tohumlar 1–20 yalnızca bekleyen DX11 nesne sayısını kaydırır.

İlk kısıtlı denemedeki 14 betiğin 13’ünde `LeakSanitizer does not work under ptrace` hatası oluştu. Bu çalışma ortamı hatası N dışında tutuldu. Aşağıdaki sonuçlar LeakSanitizer açık, ptrace katmanı olmadan tamamlanan doğrulamalardan alındı. İlk ömür testi geliştirilirken sahte DX11 çitinde gerçek kesitin kullandığı `Get()` yöntemi eksikti. Sahte nesne tamamlandı, ürün koduna dokunulmadı. Yarım koşular toplamda yoktur.

### Yerel sonuçlar

[Ömür ölçüleri](kaynak-omur.csv) iki sürümde de 60/60 sürecin 0 ile kapandığını gösterir. Her sürecin normal sonu planlanan olay sayısına ulaşmasıdır. Süreler işlemlerin başlatılmasından sonlanmasına kadar ölçüldü, derleme dahil edilmedi. 60 eşleşmenin her birinde üretilen olay özeti, önbellek satırı veya bırakılan nesne sayısı iki sürüm arasında aynıydı. Bu örneklerde 2.1.21’e göre kaynak ömrü gerilemesi gözlenmedi.

| CPU deneyi | Süreç / sürüm | 2.1.22 toplam sn | 2.1.21 toplam sn | Sürüm başına sonuç |
|---|---:|---:|---:|---|
| Olay dizisi | 20 | 120,717 | 71,509 | 38.880.000 dönem, yinelenen aynı dizi |
| Geometri | 20 | 3,857 | 3,154 | 18.000 ölçülü dönüş, 180 ısınma |
| Köprüler | 20 | 6,430 | 4,054 | 2.000 dönüş, 16.960 gecikmiş DX11 nesnesi bırakıldı, bakiye 0 |

Ömür CSV’sinde `olcum_ozeti` sütununda olay dizisi için iki dönem sayısı, geometri için dokuz koşulun ham ölçüm satırının UTF-8 SHA-256 özeti, köprü için bırakılan nesne sayısı yer alır. Testin ürettiği ham `cache` satırında ayraç ` | ` ve sıra genişlik, kip (0 sabit, 1 değişken, 2 baskı), ilk/tepe/son bayt, ilk/tepe/son nesnedir. Ayrı ölçümdeki 20 çalışmanın 120,717 saniyesi tek süreçte geçirilmiş zaman sayılmaz.

[Özgün testlerin komutları, UTC başlangıçları, süreleri, çıkış kodları ve birleşik stdout/stderr özetleri](kaynak-test.csv) 2.1.22 kopyasına aittir. Derlemeler dahil toplam 694,601 sn. 19 komutun 18’i eksiksiz, 1’i kısmen çalıştı. 19’u da 0 döndürdü. Bir sürücü alt adımı atlandı. Tamamlanan alt adımlarda başarısızlık yok. Bu tabloda yeniden çalıştırılan testlerle ana denetimin ortak alt denemelerini toplamayın. Ortam değişkenleri `SANITIZE=1`, `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`, `UBSAN_OPTIONS=halt_on_error=1`. Betikler kendi derleme bayraklarını seçer. Her alt deney sanitizer kullanmaz. `LEMMYLEVNI_VULKAN_HEADERS` için Vulkan-Headers `69adb3b9f65bd88e3b1794dc04dd3a9de660f13b` altındaki `include` dizini kullanıldı. Linux ortamında MSVC ve Windows WARP gerektiren `stability_win222.py` çalıştırılmadı.

## Kaynak sayaçları

Aşağıdaki MiB, çalışma zamanının **yedek geometri tahminidir**. Canlı nesne sayısı testin referans tuttuğu sahte tampon ve görüntüleri kapsar. Nesne sayısıyla bayt ölçüsü farklı kapsamları gösterir. Her satırda her çözünürlük için 20 ayrı süreç, süreç başına 101 A ve 101 B noktası kullanılır. Başlangıç ilk ısınma dönüşü, tepe tüm ölçülen A ve B noktaları, son 100. karşılaştırmadır.

| Durum | Başlangıç / tepe / son MiB | Tepeden son noktaya bırakılan MiB | Son eksi ilk MiB | Nesne ilk / tepe / son | MiB/döngü |
|---|---|---:|---:|---|---:|
| Sabit 1920×1080 | 110,742 / 110,742 / 110,742 | 0 | 0 | 13 / 13 / 13 | 0 |
| Sabit 2560×1440 | 196,875 / 196,875 / 196,875 | 0 | 0 | 13 / 13 / 13 | 0 |
| Sabit 3840×2160 | 0 / 0 / 0 | 0 | 0 | 6 / 7 / 6 | 0 |
| B çözünürlüğü değişken, üç başlangıç boyutu | 0 / 0 / 0 | 0 | 0 | 6 / 7 / 6 | 0 |
| 16.000 MiB bütçede 14.800 MiB kullanım benzetimi, üç boyut | 0 / 0 / 0 | 0 | 0 | 6 / 7 / 6 | 0 |

Sabit boyutta aynı A noktalarının sayaç dalgalanması sıfır. Tamamlanma sonrası ertelenmiş liste boş. Yedek geometri saklanmadığında B’deki ek nesne A’ya dönünce bırakılıyor. Sabit boyutta önbelleğin dolduktan sonra tutulması beklenen davranış. Sıfır görülen satırlarda etkin görüntünün kendisi yine bellek kullanır. Fiziksel MiB/dakika, gerçek oyun içi kare, gerçek GPU süresi ve işletim sistemi önbellek etkisi bu deneyle ölçülemez.

## Bekleme ve sahiplik sınırları

- **KAY-DX11, izleme, N dışında.** [IFeature_Dx11wDx12.cpp 748–799](../../../OptiScaler/upscalers/IFeature_Dx11wDx12.cpp#L748) tamamlanmamış işin komut listeleri, tahsis ediciler, önbellek, yardımcı nesne ve işaretçisini `Pending` içine taşır. [BridgeWait221.h](../../../OptiScaler/upscalers/BridgeWait221.h) içindeki `Poll` tamamlanana kadar nesneyi korur. Tek bir bekleyenin 1.000 yoklaması bir nesne tuttu. Yeni iş biriktikçe tutulan sayı da arttı, tamamlandığında sıfıra döndü. Test, gerçek `Finished` kararını ve `Poll` kodunu kullanır. COM kaynakları, zamanlayıcı ve aygıt taklittir. Süresiz yanıtsız cihazdaki gerçek birikim ölçülemedi. Bekleyen işleri erken serbest bırakmayın.
- **KAY-VK, izleme, N dışında.** [BridgeRetired](../../../OptiScaler/upscalers/IFeature_VkwDx12.cpp#L2143) ile [CanDrain ve CanSwitch](../../../OptiScaler/upscalers/FeatureProvider_Vk.cpp#L142) işaretler eksikse geçişi reddeder. Tek bağlamda 10.000 engellenmiş geçiş bir bekleyen nesne tuttu. Son işaret ve aygıtın boşta olduğu doğrulanınca liste boşaldı. [Tanıtıcı erken kapatılırsa](../../../OptiScaler/inputs/NVNGX_DLSS_Vk.cpp#L1070) artık doğrulama yapılmayabileceği için kaynaklar süreç çıkışına kadar bilinçli korunabilir. [Sonraki DLSS_on12 seçimi](../../../OptiScaler/upscalers/FeatureProvider_Vk.cpp#L74) engellenir. Aynı karar, yeni işaretlerin alındığı olağan toparlanmadan ayrıdır. Bu istisna kaynak okumasıdır. Gerçek bellek miktarı, süresi ve kullanıcıya yansıyan tekrarlı birikim kanıtlanmadı.
- **KAY-NR, N dışında.** [memory213.py](../../../tests/lemmylevni2/memory213.py) 100.000 iptal, boşaltma ve bırakma neslinde bekleyen 7/7 referansı korudu, boşaltma sonrası eski referans sayısı sıfıra indi. [nr_fence.py](../../../tests/lemmylevni2/nr_fence.py) bir milyon beklemede aynı olay nesnesini kullandı. 30.000 devirde erken bırakma ve tamamlanma sonrası kalan nesne sayısı sıfır. [runtime222.py](../../../tests/lemmylevni2/runtime222.py) 1.000 sahte zaman aşımı veya aygıt kaybı sonucunda nesneleri koruyup ilk başarıda dört nesneyi bir kez bıraktı.
- [budget217.py](../../../tests/lemmylevni2/budget217.py) eski Cronos izinden 74 aralığı (430.010 ms kaynak zaman çizelgesi) oynattı. Ek 86.400 sanal adımda 86.376 isabet, 24 ıskalama, 24 baskı tahliyesi, son 0 ve tepe 221.184.000 bayt. Bu sayaç, 4K hareket tamponu kullanılan başka bir düzeni kapsar. Oyun P99 ölçümü sağlamaz.
- [stability222.py](../../../tests/lemmylevni2/stability222.py) 24 eşzamanlı yeniden deneme, iç içe tanımlayıcı sahipliği, 80.000 özellik olayı ve 1.000 reddedilen DX12 bırakma tekrarını doğruladı. [queue_reentry222.py](../../../tests/lemmylevni2/queue_reentry222.py) 7 ayrı girişte 5 saniyelik sınırı aşmadı. [nr_overlap222.py](../../../tests/lemmylevni2/nr_overlap222.py) iptal, tekrar değerlendirme ve 1.000 gecikmiş listeyi geçti. [aco_recovery222.py](../../../tests/lemmylevni2/aco_recovery222.py) A01–A16 arasında RAM, VRAM, cihaz kaybı ve Optimized boyut geri dönüşü yollarını geçti. [bridge_rebuild.py](../../../tests/lemmylevni2/bridge_rebuild.py) sahte DXGI ile 24.000 aşama, [bridge_wait216.py](../../../tests/lemmylevni2/bridge_wait216.py) sahte DX9 ile 4.096 güncel kare denedi.
- [vram220.py](../../../tests/lemmylevni2/vram220.py) gerçek `Image` ve `ProductRuntime` kurucularını sahte Vulkan çağrılarıyla çalıştırdı. Dokuz hata noktası × üç hata sınıfı × 100 turda 2.700 başarısız kuruluma karşılık sızan sahte tahsis sayısı 0. Ayrıca 100 başarılı değiştirme ve üç kontrol yapıldı. [fg221.py](../../../tests/lemmylevni2/fg221.py) 9.000 kısmi tahsis, 1.000 başarısız yeniden boyutlandırma, 56.000 çarpan isteği ve 2.000 XeFG HUD devri sonunda sahte doku kalmadığını doğruladı. 3.600 OpenFG 2×–3× sürücü çağrısı ve 4×–6× koruması burada sahte sürücüyle sınandı.
- [lifetime217.py](../../../tests/lemmylevni2/lifetime217.py) 19 yaş ve bütçe sınırını, 16 × (100 eksik + 128 geçerli) kareyi ve altı kapsam dışı yöntemi sahte Vulkan aygıtıyla denedi. Bekleyen kayıt tamamlanmadan görüntüler bırakılmadı. Geç çit tamamlandığında 25 görüntü geri verildi.
- [fast_warm217.py](../../../tests/lemmylevni2/fast_warm217.py) 128 canlı değişim, iptal, yeniden deneme ve bekleyen kayıtlarla ön hazırlık yolunu doğruladı. İz açıkken 163/163 oluşturma gözlendi, 63 uzmanlaştırma ve iki kontrollü hata kaydedildi. Alt testte dört sahte Vulkan ayarı, her birinde 200 dönüşüm, tahsis hatası ve iptal sınandı.
- [input_reuse217.py](../../../tests/lemmylevni2/input_reuse217.py) sabit sahiplikte 1.000 örnekte yeni görünüm, tahsis ve yazım sayısını sıfır ölçtü. Denetim koşulunda sırasıyla 2.000, 6.000 ve 6.000 görüldü. Geri kullanılan tanıtıcı, değişiklik, baskı ve bekleyen iş yolları sınandı. [pipe_cache217.py](../../../tests/lemmylevni2/pipe_cache217.py) 8 uyumsuz ve 4.160 bozuk önbellek örneğini denedi. Yerel sürücü alt adımı `glslangValidator` yokluğundan atlandı. Yazılımsal Vulkan işinin sonucu ayrı değerlendirilmelidir.

## Uzun WARP kayıtlarını okuma

[Çevrimdışı okuyucu](../../../tools/uzun222.py) sabit ve değişken yükü ayrı çiftler halinde işler. [İstemci](../../../tests/installed222/uzun222.cpp) yeşil çıktığında bile `samples.txt` tek başına modun kurulu olduğunu veya çıkış kodunu kanıtlamaz. İki karşılaştırma dosyasını aynı iş akışının aynı denemesinden alın. [İş adımlarında](../../../.github/workflows/uzun222.yml) kaynak, ZIP özeti, kurulu DLL, başlatılan kip ve iki işlem çıkışını doğrulayın. Kipleri ve çıkış kodlarını komuta bu kayıtlardan aktarın. Aşağıdaki örnek, yalnızca iki çıkış da 0 ise geçerlidir.

```sh
python3 -IB tools/uzun222.py --load steady --off sabit-kapali.txt --installed sabit-kurulu.txt --off-exit 0 --installed-exit 0 --out sabit
python3 -IB tools/uzun222.py --load variable --off degisken-kapali.txt --installed degisken-kurulu.txt --off-exit 0 --installed-exit 0 --out degisken
python3 -IB tests/lemmylevni2/uzun222_test.py -v
```

- Yeni çıktı dizini gerekir. Girdi, PowerShell’in BOM’lu UTF-16 dosyası veya UTF-8 biçiminde yalnız READY ile son PASS arasındaki eksiksiz kesit olabilir. Actions saat önekleri kabul edilir. Eksik özet, yanlış yük, aynı veri, uyumsuz son kare, yanlış A/B sırası ve 100’ün altındaki değişken döngü sayısı reddedilir.
- `uzun.csv` ham sayaç satırlarını, `uzun-ozet.csv` ölçü bazında sonuçları, `uzun.json` ayrıca oturum ve dosya özetlerini verir. Özel RAM MiB, handle ve iş parçacığı adet olarak raporlanır. Bunlar WARP istemci sürecinin sayaçlarıdır. Veri, VRAM’i, gerçek oyun çalışmasını, bütün kaynak sahiplerini, NR veya FG etkinliğini göstermez.
- İlk 120 saniye ısınmadır. A ve B, her birinde son çit geçtikten sonra kendi çözünürlüğündeki noktalarla karşılaştırılır. Son anlık A örneği düzenli döngü istatistiğine girmez ve `final_a` ile ayrılır. `first_recorded`, `warm_end`, `warm_peak`, `whole_peak` erkenden başlayıp tüm koşuyu kapsayan bağlamı verir. `start`, `peak`, `end`, `remaining` ve `released` ısınma sonrası ilk, tepe, son, son eksi ilk ve tepe eksi sondur. `per_min` uçlar arasındaki dakika başına fark, `trend_per_min` tüm nokta çiftlerinin dakika başına eğim medyanıdır. `per_cycle` yalnız değişken yükte eşdeğer dönüşler içindir. `control_span` kapalı süreçteki doğal aralığı verir.
- 0 yeterli ölçüm, 1 şüpheli artış, 2 belirsizlik, ek tanılama veya olağan aralığın en az iki katı örnek boşluğu, 3 geçersiz veri veya işlem hatasıdır. Sabit kip arada kaç örnek eksildiğini açıkça bildirmez. Büyük zaman boşluğu eksik örneğin de yavaş ilerlemenin de işareti olabilir. Bir tanı satırı yalnız sayılır, metni paylaşılmaz. Dört yapay okuyucu testi bu ayrımları sınar.

## Fiziksel bilgisayarda veri toplama

Önkoşullar Windows PowerShell 5.1, çevrimdışı oyun, doğrulanmış kurulum, hedef süreç kimlikleri ve yalnız erişim izni olan yerel sayaçlardır. Harici okuyucu, oyuna kod eklemeden belirli süreyle beş saniyede bir örnek alır. Yalnız x86 köprüsünde `-HelperPid` verin. Yardımcının adı ve üst süreç kimliği kontrol edilir. PID yeniden kullanılırsa ölçüm kesilir. Örnek komutlarda gerçek PID’leri yerleştirin.

```powershell
powershell.exe -NoProfile -File tools/kaynak222.ps1 -GamePid 1234 -HelperPid 5678 -Scenario cod2-run1 -Mode off -Resolution 1440p -Seconds 7200 -OutFile kontrol.csv
powershell.exe -NoProfile -File tools/kaynak222.ps1 -GamePid 2345 -HelperPid 6789 -Scenario cod2-run1 -Mode NR-FG -Resolution 1440p -Seconds 7200 -OutFile birlikte.csv
powershell.exe -NoProfile -File tools/kaynak222.ps1 -GamePid 3456 -Scenario model -Mode switch -Resolution variable -Seconds 1800 -OutFile degisken.csv
python -IB tools/kaynak222.py kontrol.csv birlikte.csv degisken.csv --out olcum
```

İlk 120 saniye ısınma olarak ayrılır. Aynı sürücü, güç, sahne, çözünürlük, FPS sınırı, model ve etkin ayarlar sabit tutulmalıdır. Ayrı süreçlerde `off`, `NR`, `FG`, `NR-FG`, model geçişi ve uygun destekli sahnede Boiling ve #503 A/B/C/D yollarını 1080p, 1440p ve desteklenen 2160p’de ayırın. Değişken boyutta ayrı kontrol kullanın. Şüpheli artışı üç yeni süreçte doğrulayın. Mod etiketi seçilen test koşuludur. Etkin modele, gerçek derinlik ve harekete, geçmişe ve FG üretimine ilişkin doğrulama ayrıca gerekir.

[Okuyucu](../../../tools/kaynak222.ps1) PID bazında özel RAM, handle, iş parçacığı ve varsa işletim sisteminin WDDM süreç bellek sayaçlarını ayrı ayrı yazar. Dedicated ile Shared, Local ile NonLocal ve farklı adaptörler birbirine eklenmez. Ayrılan kaynaklar, süreçler ve API görünümleri arasında ortak tahsisler olabilir. WDDM süreç kullanımı DXGI yerel ve yerel olmayan bütçelerini veya Vulkan yığın bütçesini vermez. Bu veriler yalnız ilgili süreçten alınmış mevcut tanılama kaydı varsa ayrı ölçüler olarak içe aktarılmalıdır. Harici sürecin kendi DXGI sorgusu oyun verisi sayılmaz.

[Analiz aracı](../../../tools/kaynak222.py) tek veya çoklu CSV alır, `kaynak.md` ve `kaynak.json` üretir. Ondalık bayt ve sayaç alanları negatif olmayan tamsayıdır. Süre oturum başlangıcından itibaren monoton ms’dir. Örnek şema aşağıdadır.

```csv
session,pid,role,scenario,resolution,mode,t_ms,cycle,phase,metric,unit,value,owner,generation,allocation
s1,1234,game,scene1,1440p,NR,0,0,warm,private,B,1048576,,,
s1,1234,game,scene1,1440p,NR,125000,0,sample,private,B,2097152,,,
s1,1234,game,scene1,1440p,NR,130000,1,settled,private,B,2097152,,,
s1,1234,game,scene1,1440p,NR,130001,1,alloc,heap,B,4096,bridge,7,h42
s1,1234,game,scene1,1440p,NR,130002,1,alias,texture,B,0,bridge,7,h42
s1,1234,game,scene1,1440p,NR,130010,1,free,heap,B,4096,bridge,7,h42
s1,1234,game,scene1,1440p,NR,130020,1,owner_end,heap,B,0,bridge,7,-
```

- `sample` otomatik ham ölçümdür. Tek başına kaçak yok kararı üretemez. `settled` yalnız bağımsız kanıtla eşdeğer A’ya dönüş, tamamlanmış GPU işi ve aynı etkin ayar gösterildiğinde kullanılmalıdır. Bir seri için böyle kayıtlar varsa hesap yalnız bu noktalardan yapılır. Oyun içinde yeni işaret veya bekleme yoktur.
- En az sekiz nokta gerekir. İlk, ikinci, sondan ikinci ve son çeyrek medyanları sırasıyla a, b, c, d’dir. b>a, d>c ve c≥b olduğunda d−a farkı en az bir sayaç adımı ve eşleşen kapalı kontrolün tam dalgalanma aralığı kadarsa artış **şüpheli**. Başlangıç yüksekse b<c<d ve son çeyreğin son değeri ilkinden büyük olduğunda d−b farkına da aynı eşik uygulanır. Kontrol yoksa tek adım kullanılır ve `control=false` belirtilir. Aynı rol, sahne, boyut, kip ve sayaçta aynı yönde işaretlenen farklı oturumlar sayılır. Bu sayı bağımsız oyun açılışını tek başına ispatlamaz. Sonuçlar başlangıç, tepe, son, tepeden geri verilen miktar, net fark, dakika ve varsa döngü başına farkı içerir. `count` nesne adedi, `MiB` 1.048.576 bayttır.
- Tam sahiplik kaydında her fiziksel depolama birimine tek kimlik verilir. Doku, tampon, heap, descriptor, komut listesi, fence, ortak handle, model, geçmiş, geçici havuz ve ertelenmiş kaynak türünü `metric` ile ayırın. Aynı sahip ve neslin alt tahsisi ve farklı API görünümü `alias` olur. Sahip devri bu şemada desteklenmez. Son sahip nesli, tüm işler ve bırakma kayıtları kesin tamamlanınca `owner_end` verilir. O anda hâlâ yaşayan özgün tahsiste kayıp zinciri **doğrulandı**. Eksik sonlandırma veya bilinmeyen GPU durumu **ölçülemedi**. Betik defterin doğru ve eksiksiz tutulduğunu varsayar. Sayaçla sahiplik ispatı üretmez.
- Araç çıkışı temiz ve yeterli veriyle 0, şüphe veya kanıtlı kayıpta 1, yetersiz ölçümde 2, biçim hatasında sıfırdan farklıdır. Ham sayaçta tipik sonuç 2’dir. Süreç sonlandıktan sonraki bellek boşalması sınıflandırmaya girmez.
- [Dokuz test](../../../tests/lemmylevni2/kaynak222_test.py) geçti. 1 MiB test nesnesinin bilerek bırakılmaması saptandı. Aynı nesnenin iki görünümü bir kez sayıldı. 5 MiB’ye büyüyüp sabitlenen havuzda yanlış alarm yoktu. Yanlış nesil, eksik tahsis, çift bırakma, sırasız veya yarım CSV, 7 ve 8 örnek sınırı, ısınma, üç oturum ve kontrol dalgalanmasının iki yanı sınandı. Ek iki test, başlangıçtan sonraki geç artışı ve farklı nesle ait paylaşım, birim değişimi ve taşma hatalarını da kapsar.
- Linux PowerShell denemesinde tek harici süreç için 12 örnek alındı. GPU yokluğu bildirildi. İki ayrı süreç, taklit üst süreç ve WDDM satırlarıyla yalnız hedeflerin verisi alındı. [İki süreçli tekrar denemesinde](../../../tests/lemmylevni2/kaynak222_ps_test.ps1) yalnız yardımcının WDDM çağrısı hata verdi. Eski betik oyunun da GPU sayacını kapattı, ısınma sonrasında 0 örnek kaldı. Sayaç durumlarının PID bazında ayrılmasından sonra 10 oyun örneği alındı ve yardımcının eksik GPU verisi bildirildi. Betiği PowerShell’de `tests/lemmylevni2/kaynak222_ps_test.ps1 -OutputCsv yeni.csv` ile çalıştırın. Bu test gerçek Windows WDDM ölçümü sağlamaz. Bu düzeltmeler yalnız denetleyiciye aittir ve N dışındadır.

RX 9070 XT, fiziksel kartta oyun ve yardımcı RAM/VRAM hızları, DXGI ve Vulkan bütçeleri, eksiksiz kaynak defteri, DRED ve gerçek 120+30 dakikalık yük bu yerel ortamda ölçülemedi. Fiziksel kartta sürücü önbelleği ile gerçek kaçak ayrımı açık kalır.

## Ayrı Windows ve Vulkan teyidi

Yerel ortamın çalıştıramadığı [pipe_cache217.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52567698984/job/162651260274) yazılımsal Vulkan, glslang ve eşzamanlama doğrulaması ile geçti. [stability_win222.py ve wait217_warp.py](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569392375/job/162657186136) Win32 eşzamanlı yükleme, kısa ve salt okunur hata kayıtları, eşzamanlı yazıcılar, WARP aygıt kaybı ve kuyruk bekleme yolları için geçti. CPU benzetimleriyle aynı ölçüm sayılmadı. Dağıtılan DLL ve modsuz denetimle ayrı WARP süreçlerinin sonuçları [uzun çalışma ölçümlerinde](UZUN.md).
