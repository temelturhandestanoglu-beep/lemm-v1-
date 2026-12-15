# ASD araştırması · İkinci aşama

**Evet.** SCSKiller’ın özgün G, C ve S okuma fonksiyonlarıyla çözdüğümüz 128 sentetik PSO’yu WARP üzerinden yakalayıp fiziksel GPU olmadan AMD için derledik. Üç hedefin her birinde boş cihaz deneyiyle ortak iki kaydı karşılaştırmadan çıkarınca doğrudan API ile aynı 128 PSDB anahtarı kaldı. Bu sonuç laboratuvardaki veri kapsamını gösteriyor. Oyun içindeki isabet oranı bilinmiyor.

15 Aralık 2026 · [Windows CI](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49625162102) · [Test edilen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/e928af60f8178937fb9b59c25133ef33f2994366/asd) · [Birinci aşama](RAPOR.md)

## Karar

Özel SODB yazıcısını karşılaştırma için tutalım. Yeniden oynatıcı zaten D3D12 çağrıları üretiyorsa bu çağrıları WARP ile yakalamak, test ettiğimiz alanlarda ayrı bir SODB dönüştürme adımını kaldırabiliyor. Shader baytları, kök imzaları ve doğru durum tanımları hâlâ gerekiyor. Oyun ilk kez açılmadan bunların ne kadarına ulaşılabileceği bilinmiyor.

**Hazır SCSKiller çalıştırılabilir dosyasını GPU’suz kullanabileceğimizi doğrulamadık.** [warm.cpp içindeki adaptör seçimi](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/warm.cpp#L677-L698) normal derlemede yazılım adaptörlerini eliyor. Test yolunda WARP’ın kimliği ayrıca seçilebiliyor. [SCSKiller_StartWarm](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/proxy.cpp#L6661-L6667), [on_first_pso](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/proxy.cpp#L3228-L3238) üzerinden proxy tarafından izlenen cihazı bekliyor. Bu deneyde cihazı ve çağrıları kendi laboratuvar programımız yönetti. SCSKiller DLL’si çalıştırılmadı.

## B0 · Ortam ve kaynakların sınırı

- GitHub Actions `windows-2025`, Windows Server 2025 Datacenter 10.0.26100, görüntü 20261207.335.1, Intel Xeon 6973P-C, Python 3.12.10, MSVC 19.52.37029 x64. Adaptör sorgusunda iki Microsoft Basic Render Driver kaydı görüldü. Test cihazı Microsoft Basic Render Driver, WARP `1414:008C`. AMD derleyicisi açık DLL yolu, aile adı ve ABI ile ayrı süreçte çalıştı.
- [Birinci aşamadaki](RAPOR.md) Microsoft Agility SDK 1.621.0 ve AMD 32.0.32029.2010 ile 32.0.21045.29003 sürümleri ve lisans koşulları korundu. Önce A0–A5 tekrarlandı. Tüm sabit özetler eşleşti. [Ortam ve ilk aşamanın yeni çıktısı](kanit/49625162102-A.txt) üç resmî NuGet dosyası için URL, SHA-256 ve açılan araçların özetlerini içeriyor.
- [upstream.py](upstream.py) GitHub’dan [SCSKiller 1.4.10 proxy.cpp](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/proxy.cpp) dosyasını `70aa79d9222f8a2c659872a5df1ff519d2ae9674` commit’inden okudu. 439749 bayt, SHA-256 `c06549af2006a67f8e1d122033221c159f38b9b2f07b5be4ca0afa29009fa708`. Kaynak seçimi 91, 94, 107, 516, 627–812 ve 833–848 satırlarıyla sınırlı. Geçici `reference.inc` 11273 bayt, SHA-256 `df20dfffb3ebdcd690853c3389f0d9a6117d745877fb58e1ee363e8aa58e5d66`.
- [NOTICE](NOTICE) ve geçici kaynak başlığı, Copyright (C) 2026 The SCSKiller authors ile GPL-3.0-or-later bildirimlerini içeriyor. [Lisans](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/LICENSE) ve [ek izin](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/LICENSE-EXCEPTION.txt) özgün sürüme bağlı. Özgün okuyucudan derlenen program ve geçici kaynak dosyası yayımlanmadı.
- [upstream.h](upstream.h) dış B kayıtlarını okuyor, SHA-1 referanslarını doğruluyor ve WARP kök imzasını oluşturuyor. **Özgün kaynakta** [Reader, io_gfx ve io_cs](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/proxy.cpp#L637-L768) ile [read_stream](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/proxy.cpp#L833-L848) çalıştı. [build()](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/proxy/proxy.cpp#L1222-L1256) bütün olarak kullanılmadı. Son D3D12 çağrısını laboratuvar yaptı.
- Bu aşamada SCSKiller’ın sunucularıyla bağlantı kurulmadı. Oyun arşivi, ticari oyun içeriği, Oodle, kurulum programı, D3DSCR kaydı ve Lemmylevni çalışma zamanı devreye girmedi.

## B1 · Yeni test verisi

[extended.py](extended.py) 64 compute, 64 vertex ve 64 pixel programını SM 6.0 ile derledi. DXIL bölümlerinden 192 ayrı içerik ve `RTS0` bölümlerinden sekiz ayrı kök imzası doğrulandı. Dört compute ve dört grafik imzası, kök sabitleri, CBV, UAV ve tanımlayıcı tabloları içeriyor. İlk aşamadaki shader’lardan bir tanesi ayrıca değişiklik kontrolünde kullanıldı.

[extended.h](extended.h) 64 grafik tanımı için dört kök imzası, dört giriş düzeni, bir veya iki renk hedefi, 1× veya 4× örnekleme seçeneklerini çaprazladı. 32 tanımda iki renk hedefi, 32 tanımda 4× MSAA kullanıldı. Örnek başına veri okuma hızları 1, 2, 4 ve 8. Derinlik kapalı, yazılabilir, ters Z salt okunur ve stencil ile yazılabilir seçeneklerinden her biri 16 tanımda yer aldı.

[streams.h](streams.h) CS için dört, VS/PS için on beş alt nesne içeren S kayıtlarını işliyor. Alan sırasını normal, ters, döndürülmüş ve komşuları değiştirilmiş biçimlerde sınadık. Grafik akışlarında `DEPTH_STENCIL` ve `DEPTH_STENCIL1` kullanıldı. Bunlar belirli alanlarla sınırlı sentetik örnekler. S biçiminin tüm çeşitlerini kapsamıyor.

Ayrıştırıcı 12 geçerli örneği kabul etti, 19 bozuk örneği D3D12’ye göndermeden reddetti. Bozuk girdiler arasında kesik veri, hatalı özet, eksik kök başvurusu, yinelenen tür, tutarsız shader aşamaları ve fazla giriş veya hedef sayısı bulunuyor. Bu test bizim S ayrıştırıcımıza ait.

## B2 · Doğrudan yazma ve yeniden oynatma

[phase2.h](phase2.h) dört farklı girdiyi programatik olarak SODB’ye yazdı. Her dosya `StorePipelineStateDesc` çağrılarıyla oluştu. [phase2.py](phase2.py) ayrı bir süreçte dosya kopyasını WARP’ta okudu. Bütün SODB’lerdeki her tanım `FindPipelineStateDesc1` ile okunup `CreatePipelineState` ile yeniden oluşturuldu.

| Kısa ad | Denenen yol |
|---|---|
| `api` | Doğrudan D3D12 tanımı. Diğer yolların karşılaştırma kümesi |
| `gc` | Sentetik B ve G/C kayıtları, kendi okuyucumuz, API |
| `stream` | Sentetik B ve S kayıtları, kendi okuyucumuz, API |
| `changed` | API yolunda ilk compute shader ve kök imzası önceki aşamadaki bir örnekle değiştirildi |
| `empty` | Yalnızca WARP cihazı. Laboratuvarın PSO çağrısı yok |
| `native` | Normal Compute/Graphics D3D12 çağrıları, WARP yakalaması |
| `stream-warp` | Kendi S okuyucumuzla WARP yakalaması |
| `ref-gc` | Özgün SCSKiller G/C okuyucusuyla WARP yakalaması |
| `ref-s` | Özgün SCSKiller S okuyucusuyla WARP yakalaması |
| `mixed` | Özgün okuyucuyla her PSO için önce G/C sonra S |
| `reversed` | Aynı deneyde her PSO için önce S sonra G/C |

Her satır aynı üç hedefe derlendi. RDNA 4, `AMD_NAVI48:gfx1201` (RX 9070 XT) ve RDNA 3, `AMD_NAVI31:gfx1100` için ABI `9007201353795546`. RDNA 2, `AMD_NAVI21:gfx1030` için ABI `9007200633975115`. Her aile sütununda PSDB boyutu **bayt** ve ayrı derleyici işleminin süresi **saniye** cinsinden veriliyor. Bunlar tek CI çalışmasının ölçümleri. Oyun içi performansı göstermiyor.

| Yol | Laboratuvar çağrısı | Derlenen / ret | PSDB anahtarı | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `api` | 128 | 128 / 0 | 128 | 1499136 | 860160 · 0,3480 | 851968 · 0,3528 | 909312 · 0,4778 |
| `gc` | 128 | 128 / 0 | 128 | 1499136 | 856064 · 0,3367 | 856064 · 0,3419 | 917504 · 0,4919 |
| `stream` | 128 | 128 / 0 | 128 | 1433600 | 868352 · 0,3374 | 851968 · 0,3540 | 909312 · 0,4719 |
| `changed` | 128 | 128 / 0 | 128 | 1499136 | 868352 · 0,3322 | 847872 · 0,3721 | 901120 · 0,5306 |
| `empty` | 0 | 2 / 0 | 2 | 430080 | 65536 · 0,0658 | 65536 · 0,0678 | 65536 · 0,0645 |
| `native` | 128 | 130 / 0 | 130 | 1515520 | 880640 · 0,3778 | 868352 · 0,3524 | 917504 · 0,4831 |
| `stream-warp` | 128 | 130 / 0 | 130 | 1449984 | 872448 · 0,3568 | 860160 · 0,3495 | 925696 · 0,4856 |
| `ref-gc` | 128 | 130 / 0 | 130 | 1515520 | 884736 · 0,3507 | 868352 · 0,3705 | 929792 · 0,4966 |
| `ref-s` | 128 | 130 / 0 | 130 | 1449984 | 872448 · 0,3524 | 860160 · 0,3516 | 909312 · 0,4890 |
| `mixed` | 256 | 194 / 0 | 130 | 1544192 | 909312 · 0,3527 | 884736 · 0,3602 | 946176 · 0,4942 |
| `reversed` | 256 | 194 / 0 | 130 | 1478656 | 905216 · 0,3571 | 888832 · 0,3600 | 950272 · 0,4919 |

Derlenen/ret ve anahtar sayıları hedef başınadır. `empty` cihaz kontrolüne göre iki ek PSO ve iki shader görüldü. Bu iki kaydı yalnızca küme karşılaştırmasından çıkardık. Gerçek bir oyunda sabit olarak iki anahtar çıkarmak için bir dayanak yok. Her oturumun sonunda d3dconfig ayarları sıfırlandı ve boş uygulama listesi doğrulandı.

## B3 · Kimlik ve veri eşleşmesi

İlk aşamada kimliği belirtilmeyen yakalamada uygulama bilgisi boş kalmıştı. Bu kez yakalamada cihaz oluşmadan önce [SetApplicationIdentity](https://microsoft.github.io/DirectX-Specs/d3d/D3D12ApplicationIdentity.html), doğrudan yazmada `SetApplicationDesc1` çağrıldı. Test adı `LemmylevniASD`, çalıştırılabilir dosya `lab.exe`, motor `Lab`, sürümler 1.0.0.0, laboratuvar GUID’si `46ba39ad-8652-4c0c-89e2-ee46988094ca` olarak seçildi.

- B aşamasındaki 11 SODB’nin tamamında ilk `get-identity` sorgusu kimliği ve GUID’yi buldu. Bu aşamada sonradan `set-identity` düzeltmesi gerekmedi. 33 PSDB’nin her birinde uygulama adı, exe ve motor adı ayrıca okundu. Bu sonuç gerçek bir oyunun kimliğini taklit etme veya onun sürücü profiline uyma kanıtı sağlamıyor.
- Kendi G/C ve S okuyucularımızın ürettiği SODB’lerdeki 128 PSO anahtarının tamamı `api` ile eşleşti. Yakalama yollarının ham SODB anahtarları API yolundan farklıydı. Özgün G/C okuyucusu `native` ile, özgün S okuyucusu ise `stream-warp` ile aynı ham anahtarları verdi.
- Boş cihaz kontrolü hesaba katılınca olumlu yollarda 192/192 shader içeriği, her hedefte 128/128 derlenmiş anahtar ve anahtar/tür çiftine göre eşleştirilmiş 256/256 değer aynıydı. Değerlerin SHA-256 özetleri bellekte karşılaştırıldı. İkililer dışarı aktarılmadı. Sonuçlar aynı aile içinde karşılaştırıldı. Ayrı ailelerin makine kodları birbiriyle karşılaştırılmadı.
- `changed` dosyası 128 PSO ve 192 shader ile yine derlendi. Karşılaştırma **her hedefte 127 ortak, 1 eksik ve 1 yeni anahtar** gördü. Shader düzeyinde de 191 ortak, 1 eksik ve 1 yeni içerik çıktı. Salt kayıt sayısı bu değişikliği yakalamıyordu.

## B4 · İki kayıt aynı derlenmiş anahtarı paylaşabiliyor

`mixed` ve `reversed` deneylerinde 256 çağrı yaptık. İki WARP kontrol kaydıyla beraber 194 ayrı SODB tanımı oluştu. Üç derleyici hedefi de 194 tanımı 0 retle işledi ve 130 benzersiz PSDB anahtarı üretti. Çağrı sırası sonuç kümesini değiştirmedi.

İki yakalamadaki satırları aynı CS/VS/PS başvurularına göre eşleştirince **64 compute tanımında** farklı SODB anahtarı gördük. `DSVFormat`, `DepthStencilDesc`, `IBStripCutValue`, `PrimitiveTopology`, `SampleDesc_Count`, `SampleDesc_Quality` ve `SampleMask` alanlarında da fark vardı. Bu 64 çiftin ek SODB tanımları, derlenmiş kümede fazladan 64 farklı anahtar oluşturmadı.

PSDB’nin `groups` tablosundaki `groupkeyid` alanı 194 kaynak grup kimliğini, `valuekeyid` alanı 130 çıktı anahtarını kapsadı. **66 anahtara birer grup, 64 anahtara ikişer grup bağlandı.** Her iki sırada ve üç AMD hedefinin tamamında 66 + 2 × 64 = 194 bağlantı doğrulandı. Üç ailede de çıktı, iki ayrı okuyucu çalışmasının anahtar birleşimiyle birebir eşleşti.

Böylece üç ayrı koşulu sınadık. Derleyici tüm girdileri işlemiş olmalı, bütün bağlantılar karşılık bulmalı ve çıktı anahtarları bağımsız yolların birleşimini vermeli. Bu gözlem yalnızca sabitlenen SDK ve eklentiler için geçerli. SQLite tablo adlarına veya her anahtarın tam iki değer taşımasına gelecekte güvenilemez.

## B5 · Tekrarlanabilirlik ve açık sınırlar

[İş akışı](../.github/workflows/asd.yml) yalnız `arastirma/asd` dalında çalışıyor. `asd/` dışındaki tek değişiklik bu iş akışı. [Kaynak hazırlama, DXC çağrıları, özetler ve MSVC çıktısı](kanit/49625162102-B0.txt) ile [bütün ikinci aşama komutları, hata iletileri ve sonuçları](kanit/49625162102-B1-B5.txt) depoda metin olarak saklandı. Komut şablonlarında `SOC`, `D3D12StateObjectCompiler.exe` anlamına geliyor.

```text
python -u <asd>/upstream.py
python -u <asd>/extended.py
call asd\build.cmd p2
python -u <asd>/phase2.py
lab.exe p2 parser
lab.exe p2 <api|gc|stream|changed> <çıktı.sodb>

d3dconfig.exe apps --add lab.exe
d3dconfig.exe device pso-db-path=<çıktı.sodb>
d3dconfig.exe device enable-pso-db=true
lab.exe p2 <empty|native|stream-warp|ref-gc|ref-s|mixed|reversed>
d3dconfig.exe device enable-pso-db=false
d3dconfig.exe --reset
d3dconfig.exe apps

SOC checkpoint-db <çıktı.sodb>
SOC get-identity <çıktı.sodb>
lab.exe inspect <geçici-kopya.sodb>
SOC compile --plugin <amdxc_compiler.dll> --adapter-family <aile> --abi <ABI> <çıktı.sodb> <çıktı.psdb>
```

`phase2.py` testleri ayrı, geçici Windows CI profilinde yürütür. Her yakalama için profil boşluğu kontrol edilir, ayrı bir çıktı yolu kullanılır ve sıfırlama `finally` içinde onaylanır. MSVC, `lab.cpp` ve `streams.h` içinde `C4324` hizalama uyarısı verdi. D3D12 alt nesnelerinin işaretçi hizalaması için dolgu bekleniyor. Çalıştırmadaki ayrıştırma, hizalama ve geri okuma kontrolleri geçti.

| Commit ve CI | Değerlendirme |
|---|---|
| [0b74cd0f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49624117300) | İlk kontrol 194 girdi için 194 benzersiz anahtar bekledi. Derleyici 0 ret bildirdi. İki ayrı yolun birleşiminde 130 anahtar vardı. Test başarısız oldu. |
| [9775ae65](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49624657535) | Ters sıra eklendi. `groupkeys.keyid` ile `keys.keyid` alanlarını doğrudan eşleştirme varsayımım yanlıştı. İki bağımsız kimlik kümesini karşılaştıran kontrol iki sırada da başarısız oldu. |
| [e928af60](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49625162102) | `groups` ilişkisinin iki tarafı ayrı doğrulandı. Tekil koşuların birleşimi, her bağlantının karşılığı ve referanstaki her değerin özeti kontrol edildi. A0–A5 ve B0–B5 geçti. |

**Sonraki karar.** Kurulumda bekleyip sonradan ayrı işlem yapmama hedefi için ilk açılıştan önce elde edilebilecek tanımlar belirleyici. Bir sonraki sentetik deney, sadece shader listesiyle erişilebilen tanımları, hazır PSO listesi gerektiren tanımları ve eksik girdileri ayırmalı. Aynı shader çiftinin birden fazla grafik durumunda kullanıldığı örnekler önem taşıyor. Mevcut 64 grafik örneğinin her birinde ayrı bir VS/PS çifti var. Bu çalışma, kayıp grafik durumlarının shader baytlarından tek başına çıkarılabileceğini göstermiyor.

Fiziksel GPU, oyun, kurulum, sürücünün gerçek uygulama profili, PSDB’nin çalışma zamanında kullanımı, isabet oranı, FPS ve kare süresi etkisi **bilinmiyor**. Bu ölçümler olmadan ürün entegrasyonu önermiyorum. 2.1.9’un kaynak dalında veya ana geliştirme dalında değişiklik yapılmadı.
