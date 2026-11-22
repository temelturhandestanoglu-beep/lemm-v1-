# Lemmylevni 2.2.0 — kurulum ve kullanım

Bu ZIP tam kurulum paketidir. Ürün sürümü 2.2.0, derleme etiketi candidate.4'dir. Mevcut özel OptiScaler, Mochizuki NR, ANR, XeFG/MFG, F5 ve x86 köprüleri birlikte paketlenir. Gerçek Windows/RX 9070 XT oyun kabulü henüz tamamlanmadığı için kararlı sürüm etiketi taşımaz.

## Kurulum

1. Oyunu ve onun yardımcı OptiScaler işlemlerini kapat.
2. ZIP'in tamamını bir klasöre çıkar. DLL'leri tek tek eski kurulumun üzerine kopyalama; yeni ANR program dosyaları da gerekir.
3. KUR.bat dosyasını aç ve oyunun asıl EXE dosyasını seç. Önceki kurulum varsa aynı hedefi kullan.
4. Oyunda mevcut menü kısayolunu kullan. Yeni kurulumdaki varsayılan OptiScaler kısayolu Insert'tür; kayıtlı kullanıcı tercihi korunur.
5. Menü başlığında **Lemmylevni 2.2.0 candidate.4** görünmelidir. NR, F5 ve kare üretimi ayarlarını oyun içinden seçebilirsin.

Önceki kurulumdan yükseltme mevcut OptiScaler.ini, NR/ANR ayarlarını, kullanıcı modellerini ve Daniel'e ait dosyaları korur. Fast/Interleaved, çözünürlük, kalite veya model tercihin sıfırlanmaz.

32 bit oyunda D3D9/DXGI/OpenGL proxy dosyası oyun köküne yerleşir. 64 bit host, çekirdek ve NR dosyaları OptiScaler64 klasörüne kurulur. 64 bit oyunda çekirdek, kurucunun belirlediği proxy adıyla oyun klasörüne yerleşir.

## Onarım, geri alma ve kaldırma

- Eksik çalışma dosyalarını onarmak için aynı paketteki KUR.bat dosyasını aynı EXE ile yeniden çalıştır.
- Son kurulum/yükseltme işlemini geri almak için oyun kapalıyken GERI-AL.bat kullan.
- Modu kaldırmak için KALDIR.bat kullan. Kurucu ilk kurulumdan önceki dosyaları geri yükler; sonradan eklediğin Daniel/model dosyaları ve güncel NR/ANR/OptiScaler/MFG ayarları yerinde kalır.
- TANI.bat ve oyun içindeki Türkçe tanılama alanı sorun kaydı içindir.

Kurucu dosya bütünlüğünü hedef oyuna yazmadan denetler. “Dosya kimliği uyuşmuyor” hatasında paketin bir bölümü eksik, değiştirilmiş veya başka sürümden alınmış olabilir; ZIP'in tamamını yeniden aç.

## Bu turdaki derinlik ve FG düzeltmeleri

FG/NR kapalıyken kullanılmayan derinlik işi durur. Derinlik aynı oturumda tekrar açılınca taze veriyle yeniden başlar; yön öğrenildikten sonra gereksiz istatistik işi tekrarlanmaz. Daniel başarıyla kapandıktan sonra boş karelerde aynı kapatma çağrıları yinelenmez. FSR özel zamanlama kapatılınca daha önce uygulanmış özel değerlerin yerine SDK varsayılanları geri gelir; kayıtlı tercihin silinmez.

Bu değişiklikler için kaliteyi düşürmen veya derinliği genel olarak kapatman gerekmez. Gerçek FPS kazancı ölçülmedi. Önceki sürümde yaşanan bütün yavaşlamalar giderildi sonucu çıkarılamaz.

| Ayar | Kapsam |
| --- | --- |
| `[DxgiX86] Depth` | x86 oyun köprüsünün derinlik girişi |
| `[DlssNr] SceneDepth` | Yerel D3D11/D3D12 sahne derinliği |
| `[OptiFG] MakeDepthCopy` | Ayrı FG derinlik kopyası; bu turun istatistik işiyle aynı ayar değildir |
| `[NvngxFG] MakeDepthCopy` | NGX FG yolunun ayrı kopya tercihi |
| `[OptiFG] EnableDepthScale` | Ayrı derinlik ölçekleme tercihi |

Aynı isimde görünen seçenekler farklı yolları etkileyebilir. Eski `MochizukiUseDepth` anahtarı bu sürümün etkin performans ayarı değildir. Ayrıntılı kapsam `2.2-YENILIKLER.md` ve `OLCUM.md` içindedir.

## Önceki candidate.3 hata düzeltmeleri

- Deneysel Vulkan XeFG yolunda bekleyen GPU kopyalarının ve SDK'nın kullandığı kaynaklar erken bırakılmaz. Aynı ortak hareket/derinlik dokularının önceki sunum bitmeden yeniden yazılması engellenir.
- Yerel ANR Vulkan yolunda reddedilen açma, çarpan veya Reflex ayarıyla kare üretimine devam edilmez. Başarısız kapatma, native sunum öncesinde güvenle yeniden denenir; durum doğrulanamazsa sunum başarı gibi gösterilmez.
- XeLL kapanışı başarısızsa bağlam ve D3D12 cihazı korunur. Bu bekleyen bağlam aktif uyku/işaretleyici çağrılarında kullanılmaz; başarıyla kapanmadan ikinci bağlam açılmaz.

Bu kontroller gerçek oyun/FPS ölçümü değildir. Hata devam ederken bazı deneysel işleme yolları korunma amacıyla devre dışı kalabilir; ayrıntılar `KNOWN-LIMITATIONS.md` ve `FG-UYUMLULUK.md` içindedir.

## 2.2 yenilikleri

- Mochizuki NR kapalı kaldığında güvenli GPU tamamlanmasına bağlı bellek bırakma. Varsayılan açık; sıcak oturumu korumak için `[DlssNr] ReleaseOnIdle=false` kullanılabilir.
- XeSS D3D12 bağlamı kapanış hatalarında korunur. Aynı Execute çağrısının sağladığı uygun Unreal depth/velocity girdisinde hareket bayrağı ve NDC ölçeği birlikte düzeltilir.
- Yeni Türkçe **Durum** sekmesi seçilen ayarları, güncel çalışma gözlemini ve bekleme/ret nedenlerini ayrı gösterir. İstenen veya SDK tarafından kabul edilen çarpan, ölçülen ekran çarpanı olarak sunulmaz.
- 2.1 Present beklememe düzeltmeleri ve mevcut kullanıcı tercihleri korunur.

Ayrıntı `2.2-YENILIKLER.md` dosyasındadır. Otomatik Unreal scene-depth yakalama eklenmedi. VRAM tasarrufu ve FPS kazancı ölçülmedi.

NR oturumu GPU tamamlanması doğrulanamadığı için karantinaya alınırsa tekrar açmak için oyunu yeniden başlat. Bu durum başarılı bellek bırakmadan farklıdır; kaynaklar korunur ve aynı arka uçta yeni NR oturumu oluşturulmaz.

## Paketteki bileşenler

- ANR FG B20: 30 çalışma dosyası ve iki upstream bildirim dosyası birlikte gelir. FP16 scRGB HDR programları dahildir. B18'den kalan sağlayıcı tek başına kullanılmaz.
- MFG Unlocker 1.7.1: mevcut DLL'in zaten resmi güncel dosyayla aynı olduğu doğrulandı. Eski 1.7.0 sürüm etiketi düzeltildi. Lisans ve NOTICE dosyaları korunur.
- Intel XeSS dağıtımı 3.0.2: XeFG 1.3.1.78 ve XeLL 1.3.2.10 dosyaları resmi kaynakla aynı; doğrulanan dosyalar korunur.
- Mochizuki: resmi GitLab 0.0.9 kaynaklarından yerel arayüze uyumlu değişiklikler alınır. Özel NR runtime, yerel güvenlik/kalite düzeltmeleri ve mevcut model aileleri korunur. Bu bileşen, stok 0.0.9 ASI dosyasının yeniden adlandırılmış hali değildir.
- Mochizuki model keşfi: mevcut dlssnr-small.bin / dlssnr.bin dosyaları önceliklidir. Bu dosyalar yoksa aynı doğrulanmış modellerin CC_SMALL_FP8.bin / CC_SILVER_AARDWOLD.bin adları tanınır. İsim değişikliği hash/boyut kontrolünü kaldırmaz; farklı model ailesi kabul edilmez.
- OptiScaler: özelleştirilmiş 10.0 geliştirme tabanı korunur; eski Streamline seçenek yapısının sınırı aşarak okunması, farklı plugin sürümlerinden fonksiyon eşleştirilmesi, COM komut kuyruğu seçimi ve Mass Effect özellik düzeyi uyumluluğu düzeltilir.
- Beklememe isteyen Present/Present1 çağrıları, isteğe bağlı dış kilit ayarı kapalı olsa da iç FG kilidinde beklemez. Kabul edilmeyen kare zamanlama/kılavuz verisini tüketmez.
- DX11/DX12 NGX kaynak bırakmada ve D3D12 Daniel kapanışında FG temizliği reddedilirse kaynak bağlamı silinmez. Daniel'in tekrar kapanışı, yanlış cihazı ve yeni kaynak bağlamı ayrı doğrulanır.

Mevcut XeFG çıktısı ve Streamline → XeFG yolu korunur. MFG Unlocker'ın yeni Plugin API üzerinden çalışan deneysel “DLSSG sağlayıcısı olarak XeMFG” yolu bu özel çekirdeğe bütünüyle taşınmış değildir; DLL'in güncel olması bu ek yolu kendiliğinden uygulamaz.

## Daniel — mevcut sürüm ve isteğe bağlı yükleyici

Kullanıcının sağladığı NeuralHub v0.10.0-pre.1 desteklenir; mevcut Daniel kurulumu otomatik güncellenmez. Eski v0.9.0-pre3 uyumluluğu da korunur. Önceki yükleyicinin değiştirilmemiş arşivi `Ekler/NeuralHub_v0.10.0-pre.1.zip` konumundadır. Modun normal kurulum betiği bu eki çalıştırmaz. Doğrudan kurulmuş host veya kullanıcıya ait FG modeli bu ekin varlığından çıkarılamaz. Ayrıntı `DANIEL-KURULUM.md` içindedir.

Otomatik keşif, çekirdeğin yanındaki DanielMFG/runtime/neuralhub_host.dll ve DanielMFG/data/index.ini konumlarını, ardından mevcut NeuralHub kurulumunun kayıtlı yollarını kontrol eder. İçe aktarılmış FG modelinin kendisi ve index.ini içindeki [fg] kaydı birlikte gerekir. Ayrı NeuralHub menüsünü açık tutmak gerekmez.

Özel dizin kullanıyorsan Daniel gelişmiş yollarında RuntimePath'e hostun klasörünü, DataPath'e index.ini dosyasının klasörünü yaz. Daniel motorunu seçip ayarı kaydettikten sonra oyunu yeniden başlat. Daniel'den başka motora geçişte de yeniden başlatma gerekir.

Uyumlu yeni host: 15.724.544 bayt; SHA256:
2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89

Yanlış sürüm, model, yol veya ABI hatasında başka sağlayıcı Daniel adı altında çalıştırılmaz. Mevcut özel Daniel ayarları genel NeuralHub ayarlarından ayrı kalır.

Daniel için kaynakta bağlı yollar D3D12 ve mevcut D3D9/D3D11 → D3D12/x86 host taşımasıdır. Native Vulkan FG, Vulkan/OpenGL x64 son görüntü ve D3D10 x64 Daniel sunumu uygulanmış değildir. İlk gerçek Present/kuyruk eşleşmesi ve görüntü kalitesi ayrıca oyun üzerinde doğrulanmalıdır.

## Oyun içi ölçüm

Gelişmiş menüde Türkçe tanılama raporu alanından Oyun testini başlat seçeneğini kullan. Yükleme bittikten sonra aynı sahnede en az 60 saniye oyna; sağlayıcı, NR/F5, çarpan ve görüntü ayarlarını test sırasında sabit tut. Testi bitir ve sonucu yaz ile yerel raporu oluştur.

SONUC.txt kısa değerlendirmedir; Rapor.json ve günlükler ayrıntıyı taşır. Dosya kendiliğinden gönderilmez. 32 bit kurulumda rapor genellikle OptiScaler64/Lemmylevni-Raporlar altındadır; kesin konum menüde gösterilir.

CoD2 için önceki kullanıcı gözleminde Interleaved=3/Fast=0 düşük FPS üretmiş, Fast Passes seçimiyle düzelme bildirilmiştir. Bu tarihsel gözlem 2.2.0'ın FPS ölçümü değildir; mevcut tercihin yükseltmede korunur.

## Kaynak ve kanıt

SOURCE_REVISION.txt ve BUILD-INFO.json altı özel ikilinin kaynak kimliğini taşır. TEST-SONUCLARI.json gerçek CPU workflow sonucudur. evidence/2.2.0 altında build raporları, bağımlılık kilitleri ve günlükler bulunur. Kurulum matrisi sonuçları teslimdeki ayrı test kanıtları paketindedir.

Kurulum matrisini yeniden çalıştırmak için `packaging/v22/test_install.py` betiğine `--repo` ile teslim revizyonunda duran temiz Git çalışma ağacını ver. Bu seçenek belirtilmezse betiğin kendi kaynak ağacı kullanılır. Paket kaynak revizyonu ve dosya manifesti bu ağaçla eşleşmelidir. Tam tarihsel kaynak arşivi açıldıysa önce arşivin `restore.py` betiğiyle Git çalışma ağacı oluştur.

```sh
python3 -B packaging/v22/test_install.py --repo /temiz/kaynak \
  --package /acilmis/candidate3 --base /acilmis/candidate2 --base-version 2.2.0 \
  --pwsh /araclar/pwsh --out /yeni/matris-sonuclari
```

Bu sürüm, doğrulanmış `49b8f907420b9a9226ffa72c8ba481f60d01c7e3` 2.1.0-recovery.1 kaynağından geliştirilmiş bağımsız 2.2.0 candidate.4 teslimidir. Özgün özel 2.1 Git ağacının tamamı kurtarılmadı. Kaynak kökeni `SOURCE-RECOVERY.md` dosyasındadır.

CPU testleri, Windows çapraz derlemeleri ve gerçek PowerShell dosya işlemleri; gerçek GPU, oyun yürütümü, FPS artışı veya görüntüde sıfır hata kanıtı değildir. Ayrıntılı kapsam OLCUM.md dosyasındadır.
