# Lemmylevni • ASD fizibilite laboratuvarı

**16 Aralık 2026 · [Altı UE kaydı ve DX12 takılma ölçümü](MOTOR-ALTI-KAYIT.md).** [Son karşılaştırmada](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49890002836) önceki kayıtta 630. karede görülen bir grafik durumu yeni kayıtta 4. karede gerekti. İlk listeyi koruyunca ActionRoguelike örneği 22/27’den 26/27’ye döndü. Ateliers-Key’de 32 ek aday, 576 koşulda toplam %42,32 daha çok isteğe yetişti ve %56,12 daha fazla iş başlattı. 65.536 yapay geçiş dizisinde temel havuzdan fazla tampon oluşturan örnekler 76’dan 15’e indi. [Ölçüm derlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49887200362) yalnız araştırma dalında. Ürün değişmedi. Gerçek oyun ve fiziksel kartta takılma etkisi bilinmiyor.

**16 Aralık 2026 · [İki UE kaydı, ilk kullanım ve değişken tamponlar](MOTOR-IKI-KAYIT.md).** İki ActionRoguelike kaydında 1–60. karelerde ortak 22 hesaplama durumu bulundu. İlk grafik isteği değişti. [Windows ve Linux testinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49883700369) DirectCraft++’ın bilinen kaynak profiliyle iki DX12 kaydından beş ek durum hazırlandı, 32.768 piksel eşleşti. Dört hazır durumun çağrı süresi eski ön filtreyle 90,30 µs, yeni indeksle 3,00 µs oldu. Hazırlık dahil toplam süre klasik yöntemin %2,11 üzerinde. İki WARP bellek örneğinde 46 yerine 38 tampon oluşturuldu. Ürün değişmedi. Fiziksel kartta takılma oranı bilinmiyor.

**16 Aralık 2026 · [Kısmi grafik programları, klasik ön hazırlık ve AMD sürücü geçişi](MOTOR-PGP.md).** [Son WARP deneyinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49852950506) 324 süreç ölçüldü. Kontur çizgisindeki görüntü farkı nedeniyle yalnız üçgenler kısmi programlarla çizildi. Düzeltilen karma yol 72 çizimde 294.912 pikseli eşleştirdi. Toplam süreyi en düşük tutan yöntem klasik DX12 oldu. Dört klasik PSO’yu erken hazırlayıp ön eleme uygulamak dört isteğin çağrı süresini %93,71 kısalttı, hazırlık dahil toplam süreyi %13,62 artırdı. AMD çevrimdışı hedefi kısmi programları reddetti. Tam yedi durumun çıktısı doğrulandı. Sürücü değişimi benzetimdi. Fiziksel kart ve oyun içi etki ölçülmedi. Ürüne eklenmedi.

**16 Aralık 2026 · [Oyun kaynağından tam DX12 durumları](MOTOR-KAYNAK.md).** DirectCraft++ 1.1.5’in grafik koduyla WARP’ta sekiz istek ve 32.768 piksel eşleşti. 36 süreçte ölçülen grafik hazırlığının ortanca toplam süresi doğrudan derlemede 17,361 ms, hazır shader ile 1,894 ms, dört PSO da önceden oluşturulduğunda 2,034 ms oldu. Son yöntemde istek anına 0,058 ms kaldı. Ayrı UE örneğinde dört hesaplama kimliği eşleşti, grafik kaydı yoktu. Fiziksel kartta oyun içi takılma etkisi ölçülmedi. Ürünle birleştirilmedi.

**16 Aralık 2026 · [Gerçek shader arşivleri ve seçici AMD hazırlığı](MOTOR-ARSIV.md).** İki UE projesine ait dört arşivden 8.741 kayıt okundu. Aynı sürümün tam bağlama profili olmadığı için oyunlardan PSO üretilmedi. [Ayrı laboratuvar uygulamasında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49800956056) 96 çizim karşılaştırması geçti. Önceden derlenmiş 20 durum doğrulandı, kalan 16 durumun eklenmesiyle 72 AMD değeri tam derlemeyle eşleşti. Hazırlığı bildiren uygulamada 55 çağrı 36'ya indi. Otomatik sınırın sabit sınıra göre yardımcı işlemci çevrimleri %24,3 daha düşük, gönderime kadarki süresi %4,19 daha uzundu. Kart bilgisi benzetildi. Oyun ve fiziksel kart sonucu yok. Ürünle birleştirilmedi.

**16 Aralık 2026 · [Değişken geçiş, gerçek oyun kayıtları ve büyük bellek yükü](MOTOR-GECIS.md).** Üç gerçek UE projesinde 5.863 kayıt okundu. ActionRoguelike'ta 433 shader kimliği yardımcı dosyalarla eşleşti, oyuna ait shader derlenmedi. [Ayrı hazırlık testinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49783590447) 24 yeni yapay rotada 2.304 isteğin 1.342'si hazır karşılandı. Sabit liste 1.097 istek karşıladı. Gönderime kadarki süre sabit listeye göre %1,6 kısaldı. Hazırlıksız duruma göre işlemci çevrimleri %4,2 arttı. Büyük tampon deneyi 2.817 tahsisi 88'e indirdi. Ürünle birleştirilmedi.

**16 Aralık 2026 · [İlk kullanım, arşiv eşleştirme ve geçici tamponlar](MOTOR-ILK-KULLANIM.md).** [İki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49778917298) [deneyde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49779456899) son iki geçişe göre seçim sabit listeye kıyasla kullanılmayan hazırlıkları 132'den 30'a indirdi. Hazırlıksız duruma göre WARP'ın ölçülen toplam süresi %13,5 ve %15,6 kısaldı, süreçteki işlemci çevrimleri %8,6 arttı. Dönüşümlü rotalarda sabit liste daha hızlıydı. Geçici tamponların tahsisi 384'ten 21'e, en yüksek canlı alanı 1.536 KiB'den 768 KiB'ye indi. Gerçek oyun önbelleği, VRAM ve takılma etkisi doğrulanmadı. Ürünle birleştirilmedi.

**16 Aralık 2026 · [Bağımsız oyun motoru deneyleri](MOTOR-DX12.md).** [18 ayrı WARP sürecinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49775278707) D3D12 kütüphanesi tekrarlanan istekleri hızlandırdı. İlk 12 istek için fark 0,07 ms ile sınırlı kaldı. Bellek deneyinde yeni tampon sayısı 48'den 7'ye indi. Cronos'un tam ve demo sürümlerinde aynı adlı AMD önbellek kaydı listeleniyor. Sürüme ait veri ve oyun etkisi doğrulanmadı. Üründen bağımsız çalışıldı.

**16 Aralık 2026 · [29–37. aşamalar ve paket kararı](ASAMA-29-37.md).** [Birleşik Windows ve Linux denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49770764898) geçti. Araştırma adayında DX12 temel kareleri ve FG çıkışı ayrı ölçülüyor. Üç görüntü birleştirme shader'ı derleme sırasında hazırlanıyor. Mochizuki'nin liste hazırlama işi ve gereksiz derinlik dokusu tahsisleri azaltıldı. [ASD hazırlığı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49769939361) iki MiniEngine girdisinde doğrulandı. Cronos için uyumlu tam profil ve fiziksel kartta oyun sonucu eksik. Tek parça paket oluşturulmadı.

**16 Aralık 2026 · [Sabit profille iki ayrı Windows çalışması](ASAMA-28.md).** MiniEngine’in bilinen SM 6.2 programları için gömülü imza varken ve çıkarıldığında iki ayrı SODB’yi birebir yeniden ürettik. Her küme kendi WARP referansında üç AMD hedefinde 24/24 eşleşti. İki kümenin birbiriyle ortak anahtarı sıfırdı. On hatalı girdi çıktı üretilmeden reddedildi. Ticari oyunlarda takılma etkisi bilinmiyor. [Windows doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49750227851).

[Gömülü imzalar](ASAMA-25.md) tek başına kullanıldığında [motor profiliyle](ASAMA-27.md) yalnızca 5/24 derlenmiş anahtar ortak çıktı. [52 kayıtla yapılan karşılaştırmada](ASAMA-26.md) iki imza ve iki renk biçimi 48 grafik durumundan 32’sini karşıladı. Önceki seçimde bu sayı 16’ydı. Hangi biçimlerin dışarıda kaldığı sonuca doğrudan etki ediyor.

**16 Aralık 2026 · [Tek hazırlıkla sekiz grafik ayarı](ASAMA-24.md).** Microsoft’un 11 grafik durumunu dört renk biçiminde ve iki örnekleme ayarında denedik. Her AMD hedefi için tek PSDB’de 88/88 durum eşleşti. Önceden dışarıda bırakılan sRGB denemesinde 0/11 eşleşme oldu. İki WARP sahnesinde 176 görüntü çifti aynıydı. Kasıtlı efekt değişimi ikinci sahnede yakalandı. AMD sürücüsünde önbellek kullanımı ve gerçek oyunda takılma etkisi bilinmiyor. [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49743965925).

**16 Aralık 2026 · İlk açılıştan önce grafik hazırlığı.** [Microsoft’un MIT lisanslı örneğinde](ASAMA-23.md) doğru kök imzası ve grafik ayarları verildiğinde, uygulamayı başlatmadan seçilen 11 durumun tamamı RDNA 4, 3 ve 2 için WARP referansıyla eşleşti. Renk hedefi değiştiğinde aynı shader’larla 0/11 eşleşme oldu. [Güncel grafik listesi bulunmayan sentetik deneyde](ASAMA-22.md) eski sürümden 17/64 grafik ve 16/16 compute durumu karşılandı. Yalnız shader listesinden genel bir takılma düzeltmesi çıkarmak için yeterli kanıt yok. Gerçek oyun ve kare süresi etkisi bilinmiyor. [Windows doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49740742186).

[Güncelleme sonrası önbellek seçimi](ASAMA-21.md) deneyinde iki eski sentetik sürümün SODB dosyaları ayrı Windows çalışmalarında aynı SHA-256 özetleriyle üretildi. 12 doğru eşleşme kabul edildi, 132 yanlış eşleşme reddedildi. Üç AMD hedefinde kasıtlı derleme hatası sonrasında doğru ayarla yeniden hazırlık geçti. Sürücü değişimi ve kayıt sahipliği benzetildi. Gerçek oyunda kullanılabilir veri, isabet ve takılma etkisi bilinmiyor.

[İlk açılış öncesi kaynak seçimi](ASAMA-20.md) deneyinde güvenilir sürüm profiliyle sekiz uygun sentetik girdi kümesi üç AMD hedefinde derlendi. 22 hatalı veya belirsiz durumda derleme başlamadı. Aynı uygulama kimliği, aynı shader’lar, aynı boyut ve aynı PSO sayısı farklı grafik durumlarını gizleyebiliyor. Gerçek oyunlar için bağımsız sürüm bilgisi ve kaynak erişimi hâlâ açık.

[Shader kimliğinden karma SODB’ye](ASAMA-19.md) deneyinde, bağımsız kimliklerle eşlenen 48 sentetik programdan 64 grafik ve 16 compute durumu hazırladık. Üç AMD hedefinde 80 derlenmiş anahtar ve 160 değer WARP referansıyla eşleşti. Ham compute SODB anahtarları farklı kaldı. Gerçek oyunlarda gerekli verinin ilk açılıştan önce erişilebilirliği ve kare süresine etkisi bilinmiyor.

[Birleşik grafik ayarları](ASAMA-18.md) deneyinde 4.800 aday, kapsam içindeki 128 sentetik isteğin tamamıyla birebir eşleşti. Kapsam dışı bırakılan 64 istekten hiçbiri tam eşleşmedi. Buna rağmen hepsinin derlenmiş anahtarı dosyada bulunuyordu. Anahtar sayısını çalışma zamanı isabeti olarak kullanmıyoruz.

[Önceden bilinmeyen ilk grafik durumları](ASAMA-17.md) deneyinde sekiz hazırlık yöntemini on sentetik rotada karşılaştırdık. 960 aday, 320 isteğin 224’ünü tam tanımlarıyla karşıladı. Bu iki çalışmada oyun içi kare süresi ölçülmedi.

[Yerel derleme ile Windows kaydını ayıran üçlü deney](ASAMA-16.md) için 384 grafik durumu üç AMD hedefinde derlendi. İki kayıt seçimi ve iki farklı kesintiden kurtarma sınandı. Bu sayfadaki CI verilerinden fiziksel karttaki süre kazancı veya oyun içi etki çıkarılamaz.

[Oyun kaydı olmadan shader eşleştirme ve ilk çağrı karşılaştırması](ASAMA-15.md) raporu, arayüzlerden hangi grafik durumlarını seçebildiğimizi ve RX 9070 XT için dördüncü kitin Windows kontrollerini içeriyor. Gerçek oyunlarda kare süresine etkisi bilinmiyor.

[Otomatik önbellek keşfi, kayıt kurtarma ve aynı bütçeyle grafik durumu seçimi](ASAMA-13.md) raporu M, N ve RX 9070 XT için üçüncü kitin Windows denetimlerini içeriyor. Doğru içeriği farklı shader’lardan ayırdık. WARP, fiziksel AMD sürücüsünün dosyayı kendiliğinden kullanıp kullanmadığını göstermiyor.

[Windows kaydı, aynı adlı uygulamalar ve derleyici kimliği](ASAMA-10.md) raporu J–K sonuçlarını içeriyor. Geçici kaydı başka süreçten okuyabildik. Aynı kurucu adı altında aynı uygulama adının ikinci kayıtta çakıştığını gördük. WARP üzerinde otomatik önbellek kullanımı doğrulanamadı.

[Eksik önbellek ve görülmemiş shader eşleri](ASAMA-6.md) raporu F–I deneylerini ve sentetik rotalarda tam kapsama ulaşmanın maliyetini açıklıyor. Oyun içi takılma etkisi bilinmiyor.

[Dördüncü ve beşinci deneylerin raporu](ASAMA-4.md) sentetik v28 önbelleğindeki grafik durumlarını, imzasız shader’lardan kök imzası üretimini ve üç AMD hedefinin sonuçlarını kapsıyor. Gerçek oyun performansı bilinmiyor.

[Üçüncü aşama raporu](ASAMA-3.md) aynı shader’lar için 128 farklı grafik durumunu ve önbellek kullanımının neden henüz doğrulanamadığını inceliyor.

[İkinci aşama raporu](ASAMA-2.md) özgün SCSKiller kayıt okuyucusunu, S tipi akışları ve 128 yeni PSO’yu kapsıyor. Aşağıdaki ölçümler birinci aşamaya ait.

**Evet.** Kendi yazdığımız SODB’leri fiziksel GPU olmadan AMD PSDB’lerine derledik. Aynı 50 compute ve 20 grafik PSO’sunun tamamı RDNA 4, RDNA 3 ve RDNA 2 hedeflerinde kabul edildi. Her hedefte 70 ayrı PSDB anahtarını doğruladık. Bu sayı oyun içi önbellek isabeti göstermez.

**15 Aralık 2026** · [Başarılı Windows CI çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49622161986) · [Test edilen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/06ebf45b5bb99cf36375912fc18a12949cafad23/asd) · [Komutlar, çıktılar, süreler ve SHA-256 değerleri](kanit/ci-49622161986.txt)

## Karar

İkinci aşamaya sınırlı bir araştırma olarak geçmeyi öneriyorum. Öncelik, hazır bir D3D12 yeniden oynatıcısının ürettiği çağrıları yakalamak. Sentetik G/C kayıtlarıyla yaptığımız denemede, bu yolla özel SODB yazıcısına ihtiyaç kalmadı. SCSKiller uygulamasının kendisini çalıştırmadık. Uygulamanın kendi cihaz seçimi, filtreleri ve diğer kayıt türleri için sonuç bilinmiyor. API dönüştürücüsünü karşılaştırma aracı olarak koruyalım.

- WARP cihazı tek başına iki ek PSO üretti. Aynı koşullarda ölçülen bu iki anahtarı karşılaştırmadan çıkardığımızda üç AMD hedefinde de geriye API yoluyla aynı 70 anahtar kaldı. Veritabanından kayıt silmedik.
- Yakalamada uygulama kimliği boş kaldı. `set-identity` ile düzeltilen kopyaları ayrıca derledik. Geçerli görünen fakat farklı bir kimlik de derlenebildi.
- Bozuk DXIL ve eksik kök imzasında derleyici sıfır çıkış koduyla boş PSDB oluşturdu. Kabul için derleyici sayacı, hata sayısı ve veritabanı içeriği birlikte denetlenmeli.

## A0 · Ortam, araçlar ve lisanslar

GitHub Actions `windows-2025` · `windows-2025-vs2026` 20261207.335.1 · Microsoft Windows Server 2025 Datacenter 10.0.26100 · AMD EPYC 9V74 · MSVC 19.52.37029 x64 · Python 3.12.10. `Win32_VideoController` sorgusu Microsoft Hyper-V Video döndürdü. `list --adapters` iki Microsoft Basic Render Driver kaydı gösterdi. İkisinde de yerel derleyici bulunamadı ve ABI desteği bildirilmedi. WARP kontrolü `1414:008C` yazılım bağdaştırıcısını kullandı. AMD derleyicisi başka bir işlemde, verilen DLL ve hedef aileyle çalıştı. Bir AMD cihazına bağlanmadı.

[İlk envanter çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49620523710) yalnızca sabit sürümleri indirdi ve SHA-256 hesapladı. Bu çalışmada indirilen kod çalıştırılmadı. Sonraki çalışmalarda [packages.py](packages.py) paketleri açmadan önce sabit özetleri karşılaştırdı. İlk özetlerin kaynağı NuGet üzerinden HTTPS ile alınan içerik. Üreticiden bağımsız ikinci bir özet doğrulaması yapılmadı.

| Resmî paket | Sürüm | İndirilen .nupkg SHA-256 |
|---|---|---|
| [Microsoft.Direct3D.D3D12](https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.621.0) | 1.621.0 | `560fb6b1904812529fb505a71840674ec1f34bbe48fba47729170370cdaf0141` |
| [AMD.ASDCompilerPlugin](https://www.nuget.org/packages/AMD.ASDCompilerPlugin/32.0.32029.2010) | 32.0.32029.2010 | `bbfd286a8da8e0dc7324224576c755ce4403d2697e8231f2222d6a99d7be71f9` |
| [AMD.ASDCompilerPlugin](https://www.nuget.org/packages/AMD.ASDCompilerPlugin/32.0.21045.29003) | 32.0.21045.29003 | `56629e3761625becc273702494bb52f82182ea5483b969c2d3a840edee668206` |

[GPUOpen](https://gpuopen.com/advanced-shader-delivery-compiler/) iki ayrı NuGet paketini Adrenalin 26.11.2 için listeliyor. SDK sürümü, örnek rehberdeki 1.619.5 alt sınırını karşılıyor. 1.621.0 ile `ID3D12StateObjectDatabase1` üzerinden kayıtları sayıp tek tek okuyabildik. DXC ve FXC, runner’da önceden kurulu Windows SDK 10.0.26100.0 içinden geldi. İndirilen üç dosyanın tam URL’leri, paket içindeki x64 araçları, lisans dosyaları ve kurulu shader derleyicilerinin özetleri [CI metninde](kanit/ci-49622161986.txt) bulunuyor.

- [Microsoft DirectX koşulları](https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.621.0/License) ikili bileşenler için Windows’ta kuruluma ve kullanıma izin veriyor. Dağıtım hakkı belirlenen bileşenler ve koşullarla sınırlı. Başlıkların `LICENSE-CODE.txt` dosyası MIT lisanslı.
- [AMD yeni paket lisansı](https://www.nuget.org/packages/AMD.ASDCompilerPlugin/32.0.32029.2010/License) ve [diğer paket lisansı](https://www.nuget.org/packages/AMD.ASDCompilerPlugin/32.0.21045.29003/License) aynı özete sahip. Bölüm 2–3, nesne kodu kullanımını AMD işlemcili sistem veya bileşenlerle ilişkilendiriyor. Değiştirme, tersine mühendislik, yeniden dağıtma ve ikiliyi serbest yazılım koşullarına tabi kılma kısıtları var. GPUOpen fiziksel GPU olmadan x64 Windows üzerinde derlemeyi belgeliyor. Bu çalışma yalnızca AMD hedefleri için geçici CI dizini kullandı. Kurucuyla dağıtım hakkı varsayılmadı.
- [NOTICE](NOTICE) SCSKiller 1.4.10 kaynak bildirimini ve GPL-3.0-or-later lisansını kaydediyor. Prototip, kayıt biçimi esas alınarak bağımsız yazıldı. CI, SCSKiller’ı veya bir oyun dosyasını indirmiyor.

### Aileler ve ABI

`SOC` aşağıda `D3D12StateObjectCompiler.exe` aracının kısaltmasıdır. Derleme komutlarında ABI değerleri ondalık metin olarak geçirildi. Bu değerler 2⁵³’ü aşıyor. Kayan noktalı dönüşüm basamak kaybettirebilir.

```powershell
Get-CimInstance Win32_OperatingSystem
Get-CimInstance Win32_Processor
Get-CimInstance Win32_VideoController
python -u "$env:GITHUB_WORKSPACE\asd\packages.py"
D3D12StateObjectCompiler.exe list --adapters
D3D12StateObjectCompiler.exe list --plugin <sürüme-ait-amdxc_compiler.dll>
```

| Denenen hedef | Eklentinin verdiği aile | ABI | Eklenti |
|---|---|---|---|
| RDNA 4 · RX 9070 XT | `AMD_NAVI48:gfx1201` | `9007201353795546` | 32.0.32029.2010 |
| RDNA 3 · RX 7900 XTX | `AMD_NAVI31:gfx1100` | `9007201353795546` | 32.0.32029.2010 |
| RDNA 2 · RX 6900 XT | `AMD_NAVI21:gfx1030` | `9007200633975115` | 32.0.21045.29003 |

[AMD mimari eşlemesi](https://rocm.docs.amd.com/projects/install-on-windows/en/latest/reference/system-requirements.html) yalnızca hedefi adlandırmak için kullanıldı. Eklentiler sırasıyla 16 ve 8 aile bildirdi. Tüm adlar ve her birinin ABI değeri komut kaydında. Her kuşaktan tek temsilciyi derledik.

## A1–A4 · Ölçüm tablosu

Her AMD sütunundaki ilk sayı PSDB boyutunu bayt cinsinden, ikinci sayı derleyici işleminin süresini saniye cinsinden gösteriyor. Her komut için tek çalışmanın duvar saati süresi kaydedildi. Shader derleme, SODB yazma, paket indirme ve geri okuma bu sürelerin dışında. Çalışma daha büyük veri kümeleri için süre tahmini vermiyor.

| Deney | SODB (bayt) | Kabul / ret¹ | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|---:|
| A1 · API compute | 634880 | 50 / 0 | 258048 · 0,1319 | 258048 · 0,1150 | 258048 · 0,1280 |
| A2 · API grafik | 593920 | 20 / 0 | 217088 · 0,1068 | 217088 · 0,1117 | 245760 · 0,1350 |
| A3 · Yalnız cihaz | 430080 | 2 / 0 | 65536 · 0,0593 | 65536 · 0,0615 | 65536 · 0,0593 |
| A3 · WARP | 815104 | 72 / 0 | 434176 · 0,1616 | 434176 · 0,1743 | 446464 · 0,1722 |
| A3 · Kimlikli kopya | 815104 | 72 / 0 | 434176 · 0,1571 | 434176 · 0,1694 | 438272 · 0,1678 |
| A4 · G/C → API | 806912 | 70 / 0 | 421888 · 0,1576 | 421888 · 0,1586 | 421888 · 0,1651 |
| A4 · G/C → WARP | 815104 | 72 / 0 | 434176 · 0,1650 | 434176 · 0,1628 | 446464 · 0,1741 |
| A4 · SM 5.0 | 430080 | 2 / 0 | 65536 · 0,0620 | 65536 · 0,0650 | 61440 · 0,0692 |

¹ Her satırda kabul ve ret sayıları **hedef başına** aynı. Tüm bu derlemelerde çıkış kodu 0. Aynı veri farklı yollarla tekrar derlendiği için satırlar toplanmamalı. Ana deney 70 benzersiz PSO içeriyor.

### Ortak komutlar ve doğrulama

[İş akışı](../.github/workflows/asd.yml) yalnız `arastirma/asd` dalına kod veya iş akışı değişikliği gönderildiğinde çalışır. İzin `contents: read`. [build.cmd](build.cmd) MSVC ortamını açar. [experiment.py](experiment.py) aşağıdaki şablonları çalıştırır. Değişkenlerin gerçek değerleri ve her komutun çıkışı metin kaydında. CI’a derlenmiş dosya veya veritabanı yükleyen adım yok.

```text
python -u asd/shaders.py
call asd\build.cmd
cl /EHsc /W4 /std:c++20 /utf-8 /O2 /DLAB_SDK=621 /I"1.621.0\build\native\include" <asd\lab.cpp> /Fe:lab.exe
python -u asd/experiment.py

lab.exe write <compute|graphics|gc|sm5|corrupt|missing> <in.sodb>
SOC checkpoint-db <in.sodb>
SOC get-identity <in.sodb>
SOC set-identity --exe-filename lab.exe --name LemmylevniASD --app-version 1.0.0.0 --engine Lab --engine-version 1.0.0.0 <in.sodb>
SOC get-identity <in.sodb>
lab.exe inspect <geçici-kopya.sodb>
SOC compile --plugin <amdxc_compiler.dll> --adapter-family <aile> --abi <ABI> <in.sodb> <out.psdb>
```

[lab.cpp](lab.cpp) `D3D12GetInterface` ve SDK başlığındaki `CLSID_D3D12StateObjectFactory` ile veritabanını açar. Doğrudan yazma yolunda cihaz oluşturulmadan `SetApplicationDesc` ve `StorePipelineStateDesc` çağrılır. CLI ile aynı sabit kimlik yazılıp tekrar okunur. Uygulama ve motor sürümleri 1.0.0.0, App ID sıfır GUID’dir.

WARP doğrulamasında her kayıt `EnumeratePipelineStates` ve `FindPipelineStateDesc1` ile dosyadan okunur. `ID3D12Device2::CreatePipelineState` bu tanımı kullanır. WARP’ın üretilmiş AMD makine kodunu yürütmesi denenmedi. AMD’nin kendi derleme sonucunu CLI’daki `Create PSO` sayacı ve PSDB’nin içeriği üzerinden kontrol ettik.

Olumlu ana testlerde beklenen PSO sayısı, sıfır ret, sıfır çıkış kodu, `keys` sayısı, dolu `vals` ile ilişkilendirilmiş farklı anahtar sayısı ve SQLite `quick_check` birlikte denetlendi. [compare.py](compare.py) anahtar kümelerini ve shader içeriğinin SHA-256 değerlerini karşılaştırdı. SQLite tablo adları bu SDK sürümüne özgü gözlemler. İleride şema değişirse kontrol de güncellenmeli.

### A1 · Compute

[shaders.py](shaders.py) 50 farklı `cs_6_0` programı üretti. Her birinde `UAV(u0)` ve 64 iş parçacıklı grup var. DXIL parçalarının benzersizliği ve `RTS0` kök imzası kontrol edildi.

```text
dxc.exe /nologo /T cs_6_0 /E main /Fo shaders\cs6_0.bin shaders\cs6_0.hlsl
dxc.exe /dumpbin /extractrootsignature /Fo shaders\cs6.rs shaders\cs6_0.bin
lab.exe write compute compute.sodb
```

SODB’ye **50/50** yazıldı, ret 0, süre 0,0544 s. WARP geri okumasında **50/50** yeniden oluşturuldu. Her AMD hedefinde 50 anahtar ve 0 ret doğrulandı.

### A2 · Grafik

```text
dxc.exe /nologo /T vs_6_0 /E main /Fo shaders\vs6_0.bin shaders\vs6_0.hlsl
dxc.exe /nologo /T ps_6_0 /E main /Fo shaders\ps6_0.bin shaders\ps6_0.hlsl
lab.exe write graphics graphics.sodb
```

[cases.h](cases.h) içindeki 20 ayrı VS/PS çifti, POSITION ve POSITION+COLOR girişlerini, üçgen/çizgi/nokta topolojilerini, RGBA8 UNORM ve RGBA16 FLOAT hedeflerini, 1× ve 4× örneklemeyi, kapalı/alfa/toplamsal karıştırmayı kullandı. Her iki aşamada 20 farklı program doğrulandı. SODB’ye **20/20** yazıldı, ret 0, süre 0,0400 s. WARP **20/20**, AMD her hedefte **20/20** başarılı.

### A3 · WARP ve d3dconfig ile yakalama

```text
d3dconfig.exe apps
d3dconfig.exe apps --add lab.exe
d3dconfig.exe device pso-db-path=<mutlak-yol.sodb>
d3dconfig.exe device enable-pso-db=true
lab.exe empty                         # birinci oturum
lab.exe capture                       # ayrı ikinci oturum
lab.exe capture-gc                    # A4 için ayrı üçüncü oturum
d3dconfig.exe device enable-pso-db=false
d3dconfig.exe --reset                 # geçici CI profilinde stdin ile y
d3dconfig.exe apps
SOC checkpoint-db <mutlak-yol.sodb>
SOC get-identity <mutlak-yol.sodb>
```

Her oturum ayrı bir çıktı dosyasıyla kuruldu ve `finally` içinde temizlendi. İşlem öncesi ve sonrasında `<no apps>` doğrulandı. Üç temizliğin de çıktısı `Settings have been reset`. D3DSCR kaydı yapılmadı.

| Kontrol | API ile doğrudan | WARP yakalama | G/C üzerinden WARP |
|---|---:|---:|---:|
| Laboratuvarın istediği PSO | 70 | 70 | 70 |
| SODB’deki PSO | 50 + 20 | 72 | 72 |
| WARP’ta dosyadan yeniden oluşturulan | 70 | 72 | 72 |
| Boş cihaz kontrolüyle ortak PSO | 0 | 2 | 2 |
| API ile ortak shader içeriği | 90 | 90 | 90 |
| API ile ortak ham SODB PSO anahtarı | 70 | 0 | 0 |
| API ile ortak AMD PSDB anahtarı, hedef başına | 70 | 70 | 70 |
| İlk kimlik | LemmylevniASD | Boş | Boş |

`capture` komutu 70 PSO’yu 0,0968 s içinde oluşturdu. Boş cihaz deneyinin iki PSO’su ve iki shader’ı her iki yakalamada da bulundu. Geriye 50 compute, 20 VS ve 20 PS programıyla eşleşen 90 shader kaldı. Her hedefte `capture − empty = compute ∪ graphics` eşitliği PSDB anahtar kümelerinde sağlandı. **SODB anahtarlarının neden ayrıştığı bilinmiyor.** Bu örnekte yalnızca o anahtarlara bakmak yanlış sonuca götürürdü. Eşit PSDB anahtarları, tüm dosyanın aynı baytlara sahip olduğunu veya oyunda kullanılacağını kanıtlamaz.

Ham yakalama için `get-identity`, `Failed to retrieve application desc.` yazdı. API `0x887A0002` döndürdü. Kimliksiz dosya derlendi, PSDB kimlik alanları boş kaldı. `normalized.sodb` kopyasında `set-identity` sonrasında üç PSDB’de de `lab.exe / LemmylevniASD / Lab` okundu ve anahtar kümeleri değişmedi.

**Dönüştürücüden kurtulabilir miyiz?** WARP’ta doğru D3D12 çağrılarını zaten yapabilen bir yeniden oynatıcıyla bu dar örnekte evet. Bu yöntem kayıtların gerçek shader ve kök imzası baytlarına çözülmesi işini ortadan kaldırmıyor. Gerçek SCSKiller’ın WARP üzerinde aynı çağrıları yapıp yapmadığı bilinmiyor.

### A4 · G/C biçiminden SODB’ye dönüşüm

Kaynak incelemesi [SCSKiller 70aa79d](https://github.com/BlueHeisenberg/SCSKiller/tree/70aa79d9222f8a2c659872a5df1ff519d2ae9674) üzerinde yapıldı.

- [proxy.cpp](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/proxy.cpp#L1222-L1256) içindeki `build()`, G için `io_gfx`, C için `io_cs`, diğer akış kayıtları için `read_stream` kullanıyor. D3D12 çağrıları bu tanımlardan yapılıyor.
- [PsoDb.cs](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/src/SCSKiller.Core/Planning/PsoDb.cs#L290-L315) uzunluk kontrollerini tanımlıyor. [records.h](records.h) içinde 1 bayt etiket, 4 bayt little-endian uzunluk ve gövde üretildi. B kayıtları SHA-1 ve sentetik baytları taşır. C gövdesi 48 bayt, testteki G gövdeleri 652 veya 685 bayt. SHA-1, biçimdeki referansları çözmek için kullanıldı.
- [PlanFile](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/src/SCSKiller.Core/Planning/Planner.cs#L1002-L1021) shader baytı yerine özet taşır. Kök imzaları planda bulunabilir. [Materialize](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/src/SCSKiller.Core/Planning/Planner.cs#L536-L554) gereken baytları çözüp `work/scskiller_gen.db` veya bellek yoluna verir. Gerçek bağlanma noktası bu çözümlemeden sonradır.

```text
lab.exe write gc gc.sodb
lab.exe inspect gc-read.sodb
lab.exe capture-gc
fxc.exe /nologo /T cs_5_0 /E main /Fo shaders\cs5_0.bin shaders\cs5_0.hlsl
lab.exe write sm5 sm5.sodb
```

Her sentetik kaydı bellekte yeniden kodlayıp özgün baytlarıyla karşılaştırdık. `G/C → API` yolunda 70/70 kayıt yazıldı (0,0628 s), 70/70 dosyadan WARP’ta oluşturuldu, her ailede 70/70 derlendi. Bu yolun 70 SODB anahtarı da doğrudan API deneyiyle eşleşti. `capture-gc` 70/70 çağrıyı 0,1018 s içinde yaptı. Doğrudan WARP yakalaması ile G/C yakalamasının SODB dosyaları bu çalışmada aynı SHA-256 değerini verdi.

SM 5.0 için FXC ile bir compute ve bir VS/PS çifti derlendi. `SHEX/SHDR` program bölümü ve gömülü kök imzası doğrulandı. İki DXBC PSO’su SODB’ye girdi (0,0325 s), ikisi WARP’ta oluşturuldu, her hedefte ikisi de derlendi. Bu kontrol SM 6.x kapsayıcısının da `DXBC` ile başlayabilmesini dikkate alır.

Prototip yalnız kendi ürettiği ham B/G/C alt kümesini işler. `plan.bin` okuyucusu, P kayıtlarındaki değişiklikler, stream output ek alanları, S tipi kayıtlar ve ışın izleme kapsam dışı. Gerçek arşiv, Oodle, şifre çözme veya SCSKiller hizmeti kullanılmadı.

## A5 · Hatalı veri ve kimlik denemeleri

Dört deney de RDNA 4 hedefinde çalıştı. İlk iki dosyanın boyutu 430080’er bayt. Diğer iki deneyde ilk aşamanın 50 kayıtlı `compute.sodb` dosyası kullanıldı.

```text
lab.exe write corrupt corrupt.sodb
lab.exe write missing missing.sodb
SOC compile --plugin <yeni> --adapter-family AMD_NAVI48:gfx1201 --abi 9007201353795546 <corrupt|missing>.sodb <çıktı>.psdb
SOC compile --plugin <yeni> --adapter-family AMD_NAVI48:gfx1201 --abi 9007201353795546 --exe-filename Other.exe --name OtherApp --engine OtherEngine --app-version 9.0.0.0 --engine-version 9.0.0.0 compute.sodb conflicting-id-RDNA4.psdb
SOC get-identity compute.sodb
SOC compile --plugin <yeni> --adapter-family AMD_NAVI48:gfx1201 --abi 1 compute.sodb invalid-abi-RDNA4.psdb
```

| Girdi | Kayıt ve WARP | AMD derleyicisi | PSDB ve süre |
|---|---|---|---|
| Bozuk DXIL, 312 bayt ofsetindeki bitcode imzasında 0x42 → 0x58 | Store 1/1, WARP 0/1, `0x80070057` | `CreatePipelineState Failed: 4330`, `Create PSO: 0 (1 failed)`, çıkış 0 | 53248 bayt, 0 anahtar, 0,0447 s |
| Gömülü ve harici kök imzası yok | Store 1/1, WARP 0/1, `0x80070057` | `CreatePipelineState Failed: 4330`, `Create PSO: 0 (1 failed)`, çıkış 0 | 53248 bayt, 0 anahtar, 0,0443 s |
| Komut satırı ve kaynak kimliği farklı | SODB yeniden okunduğunda LemmylevniASD | 50 kabul, 0 ret, çıkış 0 | 258048 bayt, 50 anahtar, Other.exe / OtherApp / OtherEngine, 0,1155 s |
| Desteklenmeyen ABI 1 | Kaynak aynı | `The specified ABI version is not supported by the adapter family.` Çıkış 2289696770 (`0x887A0002`) | Dosya oluşmadı, 0,0296 s |

İki bozuk girdide de `4330`, grubun `C0` adının onaltılık gösterimiyle uyumlu. Ayrı bir HRESULT olarak yorumlamadık. DXIL bozulurken sağlama toplamı yeniden hesaplanmadı. Hangi doğrulamanın reddi tetiklediği bilinmiyor. Kimlik deneyi yalnız derleyicinin komut satırındaki değerleri seçtiğini gösteriyor. Oyundaki kimlik eşlemesi ölçülmedi.

## Çalışma geçmişi ve kapsam

| Kod | CI çalışması | Sonuç |
|---|---|---|
| `e014ff45` | [49620523710](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49620523710) | Paket envanteri ve SHA-256 |
| `ac1ebc63` | [49620813642](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49620813642) | Sabit paketler, aileler, DXC ve FXC |
| `6db81af1` | [49621091095](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49621091095) | AMD derlemesi başarılı. `READ_ONLY` ile açmada `CreateStateObjectDatabaseFromFile hr=0x80070057`. İlk reset onay bekledi ve o geçici işte uygulama listeden kalkmadı. |
| `737623fa` | [49621427058](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49621427058) | Geri okuma geçici kopyada `FLAG_NONE` ile geçti. Reset onayı ve boş uygulama listesi doğrulandı. |
| `9584d36e` | [49621804044](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49621804044) | Boş cihaz, G/C yakalaması ve derlenmiş anahtarlar karşılaştırıldı. |
| `06ebf45b` | [49622161986](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49622161986) | Son doğrulama geçti. `REQUIRED FAILURES []`. Tablolar bu çalışmadan alındı. |

MSVC `C4324` hizalama uyarısı verdi. D3D12 akış elemanları işaretçi sınırına hizalandı. Bu uyarıyla birlikte derleme ve geri okuma geçti. `READ_ONLY` açma hatasının kesin nedeni bilinmiyor. Geri okuma için ayrı kopya açıldığından özgün derleme girdisi korunuyor.

Tek yeni dal `arastirma/asd`, taban `ana@5ada15d8`. Kod ve ölçümler `asd/` altında. Tek dış dosya [.github/workflows/asd.yml](../.github/workflows/asd.yml). 2.1.9, diğer dallar, sürümler ve etiketler değiştirilmedi. Kurucuya, kullanıcı bilgisayarına veya oyunlara işlem uygulanmadı.

## Açık sorular ve ikinci aşama

1. Gerçek yeniden oynatıcı, fiziksel adaptör beklemeden gerekli çağrıları yapabiliyor mu? Önce sentetik verilerle daha geniş G/C ve stream çeşitlerini `arastirma/asd` içinde doğrulayalım. Yakalama açıldığında ek cihaz kayıtları ve kimlik ayrıca denetlensin.
2. Temsilî bir oyunda aynı kimlik ve sürücü altında kayıt kullanılabiliyor mu? Bilinmiyor. Sonraki, ayrıca onaylanacak gerçek donanım aşamasında aynı rotayı tekrar etme testi, kimlik ve kayıt zincirini sınamalı.
3. Oyun dosyalarından sentezlenen listenin kapsamı ve kare sürelerine etkisi ne? Bilinmiyor. Böyle bir listenin isabet oranı kapsam göstergesidir. Ürün kararı için aynı koşullarda soğuk önbellekle kare süresi dağılımı ve takılma sayısı ölçülmeli. Önceden sabit bir isabet eşiği konmadı.

**Fiziksel GPU’da çalıştırma, gerçek oyun, Lemmylevni uyumluluğu, D3DSCR kaydı, D3D12CacheListener, isabet oranı, FPS ve takılma etkisi denenmedi. Sonuçları bilinmiyor.**

### Teknik kaynaklar

- [Microsoft ASD rehberi](https://github.com/microsoft/DirectX-Graphics-Samples/tree/master/Samples/Desktop/D3D12AdvancedShaderDelivery)
- [State Object Database](https://microsoft.github.io/DirectX-Specs/d3d/StateObjectDatabase.html) · [Application Identity](https://microsoft.github.io/DirectX-Specs/d3d/D3D12ApplicationIdentity.html) · [Shader Cache Registration API](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html)
- [SDK 1.621.0 sürüm notları](https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.621.0) · [AMD GPUOpen derleyici sürümleri](https://gpuopen.com/advanced-shader-delivery-compiler/)
