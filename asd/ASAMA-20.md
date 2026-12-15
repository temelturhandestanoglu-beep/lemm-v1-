# 20. aşama · İlk açılıştan önce hangi shader verisini kullanabiliriz?

16 Aralık 2026 · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49675312626) · [Test edilen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/38313d0bf1715233ace5a64a685221252eaf4883/asd) · [Seçili komutlar ve sonuçlar](kanit/49675312626-V.txt) · [Yerel testler](kanit/v-yerel.txt) · [Ana rapor](RAPOR.md)

**Önceden doğrulanmış bir sürüm profili varsa, hazırlık için doğru kaynağı oyunu başlatmadan seçebildik.** Sekiz sentetik durumda seçilen veriler üç AMD hedefinde derlendi. Kalan 22 durumda hazırlık, AMD derleyicisini çalıştırmadan durdu. Gerçek oyunlarda bu profili ve gerekli dosyaları ilk açılıştan önce nasıl elde edeceğimiz açık.

## Aynı görünen iki SODB

En önemli kontrol, aynı uygulama adı, EXE adı, motor, sürümler ve uygulama GUID’siyle iki ayrı SODB hazırlamaktı. Her biri 503.808 bayttı. Aynı 16 shader programını taşıyor ve 32 grafik durumu bildiriyorlardı. **32 grafik anahtarından tek bir tanesi bile ortak değildi.** [D deneyindeki](ASAMA-4.md) iki farklı durum listesi bu farkı yarattı.

İki dosyayı da sırayla aynı konuma yerleştirdik. Profilde SHA-256 özeti kayıtlı ilk dosya kabul edildi. İkincisinin yanına kendi doğru özetini de koyduk. Kaynak klasörünün sunduğu bu bilgiye güvenmeyen okuyucu dosyayı reddetti. Yanında kullanılabilir başka kaynaklar varken de aynı durum oluştu.

Bu sonuç iki kısıtı gösteriyor. Birincisi, örnekte dosya boyutunu, uygulama kimliğini, shader içeriklerini ve kayıt sayısını birlikte bilmek yanlış grafik durumlarını ayırt etmeye yetmedi. İkincisi, dosya özeti yalnızca önceden onaylanmış baytları tanır. Aynı durumları farklı sırayla kaydeden yeni bir veritabanı da yeniden onay gerektirebilir. Profili kimin doğrulayacağı henüz çözülmedi.

## Kaynak seçim kuralı

[Deney üreticisi](phase20.py) Windows’un geçici dizininde her koşul için yeni bir sentetik dosya ağacı oluşturdu. [Okuyucu](v_consumer.py) her seferinde yeni bir Python sürecinde çalıştı. Üretici, beklenen sürüm bilgisini ve izin verilen özetleri ayrı bir kanaldan verdi. Profil aynı CI çalışmasında üretildi. Bu deney bağımsız bir yayıncının imzasını veya gerçek bir mağaza kaydını doğrulamıyor.

1. [Seçici](v_source.py), mevcut kayıt varsa ya da kayıt sorgusunun durumu bilinmiyorsa dosya okumadan duruyor. Bu üç durum test girdisiyle veriliyor. V aşamasında D3DSCR sorgusu veya kaydı yapılmadı. [J deneyinde](ASAMA-10.md) WARP üzerinden mevcut kayıtlar okunamamıştı.
2. Yalnızca beş sabit dosya yolu içerik kaynağı olabilir. Bunlar laboratuvar EXE’si, deney için oluşturduğumuz sürüm işareti, hazır SODB, shader tablosu ve grafik önbelleği. Veritabanının olası üç günlük veya paylaşımlı bellek dosyası için yalnızca varlık kontrolü yapılıyor. Bilgisayar taranmıyor. Sembolik bağlantılar, Windows yönlendirme noktaları ve tekten çok sabit bağlantısı olan dosyalar reddediliyor.
3. Grafik kaydı içeren onaylı SODB varsa doğrudan onu kullanıyoruz. Bu, yeniden hazırlama maliyetinden kaçınan bir tercih. Hazır dosyadan daha geniş bir grafik listesi aranmıyor. Yalnız compute içeren onaylı dosyanın yerini başka bir kaynak ancak doğrulanmış grafik durumları ekliyor ve profildeki compute kümesini eksiksiz koruyorsa alabiliyor. İki dosya birleştirilmiyor. Bu kararda kullanılmayan hazır compute dosyasının kapsamı profil bilgisine dayanıyor.
4. Hazır dosya yoksa [U deneyindeki](ASAMA-19.md) sınırlı v2 shader tablosu, v28 grafik listesi ve kök imzası kuralları kullanılıyor. Grafik listesi bulunmazsa grafik ayarı tahmin edilmiyor. Mevcut fakat tanınmayan bir SODB varsa başka yola geçilmiyor.
5. Seçilen SODB’nin bir kopyasında Microsoft aracıyla beş kimlik alanı ve GUID kontrol ediliyor. Ayrı kopyada [SDK okuyucusu](v_inspect.h), `ID3D12StateObjectDatabase1` ile kayıtları tek tek açıyor. Kök imzasının varlığını, shader aşamalarını, anahtarların benzersizliğini ve grafik ile compute sayılarını denetliyor. Bu okuyucu yalnızca laboratuvarın kısıtlı Win64 tanımlarını, en fazla 192 PSO’yu ve sıfır ek durum nesnesini kabul ediyor. SDK’ya kaynak dizinin yolu verilmiyor.
6. Her AMD hedefi ayrı bir kopyayı derliyor. Çıktıda uygulama, eklenti, aile, ABI, veritabanı tutarlılığı ve grup sayıları kontrol ediliyor. Her hedef için SODB anahtarları ve shader özetleri, ardından PSDB anahtarları ve her anahtara bağlı iki değer türünün SHA-256 özetleri aynı çalışmadaki D veya U referansıyla karşılaştırılıyor. Hazır dosya yolunda aynı dosyanın yeniden derlenmesi, diğer yolda ise yeniden üretilen tanımlar sınanıyor.

## Windows sonuçları

| Deney | Seçilen kaynak ve karar | Grafik | Compute |
|---|---|---:|---:|
| ready | Onaylı karma SODB | 64 | 16 |
| loose | Shader tablosu ve grafik listesi | 64 | 16 |
| incomplete | Bir VS ile başka bir çiftin PS’si eksik, sekiz grafik durumu atlandı | 56 | 16 |
| no-cache | Yalnız shader tablosu | 0 | 16 |
| priority | Karma SODB var, boş ek dosyalar okunmadı | 64 | 16 |
| more-complete | Hazır compute kapsamını koruyan ve grafik ekleyen kaynak | 64 | 16 |
| compute-file | Onaylı compute SODB | 0 | 16 |
| twin-a | Profille eşleşen grafik SODB | 32 | 0 |
| **Her hedef için toplam** | **Sekiz işlem** | **344** | **112** |

24 derlemede **1.368 girdi kabul edildi, derleyici reddi sıfır**. Her hedefte 456 anahtar ve 912 değer karşılaştırması eşleşti. Tekrarlanan girdiler toplama dahil. Bunlar benzersiz oyun durumları veya sürücü isabetleri olarak yorumlanamaz. [U deneyinde](ASAMA-19.md) WARP ile yakalanan ve doğrudan API ile yazılan compute SODB anahtarları arasındaki fark devam ediyor.

### Boyut ve süre

SODB sütunu bayt, AMD sütunları PSDB baytı ve tek derlemenin saniye cinsinden süresini gösteriyor. İndirme, profil oluşturma, dosyaları okuma ve SDK doğrulama süresi hariç. Sonuçlardan gerçek kurulum süresi tahmin edilemez.

| Deney | SODB | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|
| ready | 700.416 | 667.648 / 0,2029 | 667.648 / 0,2159 | 835.584 / 0,2551 |
| loose | 700.416 | 675.840 / 0,1988 | 663.552 / 0,2132 | 835.584 / 0,2516 |
| incomplete | 679.936 | 598.016 / 0,1869 | 598.016 / 0,1970 | 741.376 / 0,2306 |
| no-cache | 503.808 | 118.784 / 0,0939 | 118.784 / 0,1028 | 118.784 / 0,0959 |
| priority | 700.416 | 671.744 / 0,2120 | 671.744 / 0,2103 | 827.392 / 0,2653 |
| more-complete | 700.416 | 675.840 / 0,2058 | 671.744 / 0,2067 | 831.488 / 0,2630 |
| compute-file | 503.808 | 118.784 / 0,0945 | 118.784 / 0,1034 | 118.784 / 0,0972 |
| twin-a | 503.808 | 315.392 / 0,1138 | 335.872 / 0,1220 | 380.928 / 0,1424 |

### Aynı SODB derlendiğinde dosya değişebiliyor

`ready`, `loose`, `priority` ve `more-complete` için derleyiciye verilen SODB’ler aynı SHA-256 özetine sahipti. Her hedefte dört ayrı PSDB dosya özeti çıktı. Örneğin RDNA 4 çıktısı 667.648 ile 675.840 bayt arasında değişti. Buna rağmen dört derlemenin de 80 anahtarı ve 160 değeri aynı hedefin referansıyla eşleşti. Yalnız compute içeren iki koşulda boyut sabit kaldı ve yine farklı dosya özetleri çıktı.

**Kararımız** her dağıtılan dosyanın bütünlüğünü kendi özetiyle kontrol etmek. İki ayrı derlemenin aynı sonucu verdiğini değerlendirirken hedef, kimlik, anahtar ve bağlı değerler de karşılaştırılmalı. Dosyanın neden farklı yazıldığını bu deney belirlemiyor.

### Derleme başlamadan durulan 22 koşul

| Neden | Sayı | Koşullar |
|---|---:|---|
| Profil, kayıt veya sürüm | 5 | Profil yok, mevcut kayıt, kayıt durumu belirsiz, EXE değişmiş, içerik sürümü değişmiş |
| Doğrulanabilir veri yok | 4 | EXE ve sürüm işareti dışında boş dizin, yalnız boş arşiv yer tutucuları, ilgisiz dosyalar, shader tablosu olmayan grafik listesi |
| Tablo veya önbellek uyuşmazlığı | 2 | Kesik grafik listesi, iki PS kimliğinin içeriği değiştirilmiş |
| Dosya bütünlüğü veya bağlantı | 3 | Boş SODB, son baytı eksik SODB, ek sabit bağlantı |
| Kaynak onayı | 3 | Diğer grafik dosyası, aynı dosya ile geçerli alternatif, aynı özet için iki onay kaydı |
| Kimlik veya kapsam | 2 | Farklı GUID, gerçekte 64 + 16 iken profilde 63 + 17 |
| Eşlik eden dosyalar | 3 | `-wal`, `-journal`, `-shm` |

30 koşulun tamamında işlem öncesi ve sonrası kaynak dizini karşılaştırmaları eşleşti. Dosya adları ve öznitelikleri, beş içerik yolunda ayrıca SHA-256 denetlendi. Boş arşiv yer tutucularının içeriğine bakılmadı. Geçici girdi ve çıktı ağaçları kaldırıldı. Süreç ayrımı, dosyalara eşzamanlı müdahaleyi engelleyen bir güvenlik sınırı sağlamıyor.

### Sürüm karışması ve farklı CI çalışmaları

İki sentetik sürümde EXE ve program baytları aynı kaldı. Sürüm işareti, shader kimlikleri ve grafik listesi değişti. İki profil, iki sürüm işareti, iki shader tablosu ve iki grafik listesiyle 16 birleşimi yerelde denedik. İki doğru birleşim kabul edildi. Sekizinde sürüm, dördünde program eşlemesi, ikisinde grafik listesi uyuşmadığı için kalan 14 birleşim reddedildi. Ardından izlenen beş yol dışındaki bir test dosyasını değiştirdik. Seçim aynı kaldı. Gerçek içerik güncellemesi bu beş kaynağa yansımıyorsa bu yöntem güncellemeyi algılayamaz.

[Önceki D günlüğünün](kanit/49630402903-D.txt) dokuz sabit SODB özetiyle yeni dokuz dosyanın günlüklerini çapraz karşılaştırdık. Aynı isimli dokuz dosyanın dokuzu da önceki boyut ve özetle eşleşti. Diğer 72 karşılaştırmanın 32’sinde boyutlar eşitti, hiçbirinin özeti eşleşmedi. Bu, eski özet listesinin sabit örnekleri tanıyabildiğini gösteriyor. Eski liste V sürecine girdi olarak verilmedi. Bu kontrol [günlükler üzerinden](kanit/v-yerel.txt) sonradan yapıldı.

[Önceki U çalışmasına](kanit/49672621933-U.txt) göre tohum değiştiğinde dört aday SODB’nin özeti de değişti. WARP üzerinden alınan compute referansı ise aynı kaldı. U’daki program kimlikleri ve sıralama yeniden üretildiğinden eski bir aday özetini her üretime taşımak güvenilir bir varsayım olmaz.

### İlk koşunun hatası ve ek kontroller

[İlk çalışmada](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49675061808) 22 ret kontrolü tamamlandı. Ardından SDK `V SDK graphics=64 compute=16` bildirdiği hâlde geçerli `ready` koşulu `ValueError: ('V scope', 'ready')` ile durdu. İlk okuyucunun satır sonuna bağlı düzenli ifadesi CRLF ile eşleşmiyordu. [Düzeltme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/38313d0bf1715233ace5a64a685221252eaf4883) metni satırlara ayırıp tam olarak bir doğru sayaç satırı arıyor. Üç farklı satır sonu biçiminde geçerli, yanlış dağılımlı, eksik ve tekrarlı sayaç için 12 benzetim geçti.

[Yerel Python deneyi](kanit/v-yerel.txt) EXE, içerik sürümü, hazır SODB, shader tablosu, grafik listesi ve kayıt durumu için 1.296 birleşimi ayrı bir beklenti tablosuyla karşılaştırdı. Tamamı eşleşti. 27 durumda bir kaynak seçildi, 1.269 durumda hazırlık durdu. Dağılım test tasarımına ait. Yerelde gerçek DXIL veya AMD eklentisi kullanılmadı. Ayrıca okuma sonundaki değiştirme, büyütme ve kısaltma denemeleri reddedildi. Beş dosya için de sınırı bir bayt aşan giriş, içeriği açılmadan durduruldu.

## Tekrar üretim ve kapsam

GitHub Actions `windows-2025`, görüntü `windows-2025-vs2026` sürüm `20261207.335.1`, Windows Server 2025 Datacenter yapı 26100, AMD EPYC 7763, Hyper-V Video ve Python 3.12.10. V için fiziksel GPU ve WARP kullanılmadı. U ve D referansları ayrı adımlarda WARP ile karşılaştırıldı. U tohum değeri `5166264039816163443`.

Microsoft.Direct3D.D3D12 1.621.0 ve iki AMD.ASDCompilerPlugin paketi, A0’da sabitlenen SHA-256 özetleriyle doğrulandı. RDNA 4 için `AMD_NAVI48:gfx1201`, RDNA 3 için `AMD_NAVI31:gfx1100` hedeflerinde 32.0.32029.2010 ve ABI `9007201353795546` kullanıldı. RDNA 2 için `AMD_NAVI21:gfx1030` hedefinde 32.0.21045.29003 ve ABI `9007200633975115` kullanıldı. Bu hedefler fiziksel kart modelini veya kurulu sürücüyü tanımlamıyor.

[İş akışında](../.github/workflows/asd.yml) D, E ve U tamamlandıktan sonra geçici çalışma dizininde `python -u "$env:GITHUB_WORKSPACE\asd\phase20.py"` çalıştı. Her senaryoda alt süreç `python -I -B -u v_consumer.py` ile başlatıldı. Deney için yeni dış paket indirilmedi. [A0 lisans özeti](RAPOR.md) ve [NOTICE](NOTICE) geçerli. [Microsoft SODB belirtimi](https://microsoft.github.io/DirectX-Specs/d3d/StateObjectDatabase.html), [kayıt arayüzü](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html) ve [Epic’in geliştirici iş akışı](https://dev.epicgames.com/documentation/unreal-engine/generating-a-state-object-database-for-advanced-shader-delivery) ilgili başvuru kaynaklarıdır.

**Sonraki karar.** İlk açılış öncesinde güvenilir bir kaynaktan sürüm ve içerik eşlemesi sağlanabiliyor mu? Bir sonraki deney, üreticiyle aynı çalışmayı paylaşmadan önceden sabitlenen bir profilin bağımsız oluşturulmuş girdiler ve yama sonrası eski veriler üzerindeki kararını sınamalı. Mevcut denemede üretici ile okuyucu aynı CI ortamını paylaşıyor. Gerçek bir oyunda hangi verinin erişilebilir olduğu, otomatik kullanım, gerçek isabet oranı, FPS ve takılma etkisi bilinmiyor. Kurucu ve ürün kodu değişmedi. Kullanıcı bilgisayarı için yeni bir test gerekmiyor.
