# 28. aşama · Önceki Windows çalışmasının profiliyle yeniden hazırlık

**İki kaynak veritabanını yeni bir Windows makinesinde birebir yeniden ürettik.** MiniEngine’in bilinen 25 programında, kök imzası kaldırılmış dosyalar da buna dahil. RDNA 4, 3 ve 2 hedeflerinin her birinde 24 durumun tamamı ve 48 derlenmiş değer WARP üzerinden alınan referansla eşleşti. Uygulamanın hangi grafik durumlarını isteyeceğini önceden bilmediğimizde bu sonuç geçerli değil.

16 Aralık 2026 · [Güncel deney kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/99818d4454b01725b14b7d587b5e580de75894ef/asd) · [Windows örnek işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49750227851/job/153259572260) · [Seçili günlük](kanit/49750227851-AE.txt) · [Ana rapor](RAPOR.md)

## Yeni çalışmada okuyucu ne aldı?

[27. aşamada](ASAMA-27.md) kaynak ve imzasız kopyanın katalogları aynı CI çalışması içinde oluşturuldu. Burada okuyucunun beklediği bütün özetler [önceki Windows çalışmasının](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49748982338/job/153255434229) verilerine göre önceden sabitlendi. Kaynak işi Intel Xeon Platinum 8573C, yeni iş AMD EPYC 9V45 kullandı. Her iki Windows ortamında MSVC 19.52.37029 ve Windows SDK 10.0.26100.0 vardı.

1. [3.540 baytlık katalog](ae_profile.txt) her programın aşamasını, imza ailesini, karıştırma seçimini ve SM 6.2 programının tam ve imzası çıkarılmış kopyalarının SHA-256 özetlerini taşır. Boyut LF satır sonları içindir. Katalogda shader veya PSDB baytları yok.
2. [Kaynak profili](ad_compute.h) ve [grafik tarifi](ab_alt.h) bilinen beş imzayı cihaz açmadan üretir. Profil, kodda tanımlı kurallara, RGB10A2 hedefine ve örnek uygulamanın ayarlarına bağımlıdır. Tek başına metin kataloğu yeterli olmaz.
3. [Deney yürütücüsü](ae_check.py) iki ayrı dizinin her birine, içerik özetine göre sıralayıp numaralandırdığı 25 programı ve beş imzayı koydu. Bir dizinde tam dosyalar, diğerinde sadece imzası çıkarılmış dosyalar vardı. Aynı CI makinesinde önceki deneylerden başka dosyalar da bulunuyordu. Dosya sistemi erişimini engelleyen bir sanal alan kullanılmadı.
4. [Okuyucu](phase28.py) ayrı Python sürecinde çalıştı. Kaynak dosya adlarını, önceki SODB’yi veya o çalışmanın WARP kayıtlarını okumadı. 25 programın tamamının tek bir sürüme uyduğunu, beş imzanın doğru olduğunu ve çıkan kayıt dizisinin önceki SHA-256 özetiyle eşleştiğini denetledi. Ancak bundan sonra derleme için çıktı yazdı.
5. Her iki aday da masaüstü referansından önce derlendi. Daha sonra aynı çalışma içinde yeniden üretilen AD sonuçları, WARP kayıtları ve beşer alt küme ile karşılaştırıldı. İki adayda da grup bağlantıları ve derlenmiş değerler aynıydı. WARP, AMD sürücüsünü veya AMD PSDB dosyasını kullanmadı.

## Sonuçlar

| Girdi | SODB boyutu | Önceki çalışmayla SODB | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---|---:|---:|---:|
| SM 6.2, gömülü imza var | 577.536 bayt | Aynı SHA-256 | 24/24 | 24/24 | 24/24 |
| SM 6.2, gömülü imza çıkarılmış | 565.248 bayt | Aynı SHA-256 | 24/24 | 24/24 | 24/24 |

Her satır kendi referansıyla karşılaştırıldı. İki satırın birbirleriyle ortak derlenmiş anahtar sayısı sıfır. Dolayısıyla kaynak kodu ve kullanılan motor imzası aynı olsa bile yanlış dosya sürümü seçilirse bu örnekte önceden derlenen 24 anahtarın hiçbiri eşleşmiyor.

**Dosya ve içerik ayrımı.** İki kaynak SODB için SHA-256 değerleri [AD](kanit/49748982338-AD.txt) ve [AE](kanit/49750227851-AE.txt) günlüklerinde birebir aynı. Altı AMD PSDB dosyasının tam SHA-256 özetlerinin tamamı farklı. Yeni iş içinde aynı girdinin iki ayrı AMD derlemesi de farklı dosya özetleri verdi. Bu farkın nedeni belirlenmedi. İçerik karşılaştırması yeni iş içindeki iki derlemeyi kapsıyor. Farklı Windows çalışmalarının PSDB içeriklerinin tüm sütunları karşılaştırılmadı.

| Yeni çalışmada bir derleme | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|
| Tam program, PSDB bayt / sn | 176.128 / 0,1200 | 172.032 / 0,1209 | 172.032 / 0,1071 |
| İmza çıkarılmış, PSDB bayt / sn | 176.128 / 0,1112 | 172.032 / 0,1212 | 172.032 / 0,1051 |

Süreler tek tek AMD derleyici işlemlerine ait. Kurulum, oyun yükleme veya kare sürelerini ölçmüyor.

Tek başına gömülü imzayla motorun oluşturduğu imza arasında [27. aşamada](ASAMA-27.md) görülen beş ortak SM 6.0 anahtarının yerini de doğruladık. Üç hedefte de beşi Bitonic sıralama işlemlerindeydi. SSAO’da 0/4, PostEffects’te 0/6, GraphicsCommon’da 0/5 ve Display’de 0/4 ortak anahtar vardı.

## Hata denetimleri

Windows okuyucusunda her iki küme için birer kez karışık sürüm, kopya program, tek bit değişikliği, eksik dosya ve yanlış motor imzası denendi. **10/10 ret**, hatalı girişte çıktı yok. Bu laboratuvarın sıkı profili kısmi listeyi desteklemiyor.

[İlk AE çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49749791530/job/153258070544) sırasında bir Python içe aktarımı eksikti. Masaüstü kaynak listesi açılmadan `NameError` oluştu. [Düzeltme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/99818d4454b01725b14b7d587b5e580de75894ef) eksik içe aktarımı geri getirdi ve iki kaynak listesini çevrimdışı sınayan testi ekledi. Başarılı koşuda AB, AC, AD ve AE yeniden çalıştı.

Yerel testleri depo kökünde `python3 -B -m unittest discover -s asd -p 'a?_test.py' -v` ile tekrarlamak mümkün. [AC](ac_test.py), [AD](ad_test.py) ve [AE](ae_test.py) için sekiz test geçti. AE bölümünde 400 farklı sıralama tanındı. 154 hatalı küme ve katalogdaki her baytta birer bit değiştirilen 3.540 deney reddedildi.

[Windows iş akışında](../.github/workflows/asd.yml) örnek işi `phase25.py` üzerinden dört deneyi çalıştırıyor. Kaynak paketleri, derleyici kimlikleri ve Microsoft MIT bildirimi [NOTICE](NOTICE) ile [ana raporda](RAPOR.md) kayıtlı. Bu deneylerin çıktısında shader, SODB, PSDB veya oyun paketi paylaşılmadı.

[Son çalışmanın](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49750227851) iki işi de geçti. [Ana laboratuvardaki](kanit/49750227851-regresyon.txt) 53 adım ve örnek işindeki 10 adım başarılı. Bu sayılara ortam hazırlığı ve temizlik dahil. K5 Windows denetiminde yalnız WARP kullanıldı. İki işlemde 768 çağrı tamamlandı, bekleyen temizlik kaydı kalmadı. Bu WARP sonucu fiziksel karttaki sayaçların doğruluğunu kanıtlamaz.

## Lemmylevni için karar

Önceden doğrulanmış bir motor ve sürüm profili ile yereldeki program dosyalarını eşleştirmek bu örnekte işe yarıyor. Katalogda tanınmayan bir oyun, farklı bir yama veya ilave bir grafik ayarı için kapsam bilinmiyor. Aynı dosyalarda yalnız renk biçimi değiştiğinde oluşan kayıp için [26. aşamaya](ASAMA-26.md) bakılabilir.

İlk açılıştan önce oyunun gerçek PSO listesine veya bağımsız olarak doğrulanmış eşdeğer bir tarife erişim hâlâ gerekiyor. DX12 ve yükseltici tespitinden tek başına bu liste çıkarılamıyor. Bir oyunda sürücünün hazırlanan dosyayı kullanması ve aynı rotada takılmaların azalması ayrıca ölçülmeli. Bu deney için ticari oyun veya kullanıcı bilgisayarı kullanılmadı. Ürün, kurucu ve gecikme ayarları değişmedi.

## Oyun deneyi için önerilen karar ölçütü

Aşağıdaki eşikler bir sonraki karar için öneri. Bu aşamada ölçülmüş oyun verisi yok.

- Aynı çevrimdışı oyunda, aynı sürücü ve görüntü ayarlarıyla sabit bir rota seçilir. İlk geçişteki takılmalar ile aynı rotanın sıcak tekrarları ayrı tutulur. Her iki koşulda da geri alınabilir, eşdeğer başlangıç önbellekleri gerekir. Genel sürücü önbelleğini silmek bu protokole dahil değil.
- Hazırlıksız, yalnızca derlenmiş ve derlenip kaydedilmiş durumlar sırayla değiştirilerek karşılaştırılır. Her koşul için en az üç tekrar önerilir. Mümkünse PSO oluşturma anları, işlemci ve GPU zaman çizelgeleri aynı kayıtta ilişkilendirilir. İlk açılış beklemesi ayrıca raporlanır.
- Temel kare süresinin 1,5 katını aşan ardışık gerçek kareler tek bir olay sayılır. 30 FPS tabanında sınır 50 ms, 60 FPS tabanında 25 ms. Üretilmiş ara kareler bu hesaba katılmaz. Gösterim aralığı ve giriş gecikmesi ayrıca izlenir. P99 kare süresi, en uzun olay, eşik üzerindeki toplam süre ve olay sayısı birlikte değerlendirilir.
- İlk hedef aynı rotada olay sayısında en az %30 düşüş. Başlangıçta çok az olay varsa tek bir kayıp olaya dayanarak yüzdeyle karar verilmez. Kare süresi, gecikme, görüntü veya kararlılık kötüleşirse tek başına olay sayısı başarı sayılmaz. Doğru sürüm profiline erişim veya önbellek kullanımı kanıtlanamıyorsa genel kurucuya geçilmez.

Örnek hesapta olayların yarısı PSO oluşturma beklemesinden kaynaklansın. Bu olayların dörtte üçünde gereken kayıtlar bulunuyor ve bunların beşte dördü hızlanınca eşik altında kalıyorsa, toplam olay sayısındaki beklenen düşüş %50 × %75 × %80 = %30 olur. Üç oran da açıklama için varsayıldı. Hesap, olayların birbirinden ayrılabildiğini ve yeni bir darboğaz oluşmadığını varsayıyor.
