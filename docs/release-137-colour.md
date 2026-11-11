# 1.3.7 — otomatik NR renk tonu koruması

`NR tonunu koru` desteklenen SDR son görüntü yollarında varsayılan olarak açıktır. Kamera gökyüzüne veya zemine döndüğünde NR'nin bütün görüntüye eklediği ortak renk değişimini, oyunun aynı karedeki renklerinden ayırmaya çalışır. Öğrenilen NR renk karakteri korunur; bu özellik NR'nin parlaklık değişimini veya bütün görüntü titreşimlerini düzeltmez.

Normal kullanımda oyun başına düğmeye basmak gerekmez. Kararlı ve çeşitli renk kanıtı bulunduğunda otomatik referans oluşturulur. `Bu tonu referans al` isteğe bağlıdır; o anki NR görünümünü tercih ettiğinizde kullanılabilir. `Renk düzeltme sınırı` varsayılan 1 durak, aralık 0,25–2 duraktır. Kapatmak karşılaştırma için önceki görüntü yoluna doğrudan döner. Referanslar diske yazılmaz; süreç, model, ilgili model ayarları veya görüntü bağlamı değiştiğinde yeniden öğrenilir.

## Kanıt ve teşhis sınırı

Kullanıcının telefon videosunda beyaz gömleğin gökyüzüyle birlikte maviye, zeminle daha sıcak renge kaydığı görülüyor. Bu, görünür değişimi gösterir; eşlenmiş ham oyun/NR kareleri olmadığı için telefonun otomatik beyaz ayarı ile modelin katkısını sayısal olarak ayırmaz.

Aynı günkü başka bir oyun kaydı SDR RenoDX legacy codec, deneysel küçük FP8 model ve 1,77 kazançlı Fast ayarını gösteriyor. Bu kayıt videodaki oyunun ayarlarının kesin kanıtı değildir. `MochizukiPreprocess=auto` bu kaynakta varsayılan `false` anlamına gelir; altındaki exposure/curve değerleri tek başına aktif değildir. RenoDX divisor governor/content autoscale HDR dalındadır. Bu nedenle gözlenen SDR sorunu için HDR governor veya etkin olmayan preprocess suçlanmadı. Ağın küresel attention ve düşük frekanslı ton koşullandırması içerik bağımlı yanıtı mümkün kılar; kanıtlanmış bir model içi hata veya yeniden eğitim sonucu yoktur.

## Algoritma

Üç compute geçişi aynı karedeki tam çözünürlüklü oyun kaynağını ve birleşimi tamamlanmış Mochizuki çıktısını kullanır. Görüntü veya NR çözünürlüğü düşürülmez; hareket vektörü ve önceki görüntü gerekmez.

1. **Koşullu ölçüm.** SDR sRGB değerleri doğrusal ışığa çevrilir. Kaynak `log2(R/G), log2(B/G)` uzayında 5×5 hücreye ayrılır. Her hücrede NR/kaynak log-kroma farkı, farkın varyansı, kaynak kroma merkezi/varyansı, kaynak log-parlaklığı ve geçerli örnek sayısı tutulur. Siyah, eksik kanallı, kırpılmış, sonlu olmayan veya aşırı oranlı örnekler ölçüme girmez. Nötr piksel bulunması şart değildir. Her kaynak pikseli değerlendirilir; 32×32 bloklar yalnız istatistikleri toplar.
2. **Referans ve ortak değişim.** Güncel hücreler aynı kaynak renk hücresinin referansıyla karşılaştırılır. Örnek sayısı, merkez ve dağılım uyuşması, kroma varyansı, ortak kaynak pozlaması ve hücreler arası sağlam uzlaşma güveni belirler. Ekrandaki alan oranları nihai renk kaymasını ağırlıklandırmaz; gökyüzünün kapladığı alanın büyümesi kendi başına yeni bir beyaz noktası oluşturmaz. Azınlıkta kalan tekrar eden renkler de kanıt sağlar. Aynı merkez fakat farklı renk dağılımı ayrıca reddedilebilir. En az yaklaşık üç güçlü hücre ve yeterli alan desteği gerekir.
3. **Sınırlı uygulama.** Yalnız referansa göre ortak NR kroma değişimi çıkarılır. NR'nin hücreye özgü sabit renk karakteri korunur. Kanal kazançları uygulandıktan sonra piksel tekrar önceki NR luminansına normalize edilir. Gamut dışına çıkacaksa tüm kanallar aynı katsayıyla eski NR rengine yaklaştırılır; ayrı kanal kırpması yapılmaz. Alfa korunur. Matematiksel luminans eşitliği, gerçek depolamada formatın yuvarlama hassasiyetine tabidir.

`d = log2(N_R/N_G) − log2(S_R/S_G)` gibi eşlenmiş farklar, kaynak ve NR'ye ortak skaler pozlamadan bağımsızdır. Referans hücrelerinin kendi renk karakteri çıkarıldıktan sonra hücrelerin ortak farkı kestirilir. Bu, ekranı griye yaklaştıran bir normalizasyon veya sabit LUT değildir. Üç kanalın çarpanı her karede yeniden hesaplanır; son görüntüler kareler arasında karıştırılmaz.

## Otomatik öğrenme ve sahne değişimi

- İlk uygun görüntülerde en az 8 uygun kare ve 0,25 saniyelik kısa bekleme, ağın ilk yanıtlarını dışarıda tutar; ek model geçişi çalıştırmaz.
- İlk çeşitli adayın kaynak koşullu palet biçimi sabit tutulur. Ortak ton farkları, 0,8 saniye boyunca 16 eşit 50 ms aralıkta süre ağırlıklı toplanır; aralık ortalamalarının medyanı kabul edilen tonu belirler. En az 12 tutarlı aday kare ve bütün aralıkların tamamlanması gerekir. Yüksek FPS ile gelen kısa kareler daha fazla oy kazanmaz; aralık sınırını aşan kare süresi bölüştürülür. Kamera durmak zorunda değildir: ortak kayma çıkarıldıktan sonraki palet biçimi uyuşmalıdır. Ham ortak hareket 1,5 durağı aşarsa aday ve ölçümler yenilenir. İlk ham ton koşulsuz korunmaz; kabul edilmiş referans daha sonra değiştirilmez. İsteğe bağlı düğme ise doğrudan seçilen geçerli karenin tonunu alır.
- Kabul edilen referans sürekli güncellenmez. En fazla dört ayrı referans saklanır. Uygun etkin referans korunur; yalnız daha küçük düzeltme gerektiriyor diye başka referans seçilmez. Zayıf kanıt düzeltmeyi sürekli olarak azaltır.
- Bütün referanslarla yararlı eşleşme en az 3 saniye kaybolur ve yeni çeşitli palet tutarlı kalırsa yeni referans öğrenilebilir. Kısmi fakat gerçek eşleşme, kamera kaymasını yeniden öğrenme izni değildir. Boş yer yoksa eşleşmeyen en uzun süredir kullanılmamış referans değiştirilir. Böylece farklı menü/sahne geçişinden otomatik dönülebilir ve önceki sahneye dönüldüğünde eski referans yeniden kullanılabilir. Dört paletten fazlası için sınırsız geçmiş garantisi yoktur.
- Siyah/yükleme ve tek renkli gökyüzü tek başına referans oluşturmaz. Güçlü kaynak ışık/pozlama veya dağılım değişimi güveni azaltır; yeterli kanıt yoksa görüntü olduğu gibi geçer. Tahmini hareketin yanlış sahne kesmelerine dayanarak ağı yeniden başlatmaz.

Zaman medyanı, edinim aralıklarının azınlığını etkileyen geçici tonlara dayanıklıdır. Geçici yanıt aralıkların çoğunu kaplarsa veya yeni ton değişimi kalıcı ve kasıtlıysa bunları kesin ayıramaz. 100 ms üzerindeki kare aralıkları en fazla 100 ms kanıt sayılır; uzun bir duraklama tek başına referans oluşturmaz.

Bir oyun menüsünü anlamsal olarak tanımaz. Menü ve oyun aynı kaynak renk dağılımına fakat farklı kasıtlı NR tonuna sahipse, bu fark istenmeyen ortak renk kaymasıyla matematiksel olarak aynı görünebilir. Aynı ilk iki istatistik momentine sahip farklı malzemeler de her zaman ayrıştırılamaz. Otomatik referans öznel olarak en sevilen tonu bilemez; isteğe bağlı düğme bu belirsizlik için kalır.

## Yol, kaynak ve yaşam süresi

Yer: `PresentExperimental.h` içindeki sahipli D3D12 tüketici listesi, Mochizuki çıktısı/stabilizer sonrasında ve LUT/katman birleşiminden önce. Native NR transfer ve RenoDX birleşim çekirdekleri değiştirilmez. Mevcut D3D12 Present ve bu tüketiciye ulaşan D3D11/D3D9/32-bit yardımcı yolları desteklenir. `Dx9Host` adı, içinden geçen eski oyunun mutlaka DX9 olduğu anlamına gelmez. Doğrudan Vulkan/OpenGL ve yükseltici öncesi/sonrası diğer NR yollarına otomatik destek iddiası yoktur. HDR ve renk kodlaması doğrulanamayan yollar atlanır. Aynı yüzey HDR’ye geçerse referans nesli geçersiz kılınır; SDR’ye dönüş yeniden edinim gerektirir, bekleyen GPU kaynakları kendi fence yaşam sürelerini korur.

Native yolun genel renk gücü ile RenoDX'in bağımsız, gerçekten çalıştırılan geçiş renk güçleri karıştırılmaz. Runtime, hazırlanmış işin renk etkinliğini model ayar nesliyle birlikte yayımlar. Eski 616 baytlık `GetInfo` çağıranları eski sınırda kalır. Yeni alan yoksa özellik uygulanmaz.

Üretici/model/tüketici sınırında, aynı kare/model/ayar neslinde gerçek NR işi kanıtlanmadan GPU kabul bayrağı 0'dır. `EnqueueHip` sonrası, tüketici çalıştırılmadan önce bayrak yalnız doğrulanmış işe açılır. Fallback tüketicisi çalışsa bile renk uygulamaz ve referans öğrenmez. CPU referans durumu yalnız kayıt yapılmasına veya bir fence sinyaline dayanarak hazır gösterilmez.

Görüntüler, palet, descriptor'lar, kabul upload alanı ve durum readback'i mevcut `Lease` kurallarını izler: önce gerçek kapsayıcı fence tamamlanmalı ve kayıt listesi başarıyla sıfırlanmalıdır. Belirsiz gönderim kaynakları karantinada tutar. GPU'dan yalnız 16 baytlık öğrenme durumu, ilk öğrenme sırasında en fazla saniyede iki kez veya açık referans isteğinde asenkron okunur. Kare başına görüntü/istatistik readback'i ve yeni GPU beklemesi yoktur. Ayırma başarısızsa NR kaynağı korunur; yeniden ayırma denemeleri 1 saniye ertelenir.

## Maliyet ve doğrulama

Normal 8/10-bit SDR ve 16F model çıktısında sonuç 16F tutulur. 32F model çıktısı 32F kalır. Kapalı özellik, NR kapalı, uygulanmayan model veya ilgili etkin renk gücü sıfır olduğunda önceki model kaynağı doğrudan döner; bu yollarda yarım hassasiyete dönüştürme yapılmaz.

| Çözünürlük | İstatistik tamponu | 16F sonuç | 32F sonuç gerekiyorsa |
|---|---:|---:|---:|
| 1920×1080 | 1.56 MiB | 15.82 MiB | 31.64 MiB |
| 2560×1440 | 2.75 MiB | 28.13 MiB | 56.25 MiB |
| 3840×2160 | 6.23 MiB | 63.28 MiB | 126.56 MiB |

Ayrıca mantıksal 4.384 bayt palet/durum, 256 bayt kabul upload alanı, 16 bayt istek durumu, 5 descriptor ve 3 PSO vardır. Gerçek D3D12 committed allocation hizalaması/sürücü ek maliyeti bu sayılara dahil değildir. Her uygulanan kare üç dispatch kullanır. 4K'da tek 32 iş parçacıklı reduction grubu 8.160 blok istatistiği okur; bu yoğunlaşmış iş ve tam çözünürlüklü geçişler ücretsiz değildir. Mevcut NR süre göstergesi bu ek maliyeti ayrı ölçmez. Gerçek Windows/RX9070XT oyun süresi veya FPS kazancı ölçülmedi.

Tekrarlanabilir test:

```bash
python tools/test-nr-colour-guard.py \
  --dxc /tam/yol/dxc \
  --icd /tam/yol/vk_swiftshader_icd.json \
  --out /tam/yol/renk-test-kaniti
```

Testler gerçek `Tiles/Reduce/Apply` HLSL'ini SPIR-V'ye derleyip belirtilen yazılım Vulkan aygıtında çalıştırır; CPU palet, ABI/admission ve kaynak yaşam süresi testlerini de çalıştırır. `results.json` üretim kaynak SHA-256'larını, komutları, test kapsamını ve çalıştırılan ortamı içerir. DXIL kaynak kapanışı/hash doğrulaması Windows proje hedefinde ve çapraz derleyicide zorunludur. Shader üretimi ayrı ve açık bir işlemdir; normal derleme kontrol edilen başlıkları sessizce değiştirmez.

Sentetik testler gerçek oyun başarısını garanti etmez. Ölçülen hata ve süreler test raporundadır; yazılım Vulkan süreleri test upload, bekleme ve readback'lerini içerir, donanım GPU süresi değildir. Ortak kromatik kayma dışındaki bölgesel model değişiklikleri, parlaklık/pozlama dalgalanması, kırpılmış renk bilgisi veya yeterli ortak renk kanıtı olmayan kareler çözüldü diye sunulmaz.
