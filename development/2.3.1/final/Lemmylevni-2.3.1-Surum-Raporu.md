# Lemmylevni 2.3.1 final — sürüm ve doğrulama raporu

## Teslimin kapsamı

Lemmylevni 2.3.1, 2.3.0 final üzerine kurulmuş tam kurulum sürümüdür. İki yeni düzeltme, Vulkan kaynaklarının oluşturulması yarıda kaldığında edinilmiş tampon, görüntü ve belleğin bırakılmasını kapsar. Model veya çözünürlük azaltılarak elde edilmiş bir sonuç yoktur. Başarılı çalışma yolunun seçenekleri, sağlayıcıları, kare üretimi çarpanları ve Türkçe arayüzü korunmuştur. Normal kullanım `KUR.bat` üzerinden devam eder. Ürün paketinde ayrıca kullanıcı test kiti bulunmadığı bağımsız dosya envanteriyle denetlenmiştir.

Tam ürün, kaynak arşivi ve bu rapor aynı dondurulmuş commit'e bağlıdır: `53b9e562554b82da8e551e7a71b0ae05b99b976a`. Doğrudan ebeveyn `a0674f5098cbf20cd5b397abcad5d9c543c1c973`, Git ağaç kimliği `c26ee73dcf67b2d20de9356eb320fff51bc490fc`. Gerçek Git ebeveynliği ayrıca kaydedildiği için köken bilgisi yalnız paket içindeki bir sürüm metnine dayanmıyor. Kanıtlar: `release-r1/ancestry.json`, `release-r1/source-proof/source-verification.json`, `final-audit/final-audit.json`.

## 1. NR tamponunda yarım kurulum temizliği

`nrvk::Context::buffer` içindeki hata yolları düzeltildi. Vulkan tamponu oluşturulduktan sonra uygun bellek türü bulunamazsa veya bellek ayırma, bağlama, eşleme ya da tanılama kaydı aşaması başarısız olursa, o çağrının başarıyla edindiği kaynaklar temizlenir. Seçilen temizleme sözleşmesinde tampon, bağlı belleğinden önce bırakılır. [Khronos vkFreeMemory sözleşmesi](https://docs.vulkan.org/refpages/latest/refpages/source/vkFreeMemory.html), belleği bırakılan bağlı kaynakların sonradan kullanılmamasını ve gönderilmiş referansların tamamlanmasını ister; burada korunan sıra projenin temizleme tercihidir. Daha önce eklenmiş bir tanılama kaydı varsa kaldırılır. Başarısız API çağrısının çıktı alanına yazdığı geçersiz değer, edinilmiş kaynak kabul edilmez; geçersiz handle için serbest bırakma veya eşleme kaldırma çağrısı üretilmez. Hata, özgün türü ve mesajıyla üst katmana iletilir.

Kontrollü sınama üretim başlığının tamamını derler. Eski kaynakta 16 vakanın 7'si geçerken 9 hata yolu sızıntı veya sahiplik sorunu üretmiştir. Dondurulmuş yeni kaynakta 16/16 vaka geçti. Normal oluşturma/bırakma, adres ve eşleme seçenekleri ile başarısızlıktan sonraki başarılı tekrar aynı kümede bulunur. Bellek ayırma bayrakları, tampon boyutu ve başarılı sonuçların anlamı korunur. Kanıtlar: `nrvk-buffer/red/results.json` ve `release-r1/cpu/runner-temp/release231/nrvk-buffer231/results.json`.

## 2. ProductRuntime görüntülerinde yarım kurulum temizliği

RenoDX runtime kurulurken exposure veya ilk geçiş görüntüsünün oluşturulması başarısız olabiliyordu. Nesnenin kurucusu tamamlanmadığında tam nesnenin destructor'ı çalışmadığı için, daha önce edinilmiş görüntü ve bellek normal kapanışa bırakılamaz. Yeni hata temizliği bu kurulum bölümünde edinilen kaynakları bırakır ve asıl hatayı yeniden iletir. `Image::Create` ayrıca görüntü ve bellek çıktılarını yalnız Vulkan çağrısı başarıyla sonuçlandığında sahiplenir.

Test, gerçek `Image` ve `ProductRuntime` gövdelerini kullanır; Vulkan işlemleri kontrollü bir sahiplik kaydıyla temsil edilir. Eski kaynakta 26 vakanın 12'si geçerken 14'ü başarısızdır; yeni kaynakta 26/26 geçti. Sıfır ve geçersiz çıktı değerleri, bellek türü hataları, normal yıkım, yeniden deneme ve ilgili görüntünün gerekmediği seçenekler kapsanır. Bu sonuç genel Stage/graph kurucularının tüm hata yollarına genişletilmez. Kanıtlar: `runtime-audit/red/results.json`, `release-r1/cpu/runner-temp/release231/product-runtime231/results.json` ve aynı dizindeki `input-manifest.json`.

## Doğrulamanın sayımı ve anlamı

Dondurulmuş kaynağın gerçek CPU workflow'undaki **33 komut grubunun tamamı geçti**. Önceki 31 grup korundu; 2.3.1 paket sözleşmesi ve iki kaynak temizliği regresyonu eklendi. Her grubun komutu, çıkış kodu, ham logu ve SHA-256 özeti saklanır. Test öncesi ve sonrası kaynak manifestleri eşleşir. Paket/source/PE/installer sınırları için 49 hedefli paketleme testi bu çalışmanın ilgili grubundadır; bunlar yeni runtime vakalarına eklenerek tek bir yapay başarı sayısı üretilmez.

İki yeni runtime kümesinin benzersiz toplamı **42/42**'dir: tampon için 16, görüntü/runtime için 26. Bağımsız inceleme tekrarları bu toplamı artırmaz. Ayrıca tampon temizliğine altı kontrollü hata geri yerleştirildi; **6/6 mutasyon yakalandı**. Silmeyi, bellek bırakmayı veya kayıt kaldırmayı atlama; geçersiz çıktıyı bırakma; başarısız çıktıyı unmap etme ve seçilen tampon-önce-bellek temizleme sırasını tersine çevirme testlerin başarısız olmasına yol açtı. Bu altı mutasyon, 42 vaka toplamından ayrı tutulur. RED logları ve beklenen başarısız mutasyonlar kanıt arşivinde özgün sonuçlarıyla saklanır. Kanıtlar: `release-r1/cpu/results.json`, `nrvk-buffer/mutation-checks.json`, `review/final-review.json`.

## Altı yeni Windows derlemesi

Çekirdek, Mochizuki NR runtime, x64 yardımcı host ve üç x86 proxy aynı dondurulmuş kaynaktan derlendi. Derleme komutları, kaynak özetleri, compiler/linker işlemleri ve sonuç ikililerinin kimlikleri ayrı makbuzlara bağlandı. Değişen 2 bileşenin baytları önceki sürümden farklıdır. Yeniden derlenen 4 bileşenin baytları öncekiyle aynıdır; aynı bayt sonucu yeniden derleme yapılmadığı anlamına gelmez. Bu bileşenlerde yeni compile/link komutları ve son kaynak kimliği ayrıca doğrulanmıştır.

| Bileşen | Mimari | Bayt | 2.3.0'a göre | SHA-256 |
| --- | --- | ---: | --- | --- |
| core | x64 | 35,948,032 | Değişti | `8d78cbb6080cae3e7d2c201857eb6db74f59dcd4ac67e2b96e46e5fe17725f8f` |
| nr-runtime | x64 | 2,591,744 | Değişti | `84df12a28069fb48dc579cd14fe8364fac279ca86b2046d070eb2d0f4be442e5` |
| host | x64 | 179,200 | Aynı | `0f36e7b558e5d70d90f88e216b5f5f7e399c9ac2ef45bbd47e774aa5215cbbb7` |
| dxgi | x86 | 268,800 | Aynı | `66cc4742725386a57372d965717bdc17272c0dcfd631af7ae48a70ecf64c80c8` |
| d3d9 | x86 | 202,240 | Aynı | `988c669e516060875936a37c24f4067d70bebb24bbcbd3b6ee201fe83fbc2ad8` |
| opengl32 | x86 | 206,336 | Aynı | `9b44c98b081f42693f605e3f01eeaff931959fbb8043412a387c0ee60355a192` |

Üretim kaynak değişikliği iki temizleme dosyası ve sürüm başlığıyla sınırlıdır. Export/ABI sözleşmeleri ve kurulum yolları önceki sürümle karşılaştırıldı. Çekirdeğin menü başlığı ve PE ProductVersion alanı 2.3.1 final kimliğini taşır. F5 Match/Smooth shader derlemeleri ve çekirdeğe bağlanan bytecode kimlikleri mevcut kapılardan geçmiştir. Kanıtlar: `release-r1/build-phase.json`, altı bileşenin `build-result.json` kayıtları, `final-audit/final-audit.json`.

## Modeller, ayarlar ve dış bileşenler

Bağımsız karşılaştırma 1579 korunan payload dosyasının baytlarını, 1180 kurulum yolunu ve 3 varsayılan yapılandırma dosyasını denetledi. Normal payload ve model araçları aynı dosya kümesini koruyor. NR çözünürlüğü, model/kalite, Fast/Interleaved ve FG tercihlerini düşüren yeni bir varsayılan eklenmedi. Bu denetim aynı model politikasını koruduğunu gösterir; kullanıcıya ait özel modellerin paket içinde dağıtıldığını söylemez. Yapılandırma listesi: `bundled/OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini`, `opennr/OptiScaler.ini`, `opennr/dlssnr-amd.ini`.

ANR, 30 runtime dosyası ve 2 notice ile tam B20 kümesini korur. MFG Unlocker dağıtımı 1.7.2, x64 DLL sürümü 1.7.2.19'dur. XeFG 1.3.1.78 ve XeLL 1.3.2.10 ile mevcut Intel payload dosyaları değişmemiştir. MFG DLL SHA-256 özeti `a9b1c01727fa72763bef8f604e44ec165ce1c98272de00719572b766a11cf28f`; XeFG özeti `ec5e0c65e075570c6ede72618bb666d0be0c2e10b2ea9762c0fe8cb8e375ab27`; XeLL özeti `d2030dcd694fda8f2ec7e044b13e6db8f0b56d4ba9113a5efad334e3f3ded8c7`.

İsteğe bağlı NeuralHub 0.10.0-pre.1 yükleyici arşivi değişmeden bulunur. Kullanıcının Daniel hostu, model dosyaları ve kişisel yolları otomatik olarak değiştirilmez. Yeni deneysel sağlayıcı yolu kendiliğinden açılmaz. 2.3.0 tabanındaki native derinlik sahipliği, F5 Match/Smooth, Agility dosya kontrolü, DX11→DX12 kuyruk koruması, GPU zamanlaması ve Vulkan menü hata davranışları sürdürülür. Kanıt: son paketin `BUILD-INFO.json`, `installer/components.json`, ANR/upstream kilitleri ve bağımsız final audit.

## Gerçek kurucu işlemleri

Kurucu matrisi PowerShell 7 ile Linux üzerinde gerçek kurulum betiklerini çalıştırdı. Oyun çalıştırılabilir dosyaları, mimari/API seçimini sınamak için oluşturulmuş ve yürütülmemiş sentetik PE dosyalarıdır. Kullanılan payload son tam paketin gerçek dosyalarıdır. Temiz kurulum, yükseltme, yeniden kurulum, onarma, geri alma, kaldırma ve eksik/bozuk dosyanın yazmadan önce reddi denetlendi. Kullanıcı ayarları, NR modelleri, Daniel runtime/model dosyaları ve özel klasörler işlem boyunca bayt düzeyinde karşılaştırıldı.

| Önceki sürüm | Tanımlı vaka | Uygulanabilir ve geçen | Uygulanamaz | PowerShell çağrısı |
| --- | ---: | ---: | ---: | ---: |
| 2.3.0 final | 34 | 30 | 4 | 82 |
| 2.2.0 candidate.4 | 34 | 30 | 4 | 82 |

Uygulanamaz kayıtlar başarıyla yürütülmüş vaka olarak sayılmaz. Bunlar karşılaştırılan eski/yeni bileşenin baytları aynı olduğu için farklı sürüm baytlarını karıştırma senaryosu oluşturulamayan kayıtlardır. 2.3.0 listesi: `mixed-host, mixed-proxy, mixed-d3d9-proxy, mixed-opengl-proxy`. C4 listesi: `mixed-host, mixed-proxy, mixed-d3d9-proxy, mixed-opengl-proxy`. Kanıtlar: `release-r1/install-23/results.json`, `release-r1/install-c4/results.json` ve ilgili ham komut logları.

## Kaynak arşivi ve teslim dosyaları

Kaynak ZIP'i 8776 izlenen dosyayı, kaynak manifestini ve kendi başına geri kurulabilir Git bundle'ını içerir. 8782 ZIP üyesinin CRC'si ve güvenli yolları denetlendi. Arşiv içindeki gerçek `restore.py` ayrı dizinde çalıştırıldı; HEAD, tree, ebeveyn, dosya özetleri ve Git kipleri eşleşti. Geri kurulan ağaç temizdir; remote gerektirmez ve geçmişi shallow değildir. Özgün kaynak işlem öncesinde ve sonrasında aynı kaldı.

| Dosya | Bayt | SHA-256 |
| --- | ---: | --- |
| Lemmylevni-2.3.1-final.zip | 347,284,192 | `e64bfb5a10e6c6c5aae0b528ce7d4463093fa1a7b6ef02eda9e31f9fdc7d4dde` |
| Lemmylevni-2.3.1-final-Kaynak.zip | 476,652,992 | `970e8122f9e89517f29fe9df33c76b93ab5b0aeca9d4722adcce80e4bc54e94c` |
| Lemmylevni-2.3.1-Dogrulama-Kayitlari.zip | 5,779,004 | `25b94afd878c995e4bd66a13f99d90586da5d24ff9ecd940b4c23f3dc42cacd2` |

Kanıt ZIP'i 3044 ham log, JSON, betik ve ilgili test kaynağını içerir. Nesne/ikili/cache/Git dizinleri eklenmez; sembolik bağlantılar hedefleri izlenmeden metadata olarak kaydedilir. Üretim sırası kanıt ZIP'i, rapor, release manifesti ve SHA256SUMS şeklindedir. Manifest ürün/kaynak/kanıt/rapor kimliklerini; SHA256SUMS bunlara ek olarak manifestin özetini içerir. Dosyalar kendi hash'lerini içermediği için doğrulama döngüsü yoktur.

## Sınırlar ve normal kurulum

Tampon kümesinde ASan/UBSan ve açık Vulkan sahiplik kaydı kullanıldı. Görüntü/runtime kümesi deterministik sahiplik kaydıyla çalıştı; bu ayrı harness sanitizer ile derlenmedi. LeakSanitizer bu ortamda çalıştırılamadığı için sistem çapında kaçak taraması yapılmış sayılmaz. CPU sınır karşılıkları gerçek AMD sürücüsü değildir. Bu teslim için fiziksel RX 9070 XT, Windows üzerinde tam ürünle gerçek oyun, FPS/1% low, giriş gecikmesi, ghosting/HDR veya VRAM kazanımı ölçülmüş sonuç olarak sunulmaz. Önceki revizyonların GPU/WARP kayıtları bu kaynak için yeni çalıştırma diye sayılmaz. Genel Stage/graph rollback, bütün sürücü çeşitleri ve tüm oyun yolları bu iki dar düzeltmenin kapsamına eklenmez.

Normal kurulumda oyunu kapat, tam ürün ZIP'ini oyun klasöründen ayrı bir dizine aç ve `KUR.bat` ile oyunun gerçek çalıştırılabilir dosyasını seç. 2.3.0 veya C4 kurulumunu yükseltirken aynı oyunu seç. Onarma ve geri alma kurucuda; kaldırma `KALDIR.bat` içindedir. Daniel zaten çalışıyorsa isteğe bağlı yükleyiciyi yeniden kurmak gerekmez. Sürüme ait kullanım ve bilinen sınırlar normal paketin belgelerinde bulunur.
