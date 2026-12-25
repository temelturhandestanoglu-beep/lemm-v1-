# 2.1.19: ne istendi, ne yapıldı, ne ölçüldü, ne kaldı

25 Aralık 2026. **Durum:** ikinci test paketi, üç oyunda denendi ([rapor](oyun-2026-12-25-aksam.md)). Yayımlanmadı. Ürün dalı `work/lemmylevni-2.1.19`, son kayıt `b6de8325`, paket koşusu `51786668369`. Temel: yayımlanan 2.1.18 (`4f4caf75`). Sabahki paket (`2ea14203`, koşu `51727847287`) eskidi.

**Oyunda ilk çalışma 25 Aralık akşamı:** World at War, Call of Duty 2 ve Cronos'ta çökme yok. Hayalet izi seçeneği RX 9070 XT'de NR'yi 1,1 ms uzattı ve FPS şartında kaldı. Gecikme seçeneği ve OpenFG denenmedi. Benim fiziksel ekran kartına erişimim yok; aşağıdaki öbür sayılar yazılımsal aygıtlardan (WARP, lavapipe), gerçek NR ağıyla çizilmiş sahnelerden ve gecikme modelinden gelir.

## İstekler

| İstek (Mustafa, 24 Aralık) | Sonuç | Kapalı / açık | Ayrıntı |
|---|---|---|---|
| Eski oyunlarda koyuda ton basamakları | SDR siyah geri alma, "Otomatik": blok yerine piksel | açık (ayarın varsayılanı Otomatik) | [siyah](siyah/SONUC.md) |
| Black Flag'de yeşillenme | Ekstrapolasyon'da tam siyah yanındaki koyudan parlak çıkmıyor; Otomatik'in basamaklı yaması gitti. Laboratuvarda üretildi, oyunda kanıtlanmadı | açık | [siyah](siyah/SONUC.md) |
| Eski oyunlarda XeMFG gibi OpenFG'de de gecikme düşürücü | "Eski oyunlarda gecikmeyi azalt", iki kare üretiminde de | **kapalı gelir** | [gecikme](gecikme/SONUC.md) |
| Cronos'ta hafif hayalet izi | "Hayalet izini azalt (test)", yalnız Sade. 25 Aralık'ta yeniden yapıldı: yalnız düz ve kıvrımlı zeminde açılıyor. **Sınavda kaldı** (24 sahnenin birinde iz, birinde ince ayrıntı). Mustafa paketi bu hâliyle istedi; [ChatGPT düzeltecek ya da çıkaracak](hayalet/GPT-IS-EMRI-2.md) | **kapalı gelir** | [hayalet](hayalet/SONUC.md) |
| 4K, 30 → 60 FPS, eski oyunlar: artifakt ve gecikme | "Kenar hareketini onar (test)" doğrulandı (2.1.18'de var). F5 + onarım sınavda kaldı. Gecikme için yukarıdaki seçenek | değişmedi | [dusuk-fps](dusuk-fps/SONUC.md) |
| ChatGPT'nin gecikme incelemesi (25 Aralık) | Bulgu doğruydu: tutma tahmine göreydi. Artık kartın NR'ye gerçekten başladığı ana göre (`798feb7f`) | gecikme seçeneğinin içinde | [gecikme](gecikme/SONUC.md) |
| OpenNR 0.8.2'de işe yarar bir şey (25 Aralık) | 24 değişiklik alındı: çökmeler, eski oyunların penceresi, NR'nin dört düzeltmesi, OpenFG 0.1.4, OpenSR 0.1.5 | açık (düzeltmeler) | [dis-kaynak](dis-kaynak/SONUC.md) |
| OptiScaler-F5 0.1.44 (25 Aralık) | İki düzeltme alındı | açık (düzeltmeler) | [dis-kaynak](dis-kaynak/SONUC.md) |

## Mustafa'nın dört şartı

| | Görüntü bozulmasın | Artifakt, ghosting | FPS | Öbür özellikler, stabilite |
|---|---|---|---|---|
| Siyah, Otomatik | 15,6 kod ve üstü bit bit aynı; Her blok, Yumuşak, Kapalı aynı | basamak Sade'de %98-100, Ekstrapolasyon'da %92, iki gerçek geçişte %81, üç gerçek geçişte %21 az | bir tam ekran geçişi eksik | iki dosya eksikse eski kural çalışır |
| Ekstrapolasyon siyahı | siyah olmayan resim bit bit aynı | iki gerçek geçişe uzaklık %79 az; siyaha bitişik piksellerde üç sınır tutmadı | piksel başına iki işlem | menüde yeni ayar yok |
| Gecikme seçeneği | görüntüye dokunmaz | oyunun kendi 3-7 ms üstü takılmaları görünür olur | modelde en çok %0,12 az | kart boş kalırsa kendisi bırakır |
| Hayalet izi seçeneği | kapalıyken Sade'nin programları bayt bayt aynı; açıkken desenli yerde resim bit bit seçeneksizle aynı; düz duvarda (`g-duz`, 3,00) ince ayrıntı ×0,978, sınır 0,98 | perdede iz %6,2 → 0,9; 24 sahnenin birinde arttı (`r-lamba`, %1,15 → 1,74) | **tutmadı:** Cronos'ta NR 5,5 → 6,6 ms, gerçek FPS 41,2 → 39,5 | dosyaları eksikse Sade çalışır; eski oyunlarda hiç devreye girmez |
| OpenNR 0.8.2 ve F5 düzeltmeleri | NR'nin iki düzeltmesi görüntüye dokunur: odaklı NR'nin kenarı, kişi korumasının ilk geçişi | yok | yük eklemiyor; oyunun tamponları daha kısa tutuluyor | çökmeler eski kodda üretildi, yenisinde yok (yazılımsal kart) |

## Kayıtlar (`4f4caf75` üstüne)

| Kayıt | Ne |
|---|---|
| `b6cb93a0` | SDR siyah geri alma: otomatik kural blok yerine piksele bakar |
| `8328c6e1` | Eski oyunlarda gecikmeyi azaltan seçenek (kapalı gelir) |
| `f2e444b1` | Menü: bölüm başlıkları da Türkçe |
| `fc022951` | Ekstrapolasyon: oyunun tam siyahı yanındaki koyudan parlak çıkmasın |
| `f7ac410b` | 2.1.19 dalı ve yeni testleri CI'da: siyah (dark219), eski oyun gecikmesi (latency219) [tests only] |
| `3947ec03` | SDR siyah geri alma: iki yeni dosya yoksa eski kurala dön, NR çalışmaya devam etsin |
| `4515dab9` | Görünüm geçişi: kapalı geçmişin yuvalarına kendi biçiminde yer tutucu bağla |
| `8f657415` | SDR siyah geri alma: gerçek geçişlerde bir kez, son geçişten sonra, oyunun kendi karesine göre [tests only] |
| `ec008bff` | dark219: Vulkan doğrulaması yalnız bu sürümün motorunu yargılasın |
| `27774563` | Eski oyunlarda gecikme: oyunun yeni karesi NR'nin kartı bırakacağı ana göre başlasın [tests only] |
| `8618033f` | present_skip: NR vuruşu her bekleyen kare için bir kez söylenmeli [tests only] |
| `00ae2c09` | Sade: figürün arkasından açılan yerde ağın geçmişi figürü göstermesin |
| `e5264774` | 2.1.19 test paketi: sürüm, oyuncu rehberi ve denetimler yayımlanan 2.1.18'e göre |
| `4a534628` | Sade'nin geçmişi: yalnız derinliğin gösterdiği yerde değişsin, kare yumuşatılmış olsun |
| `d933bd29` | Sade'nin geçmişi: yumuşatma 5x5, figürün kenarından her kontrastta en çok birkaç kod |
| `51478764` | Sade yayımlandığı gibi; hayalet izi düzeltmesi ayrı program ve ayrı kod (fast_sade 4) |
| `dd889455` | Menü: Sade için "Hayalet izini azalt (test)", kapalı gelir |
| `e5342d70` | 2.1.19 paketi: Sade'nin programları yayımlanan dosyalar, seçeneğin iki dosyası yeni |
| `1a4c3323` | Hayalet izini azalt: derinlik yerine hareket vektörleri; Cronos'ta da çalışır |
| `1257a63e` | Kurucu sınavı: Sade'nin iki programı artık yayımlanan dosyalar |
| `26862356` | Hayalet izini azalt: yalnız oyunun yükselticisine çizilen karelerde |
| `31a1d01d` | Rehber ve ipucu: oyunda ölçülmemiş iki söz düzeltildi |
| `ce9d8580` | Rehber: siyah düzeyi ayarının Türkçe adı ve yeri |
| `2ea14203` | acilis (kopru32): paket, gecikme seçeneği açıkken de baştan sona çalışsın |
| `798feb7f` | Eski oyunlarda geç başlatma: tahmine değil, kartın gerçekten başladığı ana göre |
| `d7b333e5` | Eski oyunlar: pencere, ayar yapısı, joystick ve ikinci pencere (OpenNR 0.8.2) |
| `57437546` | Çökme düzeltmeleri: Anti-Lag 2, iki Streamline dosyası, bırakılan yükseltici, bağdaştırıcı listesi (OpenNR 0.8.2) |
| `599cd58d` | NR: kişi korumasının ilk geçişi, yeni kaynak kodlaması, odaklı NR'nin kenarı, menüdeki ağ adı (OpenNR 0.8.2) |
| `26e935b8` | OpenFG 0.1.4 ve OpenSR 0.1.5 |
| `4fc56a78` | F5 0.1.44: oyunun tamponları boşuna tutulmuyor, D3D11 yükselticisine D3D12 kuyruğu verilmiyor |
| `4bf74a4f`, `1a75b9f8` | baseline217'nin yeni özeti; sınamalarda koşucunun Windows'u ve deponun adı |
| `d6025561` | Hayalet izi seçeneği yalnız NR'nin çevrede tek bir şey yaptığı yerde açılıyor |
| `5fd1730a` | Kılavuz |
| `cc942c2c`, `e1ccdf85` | Paket denetimi: yeni çalışma zamanlarının dosyaları tek tek, seçeneğin yeni programı; sade217'ye seçeneğin çalışması gereken bir sahne |
| `b6de8325` | Hayalet izi seçeneği ya hep ya hiç açılıyor; `renk-sahne` işinin süresi 50 → 90 dakika |

`00ae2c09`, `4a534628` ve `d933bd29` Sade'nin kendisini değiştiriyordu. `51478764` Sade'yi yayımlandığı hâline döndürdü; düzeltme o günden beri ayrı program ve kapalı seçenek.

Değişen dosyalar: `git diff --stat 4f4caf75 b6de8325` (110 dosya, +5.306 / −780).

## CI koşuları

| Koşu | Kayıt | Sonuç |
|---|---|---|
| 51656237617 | `f7ac410b` | kaldı: `testler`, `siyah219` (yeni testlerin düzeneği) |
| 51661780878 | `8f657415` | `siyah219` kaldı, gerisi yeni kayıtla iptal |
| 51664260439 | `27774563` | kaldı: `testler` (`present_skip` beklentisi), `renk-sahne (2160)` (aşağıda) |
| 51683025994 | `8618033f` | yeşil |
| 51697124893 | `e5264774` | kaldı: `testler`, `siyah219` (test düzeneği) |
| 51706312921 | `4a534628` | iptal (yerine `d933bd29`) |
| 51708483392 | `d933bd29` | yeşil, paket ve açılış dahil. İlk hayalet kuralını Sade'nin içinde taşır, **dağıtılmaz** |
| 51713811264 | `e5342d70` | iptal (yerine `1a4c3323`) |
| 51718012834 | `1a4c3323` | kaldı: `tam-paket`. Kurucu sınavı Sade'nin iki programının değişmesini bekliyordu, artık değişmiyorlar (`1257a63e`). Öbür 11 iş yeşil |
| 51726489991 | `31a1d01d` | iptal (yerine `ce9d8580`) |
| 51727033153 | `ce9d8580` | iptal (yerine `2ea14203`) |
| 51727847287 | `2ea14203` | yeşil, dördüncü denemede: **bu koşunun paketi dağıtılır**. `acilis (katman)` ilk ve üçüncü denemede 120 saniyelik süreye yetişmedi, ikinci ve dördüncüde geçti. Sebep GitHub'ın yavaş makineleri: 2.1.18 aynı makinede aynı sürede açılıyor ([acilis](acilis/SONUC.md)) |
| 51740140877 | araştırma dalı | iki paketin açılışı aynı makinede yan yana (yalnız ölçüm) |
| 51764613652 | araştırma dalı | kaldı: 0.8.2 sınamalarının kendi üç kusuru |
| 51765376655 | araştırma dalı | 0.8.2'nin sınamaları düzeltmeden önceki kodda: hepsi kırmızı (istenen) |
| 51766103395 | araştırma dalı | aynı sınamalar düzeltilmiş kodda: yeşil |
| 51764502480 | `4bf74a4f` | kaldı: `build`, `hareket` (sınamaların aynı kusurları) |
| 51769112270 | `1a75b9f8` | kaldı: `tam-paket` (OpenFG 0.1.4'ün 11 eksilen dosyası listede yoktu); öbür işlerin hepsi yeşil |
| 51775680967 | `5fd1730a` | iptal (yerine `cc942c2c`) |
| 51776101119 | `cc942c2c` | kaldı: `build` (seçeneğin yeni programının özeti), `testler` (sade217 seçeneğin eski sahnelerde bir şey yapmasını bekliyordu); kalanı iptal |
| 51778807004 | `e1ccdf85` | kaldı: `renk-sahne (2160)` 50 dakikalık iş süresinde kesildi, paket üretilmedi |
| 51786668369 | `b6de8325` | **bu koşunun paketi verildi.** Derleme, sınamalar, `tam-paket`, `acilis (sistem)` ve `acilis (kopru32)` yeşil. `acilis (katman)` ilk denemede iki DX11 açılışında 120 saniyeye yetişmedi, ikinci denemede geçti |

## Tutmayan ölçüler

Hiçbir sınır sonradan değişmedi.

- **Siyah:** gerçek geçişlerde basamak %10'a inecekti; 2 geçişte %19'a, 3 geçişte %79'a indi (3 geçişte siluette ağ 3-8 kodu 41'e kaldırıyor). İlk sınavda 4, ikinci sınavda 1 sınır (0,31'e karşı 0,30).
- **Ekstrapolasyon siyahı:** `hangar`'da iki, `waw-duraklat-2`'de bir sınır; hepsi siyaha bitişik pikseller.
- **F5 + onarım:** altı sınırın üçü. Öneri FidelityFX + onarım olarak kaldı.
- **Hayalet izi:** ilk kural (derinlik) sınavda kaldı ve Cronos'ta çalışmayacaktı, bırakıldı. İkinci kural iki sahnede izi yükseltiyordu, Mustafa bu hâliyle istemedi. Üçüncü hâl kaskın arkasındaki tonda kaldı (3,25, sınır 1,351). Dördüncü hâl 24 sahnenin birinde izi, birinde ince ayrıntıyı sınırın dışına çıkardı; ikisi de ölçünün oynaması içinde. Ayrıntılar [hayalet](hayalet/SONUC.md)'te.

## Yapılmayan testler

- RX 9070 XT'de gecikme ve görüntü karşılaştırması. FPS ve kart süresi için tek kayıt [oyun raporu](oyun-2026-12-25-aksam.md).
- Oyun: Black Flag Resynced, Space Marine ve BO2'de 2.1.19 çalışmadı. Denenen üç oyunda gecikme seçeneği ve OpenFG açılmadı.
- OpenFG'nin kendi kareleri: yazılımsal aygıtta çalışmıyor, yalnız gecikme yolu modellendi.
- F5'in 4K'daki kart yükü.

## Açık riskler

- Gecikme seçeneği: kart, NR bitmeden oyunun hiçbir işini yapmıyorsa modelde FPS %1,9'a kadar düşüyor. Mustafa'nın Call of Duty 2 günlüğü bunu dışlıyor, başka oyunlar için bilinmiyor.
- Hayalet izi seçeneği sınavı geçmedi ve pakette kapalı duruyor. Açılırsa NR'yi 1,1 ms uzatıyor (RX 9070 XT, 1705×960) ve oyun sırasında ilk açılışta oyun 1,66 saniye dondu.
- Hayalet izi seçeneği dokuz oyun resminin yedisinde hiç açılmadı, birinde neredeyse hiçbir şey değiştirmedi, birinde sınavda artış ölçüldü (sonradan bakınca ölçünün oynaması içinde). Kazancı düz ve kıvrımlı zeminde. Cronos'ta ne yapacağı oyunda görülür.
- 0.8.2'den gelen 24 değişiklik seçenek değil, hep açık. Hiçbiri gerçek kartta denenmedi. Bir oyun bozulursa 2.1.18'in kurucusu üstüne kurulunca geri dönülüyor (kurulum sınaması bunu deniyor).
- `acilis (katman)` yavaş makinede 120 saniyenin sınırında; 2.1.18 için de öyle. Süre değiştirilmedi.
- `renk-sahne (2160)`: `51664260439`'da bir kez GPU tabanlı doğrulama hatası çıktı, sonraki bütün koşularda yok. Nedeni bulunamadı.
- Bilinen, düzelmedi: çok koyu yüzeyde Sade'nin açık gri şeridi; ani ışıkta renk kayması; DX12'de kare üretimiyle ikinci takas zinciri.
