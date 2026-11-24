# Exact NeuralHub host: çalışan INI ayarlarının yenilenmesi

## Sonuç

**Bu exact host, per-game INI değişikliklerini çalışma sırasında yeniden okuyan bir kod yoluna sahip.** Kanıt yalnız şemadaki `apply: live` değil: `Present`/`Present1` kancalarından başlayan çağrı zinciri, periyodik NR ayar okumasına, INI dosyalarının son yazılma zamanı/boyut karşılaştırmasına, değer önbelleğinin boşaltılmasına ve dört alanın NR işlem descriptor'üne aktarılmasına kadar izleniyor. `[DLSS-NR] Quality`, `Passes`, `StructureIntensity` ve `ToneIntensity` bu yoldan geçiyor. [E1–E3]

**Harici dosya değişikliğinin tetikleyicisi bir zamanlayıcı değil, uygun `Present` olaylarıdır.** Normal sayaç yolu her 121 uygun girişte NR ayar snapshot'ını yeniden oluşturur. Hostun kendi ayar generation sayısı değişmişse sonraki uygun girişte daha erken yeniler. Diskteki değişikliği iç generation sayısını değiştirmeden de algılar. [E1]

Bu bulgu, mevcut Opti entegrasyonuna canlı INI yayını eklemek için yeterli statik temeldir. Oyun içindeki gerçek yeni değerin GPU'ya uygulanma süresi bu çalışmada ölçülmedi. Kullanıcının Daniel'in çalıştığı yönündeki gözlemi korunmuştur; eksik telemetri başarısızlık kabul edilmemiştir.

## İncelenen sürüm ve yöntem

| Kimlik | Değer |
|---|---|
| Dosya | `reference-inputs/neuralhub_host.dll` |
| Boyut | 15.724.544 bayt |
| SHA-256 | `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89` |
| Opti'nin exact kimlik tablosundaki sürüm | `v0.10.0-pre.1` |
| PE image base | `0x180000000` |
| Korunan ürün commit'i | `b5159982b03b3ae060efac51284dace26d69400f` |
| Korunan ürün tree'si | `5605e38cd8ba5fc2489048594f7f6be1c989067d` |

DLL çalıştırılmadı ve değiştirilmedi. PE section/import/exception tablosu, ASCII string konumları ve `objdump` instruction xref'leri incelendi. Tam disassembly saklanmadı; beş küçük dosyada 802 seçilmiş instruction saklandı. Yeniden üretim betiği ve SHA içeren manifest de aynı dizinde bulunur. RVA adresleri raporda **kanıt konumu** olarak verilmiştir; bunlar üründen çağrılacak özel API önerileri değildir. Exact sürümün ürün tarafındaki tanımı `DanielHostContract.h` satır 24–26'dadır. [E0, S1]

## 1. Çalışırken okumaya götüren çağrı zinciri

| Aşama | Exact kanıt |
|---|---|
| Present kancası kuruluyor | RVA `0xAF0A`: hook hedefi `0xA070`; `0xAF11`: `IDXGISwapChain::Present` string'i. Original slot `vtable+0x40`. |
| Present1 kancası kuruluyor | RVA `0xAF2B`: hook hedefi `0xA310`; `0xAF32`: `IDXGISwapChain1::Present1` string'i. Original slot `vtable+0xB0`. |
| Original Present'ten önce host işi | RVA `0xA1DB` ve `0xA481`: `0x9B40` çağrısı; ardından original fonksiyonlar çağrılıyor. Profil ölçümü açık dallarda da aynı sıra mevcut. |
| Sunum olayı yayınlanıyor | `0x9B40` içindeki queue kontrolü başarılıysa RVA `0x9E18–0x9E22`: `event=3`, `phase=1`, `0x80160` dispatch. |
| NR callback'i dinleyici olarak kayıtlı | RVA `0x20087–0x2009A`: interest callback `0x1E9D0`, işlem callback'i `0x1FCF0`. Interest callback event 3 için iki phase bitini döndürüyor. |
| NR'nin sunum öncesi dalı | `0x1FCF0` event 3'ü seçiyor; `0x1FDB7` phase 1'i kontrol ediyor; `0x1FDC4` → `0x1D0A0`. Backend tablosu girişinin bulunması gerekiyor. |
| NR ayarları tazeleniyor | `0x1D0D1–0x1D0F8` sayaç/generation kontrolü; `0x1D0F3` → `0x13820`. |

Bu tablo `Present` adını tahminden üretmiyor: hook kurulurken geçirilen tam metin, original vtable slotları ve çağrı sırası birlikte mevcut. [E1, E0]

### Sayaç tam olarak ne yapıyor?

İlgili instruction'ların eşdeğeri:

```cpp
old = refreshCounter;
refreshCounter = old + 1;
if (old > 119 || capturedGeneration != settingsGeneration) {
    ReadNrSettingsSnapshot();
    refreshCounter = 0;
}
```

Karşılaştırılan değer artırmadan önceki sayaçtır: `cmp eax,0x77; jg`. Sıfırdan başlayınca 121'inci uygun giriş tazeler. Başlangıçta `0x2003D` ayrıca snapshot'ı bir defa okur. [E1]

Tek uygun sunum olayının bir kareye karşılık geldiği varsayılırsa 121 olay yaklaşık 60 FPS'te 2,02 saniye, 120 FPS'te 1,01 saniye eder. Bunlar ölçüm değildir; yalnız sayaçtan hesaplanan örneklerdir. Birden fazla swapchain, bekleyen oyun, farklı Present akışı veya pipeline hazırlığı süreyi değiştirir. Host başka cihaza ait swapchain'i atlayabiliyor; kendi metni bunu açıkça söylüyor. Bu nedenle kullanıcı arayüzünde “anında uygulandı” veya sabit saniye garantisi doğru olmaz. [E1, E0]

## 2. INI değişikliği nasıl algılanıyor?

Genel ayar getter'ı RVA `0x91800`, iki ayar yolunun her biri için `GetFileAttributesExW` çağırıyor:

| Yol | IAT çağrısının RVA'sı | Karşılaştırılan durum |
|---|---:|---|
| Aktif game INI, string nesnesi RVA `0xEE8990` | `0x919DB` | Dosyanın bulunması, `ftLastWriteTime`, 64 bit dosya boyutu |
| Global `settings.ini`, string nesnesi RVA `0xEE89B0` | `0x91A9E` | Aynı üç değer |

`WIN32_FILE_ATTRIBUTE_DATA` tamponunun `+20` konumundaki son yazılma zamanı ve `+28/+32` konumlarındaki boyut alanları alınıyor. RVA `0x91B0F–0x91B54`, bu iki üçlüyü ve generation sayısını önceki kayda kıyaslıyor. Herhangi biri farklıysa değişen dosyayı yeniden inceliyor ve RVA `0x91BD7–0x91C08` değer cache'ini boşaltıyor. Sonra yeni damgaları kaydediyor. Bu kontrol yalnız açılış fonksiyonunda değildir; aynı genel getter NR'nin periyodik snapshot'ından çağrılır. [E2]

Cache miss yolu `0x91CBE → 0xDA830 → 0xDCA50` üzerinden etkin INI değerini alır. Per-game kapsamlı anahtarlar önce game INI'ye, bulunmazsa global settings INI'ye, o da yoksa schema default'una gider. Asıl Win32 okuması RVA `0xBA281`'de `GetPrivateProfileStringW` çağrısıdır. `Quality/Passes/StructureIntensity/ToneIntensity` descriptor'lerinde scope byte sıfırdır; embedded schema da dördünü `per-game` diye tanımlar. [E2, J1]

**Değişiklik algılama içerik hash'i kullanmıyor.** Aynı uzunlukta dosya yazıp eski son-yazma zamanını da koruyan bir yayın, bu cache'in fark kriterlerini sağlamayabilir. Normal atomik replacement yeni dosyanın zaman/boyut bilgisini yayımlar; uygulama eski zaman damgasını geri yüklememelidir. Mevcut Opti `WriteAtomic` zaten geçici dosya, `FlushFileBuffers` ve `MoveFileExW` ile tam dosya yayını yapıyor; aynı metni yeniden yazmamak için `ReadEquals` de var. [E2, S2]

## 3. Dört alan gerçekten işleme parametresine gidiyor mu?

**Evet; yalnız menü metni veya başlangıç ayarı olarak kalmıyor.** Periyodik snapshot fonksiyonu `0x13820` dört alanı ayrı ayrı okuyor; sonraki NR evaluate fonksiyonu `0x1EAD0` aynı bellek alanlarını prepare/run descriptor'üne taşıyor. [E3]

| INI anahtarı | Snapshot okuması | İşlem yolundaki aktarım |
|---|---|---|
| `Quality` | `0x145B7`, `0x14629` → genel getter. `Superfast`, `Fast` karşılaştırmaları; sonuç Reference=0, Fast=1, Superfast=2 olarak RVA `0xEE4D34`'e yazılıyor. | `0x1EFA1` aynı alanı okuyor; prepare descriptor'e `0x1F3CD`, run descriptor'e `0x1F89E` yazılıyor. |
| `Passes` | `0x13B2F` ve devamı → typed int getter `0x8C290` → genel getter. Sonuç 1–3 aralığına sınırlandırılıp RVA `0xEE4DA0`'a yazılıyor. | `0x1F9A9–0x1F9AF` run descriptor'e kopyalıyor. |
| `StructureIntensity` | `0x13A10` → typed float getter `0x8C420` → genel getter; RVA `0xEE4D10`. | `0x1F907–0x1F934` değeri run descriptor'e taşıyor; mevcut yapı/skin seçimine bağlı maskeleme uygulanabiliyor. |
| `ToneIntensity` | `0x139FC` → typed float getter → genel getter; RVA `0xEE4D0C`. | `0x1F8F7–0x1F8FF` run descriptor'e doğrudan kopyalıyor. |

Prepare descriptor `0x1F44E`'de iç backend'in `+0x38` slotuna, run descriptor `0x1FAA9`'da `+0x40` slotuna veriliyor. Host başlangıç tablosu bu slotları sırasıyla `0xC670` ve `0xD810` fonksiyonlarına bağlıyor. Böylece INI'den gelen alan ile işlem çağrısı arasında kapalı statik zincir bulunuyor. Bu tablo iç yapının incelenmesidir; ürüne yeni descriptor veya özel fonksiyon çağrısı ekleme talimatı değildir. [E3]

Embedded schema'nın izin verdiği değerler mevcut Opti denetimleriyle uyuşuyor: Quality üç enum; Passes 1–3; Structure 0–2, default 1; Tone 0–2, default 0. `apply: live` burada ek kanıttır; çalışma zamanı yolunun yerine kullanılmamıştır. [J1]

## 4. Pipeline gerektiren değişiklikte ne oluyor?

Prepare fonksiyonu `0xC670`, yeni pipeline ayarlarını `0x108D50` üzerinden denetliyor. Yeni pipeline gerekliyse istenen ayarları worker durumuna kopyalıyor; durum alanını değiştiriyor; `0xC380` worker'ını başlatıyor. Aynı dalın log metni açık: `nrdx: the settings need other pipelines (Quality / tone); building them on a worker, NR paused meanwhile`. Worker yeni pipeline'ı oluşturuyor, tamamlanma logunu yazıyor ve durumunu güncelliyor. [E4, E0]

Dolayısıyla “canlı” her değişikliğin kesintisiz aynı karede uygulanacağı anlamına gelmez. Pipeline ihtiyacı doğan geçişte NR kısa süre duraklayabilir; süreyi bu statik incelemeden çıkarmak mümkün değildir. Kod önce uyumluluk kontrolü yapıyor. **Logdaki `tone` ifadesi, `ToneIntensity` kaydırıcısının her değişiminde pipeline derlenir demek değildir:** bu dört alan arasında Quality prepare descriptor'üne girerken ToneIntensity doğrudan run descriptor'üne kopyalanıyor; prepare tarafında ayrı tone/curve alanları bulunuyor. [E3–E4]

## 5. Opti için doğru dosya ve yayın sınırı

Mevcut `DiscoverShared` şu iki yolu belirliyor:

```text
<modDirectory>/DanielMFG/neuralhub.ini
<modDirectory>/DanielMFG/store/settings.ini
```

İlki `binding.gameIni`, ikincisi global ayardır. `PrepareSettings` bunları açılıştan önce atomik yazar/doğrular. `HostArgs.iniPath`, `binding.gameIni`'yi taşır. Host exact ABI başlangıcında aynı INI'nin dizinini ve `neuralhub.ini` adını kullanır. Yerel dosyaya yazma-açma başarısızsa profillere yönelme dalı da bulunur; başlangıç logu etkin `settings %s + %s` yollarını açıklar. Normal Opti yolunda dosya önceden başarıyla hazırlanmış olur. [S1–S3, E5]

Canlı bağlantı için statik kanıtın desteklediği uygulama sınırı:

1. Exact kimliği doğrulanmış çalışan hostun **mevcut mod-owned `binding.gameIni` dosyasını** kullanmak.
2. `[DLSS-NR]` altındaki dört mevcut anahtarı, mevcut değer normalizasyonuyla yayımlamak. Bu görev için yeni özel INI anahtarı gerekmiyor.
3. Tam, tutarlı içerik yayımlamak; diğer provider/seçim alanlarını ve modun sahip olduğu politikayı korumak. Çoklu alan değişimini ardışık kısmi yazılarla sunmamak.
4. Hostun kendi Present döngüsündeki algılama ve pipeline geçişini kullanmak. Hostu yeniden başlatmak veya özel RVA/`ffxConfigure` anahtarı çağırmak gerekmez.
5. Dosyaya başarılı yayını, “GPU yeni parametreyle çalıştı” bildirimiyle eşitlememek. Kanıtlı ifade “canlı ayarlar dosyaya yayımlandı; hostun yenileme döngüsünde alınacak” düzeyindedir.

Bu, exact build'de gözlenen mekanizmadır. `v0.9.0-pre3` veya gelecekteki hostların aynı yenileme akışını kullandığını bu rapor kanıtlamaz. Mevcut Opti dört alanı yalnız bootstrap'ta yayımlıyor; yenileme desteği motor tarafında bulunmasına rağmen Opti menü değişikliği o dosyaya canlı ulaşmıyor. Önceki rapordaki “yeniden başlatma gerekiyor” tespiti mevcut Opti entegrasyonuna aittir. [S2, S4]

## Kanıtın sınırları

- DLL'i ve oyunu çalıştırmadan **kod yolunun varlığı ve alan aktarımı** kanıtlandı. Bu oturumda belirli bir oyun karesinin yeni değeri kullandığı ölçülmedi.
- Yalnız doğru host/aktif dosya/uygun Present callback zinciri çalışırken bu yol işler. Hostun `dummy swapchain failed; no present hook` ve başka cihaza ait swapchain'i atlama kolları vardır; bunların kullanıcının oturumunda gerçekleştiği iddia edilmiyor. [E0–E1]
- 121, duvar saati süresi veya zorunlu olarak 121 üretilen kare değildir; ilgili sunum öncesi callback'in sayacıdır. [E1]
- Schema bütün DLSS-NR seçeneklerini live işaretlese de bu görevde dört Opti alanının tam yolu incelendi. Diğer seçeneklerin uygulama ayrıntıları bu bulgudan türetilmemelidir.
- Genel okuyucuda `migrated` kaynak etiketi taşıyan eski-ayar uyarlama haritası da var. Bunu “overlay daima dosyanın üstüne yazar” diye yorumlamadım. Bu dört canonical anahtarın normal INI yoluyla okunması ayrı olarak gösterildi. [E2, E0]
- Ürün dosyalarına, uzak depoya veya vendor binary'ye değişiklik yapılmadı. Son doğrulamada frozen worktree temiz; HEAD ve tree yukarıdaki kimliklerle aynı.

## Kanıt dizini

- **E0:** [selected-evidence-manifest.json](host-refresh/selected-evidence-manifest.json). SHA/boyut, excerpt RVA aralıkları, string file offset/RVA eşlemesi. Adresler VAs/RVAs ile açıkça ayrılmıştır.
- **E1:** [01-present-refresh-chain.txt](host-refresh/01-present-refresh-chain.txt). Hook kurulumu, olay yayını, dinleyici, periyodik sayaç ve ilk snapshot.
- **E2:** [02-ini-stamp-and-cache.txt](host-refresh/02-ini-stamp-and-cache.txt). Dosya damgası karşılaştırması, cache invalidation, scope/fallback ve gerçek INI API çağrısı.
- **E3:** [03-four-nr-fields.txt](host-refresh/03-four-nr-fields.txt). Dört alanın okuyucu ve prepare/run yolu.
- **E4:** [04-pipeline-refresh.txt](host-refresh/04-pipeline-refresh.txt). Değişen pipeline ihtiyacı ve worker durumu.
- **E5:** [05-game-path-resolution.txt](host-refresh/05-game-path-resolution.txt). Host ABI, game/global yol ve profile fallback.
- **J1:** [embedded-settings-schema-0.json](packaged-settings-schema.json), Quality satır 382–405; Structure 408–420; Tone 442–454; Passes 525–537.
- **S1:** [DanielHostContract.h](../../../../OptiScaler/framegen/nvngx/DanielHostContract.h), exact host satır 24–26; HostArgs alanları ve offset'leri 43–67.
- **S2:** [DanielRuntime.cpp](../../../../OptiScaler/framegen/nvngx/DanielRuntime.cpp), atomik yazım 181–205; PrepareSettings 207–221; bootstrap/yollar 373–385.
- **S3:** [DanielRuntimePaths.h](../../../../OptiScaler/framegen/nvngx/DanielRuntimePaths.h), DiscoverShared 93–121.
- **S4:** [source-controls-review.md](SOURCE-CONTROLS.md), mevcut Opti ayar bağları ve `ffxConfigure` sınırı.
- Yeniden üretim: [capture_selected_evidence.py](host-refresh/capture_selected_evidence.py), [scan_xrefs.py](host-refresh/scan_xrefs.py). Ek JSON xref dosyaları aynı dizindedir; tam vendor disassembly'si içermezler.
