# 2.1.23 gerçek kare ölçümü

**Fiziksel sonuç · ÖLÇÜLMEDİ.** [189 hücre](matrix.csv) bir ölçüm planıdır. 168 temel hücrede 2560×1440, Silver Optimized Quality, Sade 2 ve 3, Original ve Full N, sabit ve hareketli kamera, FG kapalı ve ayrı XeMFG 2×/3× bulunuyor. Kalan 21 hücrede oyun başına 1080p Small ile Sade 1 ve Balanced Cinema, 2160p Silver ile tek gerçek geçiş, 1440p Silver Optimized ile Ekstrapolasyon var. Tek geçişte 1 değeri gerçek geçiş sayısıdır. Yalnız doğrulanmış destek dışı birleşim gerekçesiyle uygulanamaz sayılabilir. `XeFG 3x` laboratuvarın sabit çarpan etiketidir.

| Oyun | Hücre | Hedef | Durum |
|---|---|---|---|
| Call of Duty 2 | 1–27 | Pencere, asker, çözünürlük değişimi | ÖLÇÜLMEDİ |
| World at War | 28–54 | [Derinliksiz asker ve patlama](world-at-war.json) | ÖLÇÜLMEDİ |
| Black Ops 2 | 55–81 | Silah ve nişangâh, hızlı kamera | ÖLÇÜLMEDİ |
| Black Flag Resynced | 82–108 | [Saç, deniz, yelken, odaklı geçiş](black-flag.json) | ÖLÇÜLMEDİ |
| The Witcher 3 | 109–135 | Saç, dal, güneş, hareketli arka plan | ÖLÇÜLMEDİ |
| Cronos | 136–162 | [Koyu duvar, parlak ışık, kamera duruşu](cronos.json) | ÖLÇÜLMEDİ |
| Resident Evil 9 | 163–189 | Ten, saç, pozlama ve yansıma | ÖLÇÜLMEDİ |

API, mimari, gerçek derinlik, NR noktası, etkin FG ve kullanıcı ayarları hiçbir oyun için varsayılmadı. Örnek JSON’lar hedef profillerdir. Yeni veri gelmeden `null` alanlar doldurulmaz. Gerçek kamera rotası ve başlangıç geçmişi doğrulanmadan hücre tamamlanamaz. Geçişler, soğuk açılış ve önbellekli açılış, kararlı performans penceresinden ayrılmalı.

## Araç ve kimlik

[measure223.py](../../../tests/lab222/fps/measure223.py), [mevcut ölçüm aracının](../../../tests/lab222/fps/README.md) `measure_run`, `trace`, `coverage`, `compare`, `critical` ve `assess` işlevlerini kullanır. Tarihsel d0cff78/61846f3 planı 2.1.23’e uygulanmaz. 2.1.22 için kaynak `63312fbb6eed0e4ce8f803119dc171c88f5ac9be`. Doğrulanmış ZIP (392057798 bayt, SHA-256 `5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759`) içinden yeniden okunan `OptiScaler.dll` ve `MochizukiNrRuntime.dll` özetleri sırasıyla `55b94fa4fd2169576a98a8f333426c404673ed09457b869e372a6688e8a0511b` ve `93fc675b455c08ec24f3d23d6461a54ef9934216a76e3d6962628eeea16badc2`. Aday kaydı, iki aday ikilisi, kullanılan model ve profil için bağımsız kimlik gerekir. Aynı `OptiScaler.dll` yeni ürün gibi sunulamaz. Ürün veya test aracının kimliği değişirse yeniden ölçülür.

## Tekrar

Python 3.11+ ve standart kitaplıkla, depo kökünde çalışır. Gerçek CSV kaydı ayrıca Windows ve PresentMon 2.3.1 gerektirir. Çıktı dizini her hücre ve araştırma için ayrı tutulur. Bu betik oyuna bağlanmaz ve kullanıcı INI’sine yazmaz.

```sh
cd tests/lab222/fps
python3 -IB test_measure.py
python3 -IB test_measure223.py
python3 -IB measure223.py matrix > cells.csv
python3 -IB measure223.py template 142 total > cell.json
python3 -IB measure223.py plan cell.json > runs.json
python3 -IB measure223.py analyze runs.json > report.json
```

`template` ile `plan` arasında laboratuvar sistemi ölçülmüş makine, rota ve etkin ayar alanlarını tamamlar. Çalışan kart, sürücü, güç/saat ve sıcaklık denetimi, derleyici, etkin API, mimari, yükseltme, transfer, gerçek NR boyutu ve konumu, sınır, VSync, gecikme tercihi, kayıt/tohum ve kamera aynı kalır. `halo` etkin menü tercihi olarak `off`, `bright`, `dual` veya `dual+fallback` alır. `ghost503` ve `boiling` etkin iş yükünü belirtir. Profil özeti karşılaştırmada değişen anahtarlar dışında ortak ayarları tanımlar. Karşılaştırma planı ve ikili özetleri kayıttan önce sabitlenir.

| Araştırma | Eşler |
|---|---|
| `total` | R0 yayımlanmış ayarlar → K3 birlikte aday |
| `halo` | Aynı geliştirme ikilisinde K0 düzeltme etkisiz → K1 yalnız düzeltme |
| `off` | R1 korumasız → R0 etkin, iki koşu da referansta |
| `probe` | K3 ek profil çıkarımı kapalı → K3 açık |
| `filters` | Aynı K3 ve hale seçimiyle A kapalı, B yalnız #503, C yalnız Boiling 0,20, D ikisi açık. B−A, D−C, C−A, D−B süreleri ayrı hesaplanır. |

Her araştırma beş eş, ileri/ters sıra ve her kolun kendi `_aa` tekrarını kullanır. Ek ölçüm yok. Gerçek derinliği bulunmayan rota `real_depth=false` ve etkin `ghost503=false` ile ölçülebilir. Bu yolda #503 maliyeti hesaplanamaz. E kullanılmaz. K0/K1/K3 yalnız gerçek, kimliği doğrulanmış, ilgili yolu çalıştıran test ikilileriyle ölçülebilir. Şablonun bulunması bu ikililerin hazır olduğu anlamına gelmez.

## Kanıt sözleşmesi

`plan` her koşu için ayrı CSV ve JSON yolu üretir. Her koşuda kararlı ısınma, 3 saniye ön süre ve 90 saniye ölçüm uygulanır. Her CSV [kaynak laboratuvarın PresentMon adımı](../../../tests/lab222/fps/README.md) ile kaydedilir. Örneğin `python -IB measure.py capture PresentMon-2.3.1-x64.exe 4120 1-R0.csv` gerçek PID’ye göre uyarlanır. `runs.json` ölçülen `temperature_c`, `recurring_new_latency`, PID, frekans, pencere ve mevcut laboratuvarın diğer alanlarını bekler. `proof` belgesi şu eklerle aynı şema 2’yi izler.

* Koşu düzeyinde `context`, `instrumented`, `variant`, `dll_sha256`, `runtime_sha256`, `halo`, `settle_seconds`, `capture_seconds` ölçümden bağımsız doğrulanır. Araç kaynağın güvenilirliğini kendi başına kanıtlayamaz.
* Her gerçek girdide `model`, `model_sha256`, `quality`, `method`, `power`, `profile`, `work_extent`, `depth`, `instrumented`, `variant`, `halo`, `executed_path` (`off`, `bright` veya `dual`), `halo_executed`, `correction_enabled`, `current`, `nr_history_ready`, `on_time`, `fallback_reason` gerekir. Sonuncusu geri dönüş olmadığında null’dır. `correction_enabled` K1 ve K3’te koruma açıksa doğru olmalıdır. #503 açıkken `block503` yalnız `1x1` olabilir. Yapay derinlik geçerli sayılmaz.
* Her gerçek aralıkta dış gözlemci `nr_completed=true` ve benzersiz `result_id` ile o girdi için tamamlanan sonucu doğrular. `generated_ids` sağlayıcının gerçekten ürettiği ayrı ara karelerin kimliklerini, `present_ids` o aralıktaki her Present kimliğini sırayla içerir. FG kapalıysa ilk liste boş, ikinci liste tek öğelidir. Kimlikler pozitif tam sayıdır. Aynı türdeki kimlik bir pencerede tekrar kullanılamaz. Sunum kimlikleri artmalıdır. CSV’de PresentID varsa doğrulanır. Alan yoksa bağımsız iz yine zorunludur. Bellek adresi veya sonradan üretilen sıra numarası kullanılamaz. Tek eksik ekran süresi, aynı kaydın tüm kollarda tekrarlanması halinde bile kabulü engeller.
* Profilli koşulda her kare için `cpu_ms`, `gpu_ms`, `halo_gpu_ms` gereklidir. Etkin filtrede sıfır süre geçersizdir. Bağımsız fiziksel gecikme varsa `latency_verified=true`, dış kayıtta `latency_method=optical`, her girdide `input_to_display_ms` gerekir. Yoksa doğrulama false kalır ve donanım kararı geçmez. Ayrı bağımsız araç kanıtı olmadan bayraklar işaretlenmez. Görüntü yakalama ayrı koşudur.
* Gerçek ve gösterilen aralıkların P95, P99, P99.9, en yavaş %1 ve %0,1 hızları, en uzun süre, 33,3/50/100 ms üzeri sayıları ve önceki dokuz aralığın ortancasının iki katını aşan sıçramalar verilir. İki veya daha çok eşte artan olay, tekrarlanan ek gecikme, pozitif gecikme farkının tek taraflı %95 alt sınırı veya doğrulanmamış üretim kabulü önler.
* Student üst sınırları gerçek, üretim dahil, sunum ve gösterim FPS’sinde %1, P99 ve en yavaş %1’de %2. Üretim ve gösterim oranları ayrıca kendi A/A gürültüsünü aşamaz. Sabit 3×, 2× ile aynı kapsama koşulunda aralık başına iki ara kare ister. %99 fırsat ve en fazla iki ardışık eksik sınırı korunur. Belgelenmemiş tek eksik üretim de reddedilir. Ölçüm sınırın altındayken güven aralığı sınırı keserse sonuç belirsiz kalır.
* Geçersiz dosya veya eksik kimlik için çıkış 1, engellenen hücre için 2, sınırlar içindeki hücre için 0. Sentetik kanıt hiçbir durumda `hardware_accepted=true` vermez. Tek hücre oyun veya sürüm kabulü sağlamaz.

[Sentetik yazılım sınamaları](checks.txt) yanlış zaman, model, kaynak ve ikili, eksik veya tekrarlı girdi, geç kalan çıktı, devre dışı koruma, NaN/Inf, yanlış 3× üretim sayısı, sıra, kopya CSV, ek gecikme ve ortalama %1 altındayken sınırı aşan güven aralığını denetler. İlk sentetik değişken hızlı kontrolde tam sayı aralıklarını biriktirmek pencere sonunu bozdu. Ölçer bunu reddetti. Kontrol verisinin damgaları mutlak kaynaktan hesaplandı ve aynı ret kuralı korundu.

## Ek karşı örnekler

[İlk deneme](checks-before.txt) aynı ölçümün oturum adı ve satır sonları değiştirilerek yeniden girilmesini, tüm kollarda aynı tek gösterim kaybını, yinelenen veya eksik NR, ara kare ve sunum kimliklerini yakalayamadı. On kusurlu girdinin hepsi [güncel denemede](checks.txt) reddedildi. Bu düzeltme yalnız analiz aracındadır. Beş eşin dördü aynı, sonuncusu 180’e karşı 176 gerçek kare olan örnekte ortalama kayıp yaklaşık %0,444, tek taraflı %95 üst sınırı yaklaşık %1,392 oldu. İstenen karar **BELİRSİZ** olarak doğrulandı. Bu değerler yapay saatli sınama verisidir.

## Kararlılık adayını ayrı ölçme

Hale deneyleri ürün yoluna taşınmadığında etkin K3 varmış gibi kayıt yapılamaz. Bu durumda yayımlanmış korumayı aynen kullanan K2 için aşağıdaki üç araştırma kullanılabilir. Bunlar yalnız kararlılık değişikliğinin maliyetini ve aynı üründeki denetimlerin etkisini ölçer. `total`, `halo`, `probe` veya `filters` sonuçlarına aktarılamaz.

| Araştırma | Karşılaştırma |
|---|---|
| `stability` | R0 → K2 |
| `stability-probe` | K2 ölçüm ekleri kapalı → K2 ölçüm ekleri açık |
| `stability-filters` | K2 üzerinde aynı A, B, C, D kolları. Gerçek derinlik ve Silver Optimized zorunlu. |

[Black Flag K2 şablonu](black-flag-stability.json) `python3 -IB measure223.py template 85 stability` ile üretilir. K2’de eski koruma açıkken `halo_executed=true` ve `correction_enabled=false` gerekir. Tüm çalışmalarda şablondaki boş alanlar ve kimlikler bağımsız oturum verisi gerektirir.

Kararlılık ve hale ölçümlerinde, kayıt sırasını bildiren etiketlere ek olarak gerçek QPC aralıkları da tek makinede ileri zamanlı ve aynı frekansta olmalı. Önceki pencerenin sonu ile yenisinin ilk karesi arasında en az üç saniye bulunmalı. Optik gecikme örneklerinin her biri pozitif olmalı. A/A ve aynı korumalı A/B ölçümlerinde yol kümesi ve yol başına gerçek kare payı korunmalı. Eşit uzunlukta tam sayı eşitliği, farklı uzunlukta kısa koşunun tek karelik yuvarlama payı aranır. Örneğin 179 çift taraflı ve bir parlak çağrının yer değiştirmesi, uygulanan yolların ikisi de günlükte görünse bile geçmez.

Donanımda `model_sha256` doğrudan [çekirdeğin açtığı](../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp#L2750) ağırlık dosyasını tanımlar. [Standart arşivler](../paket/inputs.txt) ve [hazırlanan Silver Optimized](../optimized/README.md) bağımsız olarak sabitlendi. `Silver Optimized` için `aco-cache/r4-silver.nrb`, `Silver` için `dlssnr.bin`, `Small` için `dlssnr-small.bin` özeti zorunludur. Menü adı tek başına yeterli değildir.

[İkinci kırmızı kontrol](review-red.txt) eski analiz aracıyla 10 kusurlu durumu kaçırdı. Dört zaman sırası veya saat, üç yanlış ağırlık, iki iş yükü ve bir sıfır gecikme örneği vardı. Ayrıca üç K2 planı henüz tanımlı değildi. [Bu aşamadaki 13 test](review-green.txt) eski kapsamı ve bu ekleri geçti. Üç K2 çalışmasında da komut satırı geçerli sentetik veri için 0, gecikme doğrulanmadığında 2 ve ters zaman sırasında 1 döndürdü. [Önceki 14 test](review-lab.txt) ile [gerçek kare okuyucusunun 20 olumsuz yapay kontrolü](review-frames.txt) de geçti. [SHA-256 eşlemesi](review-identities.txt) aynı koşulda kullanılan kaynakları gösterir. Fiziksel sonuç **ÖLÇÜLMEDİ**.

## Kayıt sınırları ve kayıp süre örnekleri

[Önceki ölçer](window-red-hashes.txt) · [Dört kaçan hata](window-red.txt) · [Son ölçer](window-green-hashes.txt) · [15 test](window-green.txt)

Debian 13 x86-64 ve Python 3.12.14 ile gerçek oyun verisi olmadan sınandı. İlk yalıtılmış klasörde eski laboratuvarın JSON şablonları eksikti. Aynı kaynaklardan tamamlandıktan sonra `a3450277e93e2dac44de3e3a7050d3bc60272aad` içindeki ölçer, 90 saniye etiketli 89,1 ve 90,9 saniyelik iki kaydı kabul etti. Her kayıtta 900 tam aralık vardı. Tek bir CPU veya GPU örneği sıfırken de ortanca pozitif kaldığından ölçüm kabul ediliyordu.

PresentMon 3 saniye ön süreden sonra 90 saniye kayıt alır. FPS için ilk ve son uygulama damgası arasındaki tam aralıklar sayılır. Eski aracın en fazla bir saniye sapma kuralı korunur. Ek olarak 90 saniyeden fark, ilk ve son tam aralığın toplamını aşamaz. Böylece çok sayıda eksik aralığı kaydın iki ucundaki kısmi sürelerle açıklamak mümkün olmaz. Örnekte iki uç toplamı 89,1 saniyelik kayıtta 198 ms, 90,9 saniyelik kayıtta 202 ms’dir. İki kayıt da 900 ms saptığı için reddedildi. 89,9 ve 90,0 saniyelik iki denetim geçti. Bu işlem ölçüm zamanını değiştirmez ve kısmi kare eklemez. Profilli koşulda tek bir eksik CPU veya GPU süresi de artık geçemez.

İki yeni testi ayrı çalıştırmak için `python3 -IB tests/lab222/fps/test_measure223.py Tests.test_capture_edge_intervals Tests.test_missing_instrument_samples -v`. Eski ölçerde dört hata ve çıkış 1, son ölçerde tüm grupta çıkış 0. Kayıtlarda geçici klasör yolu ve satır sonu boşlukları çıkarıldı.

## Uzayan gecikmeler ve etkin filtre doğrulaması

[Önceki ölçer](accept-red-hashes.txt) · [38 başarısız alt denetim](accept-red.txt) · [Güncel ölçer](accept-green-hashes.txt) · [24 test](accept-green.txt) · [Eski 14 test](accept-legacy.txt) · [Komut satırı karşılaştırması](accept-cli.json) · [Şablonlar](accept-templates.txt)

Debian 13 x86-64, Python 3.12.14. Önceki kaynak `54a307144f9ac65426ef65e5825492760820d3d5`. Yeni testlerin dokuzu önce eski ölçerde çalıştırıldı. 38 alt denetim başarısız oldu. Bunlar bozuk kaydın atlanmasını ve rapordaki eksik alanları içeriyor. Ölçer güncellenince tüm 24 test, ayrıca değiştirilmemiş eski laboratuvarın 14 testi geçti. 189 hücrelik tablo ve dört hazırlık dosyası bayt bayt eşleşti. Bütün zamanlar yapay. Bu deneyler bir oyunda gecikme veya FPS sonucu vermez.

| Yapay girdi | Önceki karar | Yeni karar |
|---|---|---|
| Adayda her onuncu girdi 10 ms yerine 70 ms | GEÇTİ | KALDI |
| Her on girdide bir 12 ms ve bir 8 ms, kalanlar 10 ms | GEÇTİ | KALDI |
| Her iki sürümün A/A tekrarlarında 1 ms artış | GEÇTİ | BELİRSİZ |
| A/B/C/D, eksiksiz kayıtlar | GEÇTİ | GEÇTİ |
| C’de hareket girdisi yok | GEÇTİ | Geçersiz girdi, çıkış 1 |
| C’de Boiling uygulanmış görünüyor, doğrulanmış piksel etkisi yok | GEÇTİ | BELİRSİZ |
| Tek geçişte her kareye iki ağ çağrısı | GEÇTİ | Geçersiz girdi, çıkış 1 |

Örneklerde beş eş, A/A tekrarları, 3 saniye ön süre ve 90 saniyede 180 sentetik gerçek kare var. Hücre 3 için sabit XeMFG 3×, hücre 26 için FG kapalı. Tek geçişte kare başına bir gerçek ağ çağrısı gerekiyor. `work_extent` etkin ağ boyutudur. İki pozitif tamsayı ve aralarında x, X veya × kullanılır. Örneğin `1856x1152`. Gösterim boyutuyla aynı olması gerekmez.

İlk örnekte iki ortanca da 10 ms ve gerçek FPS kaybı sıfır. Adayda P95 10 ms’den 70 ms’ye, 50 ms üzeri girdi sayısı her turda sıfırdan 18’e çıkıyor. İkinci örnekte ortalama ve ortanca eşit, P95 ise 2 ms daha yüksek. Artık ortalama, ortanca, P95, P99 ve P99,9 için tur bazında aday eksi referans farkları ve tek taraflı %95 Student sınırları ayrı tutulur. Bunlar her ölçü için ayrı sınırlardır. Pozitif alt sınır veya en az iki eşte artan 33,3/50/100 ms üzeri girdi ya da sıçrama oranı ret nedenidir. İki A/A tekrar grubu ayrı incelenir. Aynı sürümün tekrarlarında sıfırı dışlayan kayma tek başına **BELİRSİZ** sonucunu verir. Gürültü, her kol ve ölçü için mutlak farkların ortalamasıyla raporlanır. Gerçek FPS ve sunum kapıları korunur.

Kare düzeyinde ayrıca ölçülebilen `input_ms`, `simulation_ms`, `queue_ms` ve `present_ms` süreleri ayrı girilebilir. Her alan bir koşunun tamamında sonlu ve negatif olmayan sürelerden oluşmalı veya tümüyle atlanmalıdır. Doğrulanmış sıfır kuyruk beklemesi geçerlidir. Profilli GPU süresiyle birlikte `latency_parts` bunları raporlar. Ölçülmeyenler `missing` listesinde kalır. Çakışabilen parçalar toplanmaz. Bağımsız fiziksel gecikme olmadan donanım kabulü verilmez.

### Boiling için ek kare kaydı

[BoilFilter.h](../../../OptiScaler/dlssnr/amd/BoilFilter.h#L369) hareket yokken veya kuyruk hazır olmadığında geri dönebilir. C kolunda #503 kaydı olmaz. D’de iki filtre aynı komut listesini paylaşabilir. Etkin güç veya toplu süre tek başına bağımsız Boiling çalışmasını kanıtlamaz. Güç sıfırdan büyükse her karede dış gözlemcinin `boil` nesnesi gerekir. Kapalıyken bu nesne gönderilmez.

```json
{
  "motion": true,
  "eligible": true,
  "recorded": true,
  "history": true,
  "submitted": 137,
  "completed": 137,
  "completed_qpc": 112345678,
  "changed_pixels": 9
}
```

Hareket, uygunluk ve komut kaydı gerçek olmalı. Çit değeri aynı pencerede artar. Tamamlanma gözlemi girdiden erken olamaz, gelecekteki kareyi kapsayamaz ve önceki gözleme göre geriye gidemez. D’de iki filtre de kaydedildiyse gönderim değeri eşleşmelidir. Derinlik sayısı ayrı raporlanır. Boiling tek başına derinliksiz yolda da sınanabilir.

Geçmişsiz kare yalnız `reason` değeri `cut` veya `rebuild` ise ve `reset_event` alanı dış kaydın `boil_reset_events` dizisinde benzersiz bir olaya bağlanmışsa kabul edilebilir. Olayda aynı `event`, `reason`, `input_id` ve kare aralığında `qpc` gerekir. #503’teki en az %99 geçmiş ve en çok art arda iki kayıp burada da denetlenir. Boiling iki kolda etkinken adayın geçmiş kapsaması düşemez. `changed_pixels` ayrı görüntü ölçümünde bu filtrenin girişi ile çıkışı arasındaki değişimi gösterir. Örneklenmeyen karede boş kalabilir. Geçmişsiz kareye değişim yazılamaz. Hiçbir karede pozitif etki kanıtlanmazsa filtreye ilişkin karar bekler.

### Tekrar

```sh
python3 -IB tests/lab222/fps/test_measure223.py -v
python3 -IB tests/lab222/fps/test_measure.py
```

Önceki ölçer için yeni test dosyasını geçici kopyada aynı adla kullanın. Aynı dizinde eski `measure.py`, `measure223.py`, `empty.json` ve `reference.json` bulunmalıdır. Şu dokuz denetimin o sürümde beklenen çıkışı 1, güncel ölçerde 0. Ham test günlüklerinde geçici klasör adı ve satır sonu boşlukları kaldırıldı.

```sh
python3 -IB test_measure223.py -v \
  Tests.test_latency_tail Tests.test_latency_balanced_mean Tests.test_single_network_call \
  Tests.test_work_extent Tests.test_boiling_proof Tests.test_boiling_history_and_activity \
  Tests.test_boiling_shared_fence Tests.test_latency_components Tests.test_latency_aa_drift
```
