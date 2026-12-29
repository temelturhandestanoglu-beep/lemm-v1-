# #503 için fiziksel ölçüm

Bu dizinde fiziksel koşu sonucu yoktur. `empty.json` boş kayıt şemasıdır. `reference.json` değişiklik öncesi kaynakları sabitler. `measure.py` Python 3.9+ standart kitaplığını kullanır. Windows kayıt adımı ayrıca PresentMon 2.3.1 gerektirir. Bu dosyalar ürünle yüklenmez.

## Hazırlık

Her hücreyi kendi klasöründe ölçün. İlk hedef Cronos, RX 9070 XT, Silver Optimized, Sade 2,00 ve 2560×1440. Önce FG kapalı, sonra XeFG 2×, ardından 3840×2160 deneyin. CPU ve GPU sınırındaki sahneleri, farklı NR noktalarını ve farklı rotaları ayırın. Gerçek derinliği olmayan CoD2 gibi bir koşu yalnız olumsuz kontroldür. FPS limiti farkı maskeliyorsa limitin kaldırıldığı ayrı bir test profiliyle tekrarlayın. Asıl profilin sınırını ve gecikmesini değiştirmeyin.

`empty.json` dosyasını `cell.json` olarak kopyalayın. `candidate_sha` alanına ürünün 40 haneli SHA’sını, `context` alanlarına makine ve sahne kimliklerini yazın. `hardware` ve `real_depth` yalnız doğrulanmışsa true, `nr_path` SR veya Present, `model` Silver Optimized, `sade` 2, `fg` değerleri `off`, `XeFG 2x` veya ayrı dinamik kontrol için `XeFG dynamic`, `cpu_or_gpu_bound` CPU veya GPU, `vsync` true veya false, `fps_limit` sayısal olmalı. Sınırsız için 0 kullanın. İki filtre A’ya sabitlenmiş profilin SHA-256 değerini `run` yazdırır. Model dosyası için PowerShell’de `(Get-FileHash -Algorithm SHA256 .\model.onnx).Hash.ToLower()` kullanılabilir.

Aşağıdaki örnekler bu dizinde Windows komut istemi içindir. Bir hücrede eşlenmiş tur sayısı en az beştir. Birbirini izleyen turlarda sıra ters çevrilir. Her iki turdan sonra başlangıç noktası kayar. Ek tur sayısını ve karar yöntemini ilk ölçüm öncesinde sabitleyin. Sonuç sınırda kalırsa belirsiz olarak raporlayın.

```bat
python -X utf8 -IB measure.py plan cell.json --pairs 5 > runs.json
python -X utf8 -IB measure.py run "D:\Test\OptiScaler.ini" B "D:\Test\Game.exe"
```

`old` her zaman `d0cff78`, `rev` inceleme kaydı `61846f32`, `new` adaydır. İlgili sürümü ayrı test kurulumunda çalıştırın. A iki filtre kapalı, B yalnız #503, C yalnız Boiling 0,20, D her ikisi açık. A2, A’nın tekrarıdır. `plain` ek GPU/CPU profil kaydı kapalı kontroldür. PresentMon her koşuda aynı şekilde açık kalır. Yalnız ayrı bir laboratuvar uygulaması varsa `plan --experiment` ile E karşılaştırmasını ekleyin. E ürün INI’sinde seçilemez. WARP çıktısı bu şemaya fiziksel koşu olarak girilemez.

`run` yalnız [DlssNr] içindeki iki filtre anahtarını geçici değiştirir. Oyun kapanınca veya komut hata verince özgün dosyayı bayt düzeyinde geri yükler. Oyun sırasında kaydedilen başka ayarlar da bu test kopyasından silinir. İstemci hemen kapanıyorsa oyun komutunu yazmayın, oyunu elle başlatıp kapattıktan sonra Enter’a basın. Kesinti sonrası oyun kapalıyken `python -IB measure.py restore "D:\Test\OptiScaler.ini"` kullanın. Mevcut `.fps222.bak` ile yeni koşu başlamaz.

## Kayıt ve analiz

İlk geçerli model çıktısını ve kararlı geçmişi doğrulayın. Aynı kayıt noktasında aynı gürültü tohumu, kamera rotası ve başlangıç geçmişiyle ikinci komut isteminde kayda başlayın. PID ve dosya adlarını her koşuya göre değiştirin. `capture` üç saniye bekler, 90 saniye kaydeder ve QPC frekansını yazdırır.

```bat
python -X utf8 -IB measure.py capture PresentMon-2.3.1-x64.exe 4120 newB-1.csv
python -X utf8 -IB measure.py trace newB-1.csv 4120 10000000 "XeFG 2x"
python -X utf8 -IB measure.py trace newB-1.csv 4120 10000000 "XeFG 2x" --proof newB-1.json
python -X utf8 -IB measure.py log newB-1.log
python -X utf8 -IB measure.py analyze runs.json > report.json
python -IB test_measure.py
```

`capture` yalnız PresentMon CSV’sini oluşturur. `trace` tek sunum zincirini denetler. `--proof` olmadan yalnız görülen satırları sayabilir. `log`, iki seyrek komut sayacı arasındaki değişimi verir. Kapsamı ispatlamak için `analyze` ayrıca dış laboratuvar kaynağından tam pencere ve kare kanıtı ister. Oyun içi sayaç, `log` veya bir zaman damgası özeti bu dosyanın yerini tutmaz. Kaynak yoksa onay verilemez. Oyuna ek bekleme, sürekli sorgu, dosya yazımı veya zorunlu geri okuma eklemeyin.

### Şema 2

`runs.json` içinde her tur için ayrı `csv` ve `proof` yolları kullanın. Yollar kayıt dosyasının dizinine göredir. Gerçek PID ile QPC frekansını girin. Koşunun başında bağlamı bağımsız doğrulayın. Aynı rotayı ve kılavuzları kullanın. Silver yerine standart ağa dönen, gücü veya çarpanı değişen turu tekrarlayın. `app_clock_verified` için Application zamanlarını bağımsız gerçek kare kaynağıyla eşleştirin. `image_verified` aynı ayardaki eski ve yeni piksel, alfa ve geçmiş karşılaştırmasını gerektirir. XeLL veya SDK onayı tek başına `latency_verified` kanıtı değildir.

Her turda `window` alanını doldurun. `proof` dosyasına da aynı nesneyi, dış ölçümden bağımsız olarak doğrulayarak yazın.

| Alan | Tanım |
|---|---|
| `sha` | İlgili çalıştırılabilir dosyanın kaynak kaydı. Her etiket için `plan` sabitler. |
| `session`, `path`, `nr_position`, `generation` | Oturumu ayıran metin, SR veya Present, bağlamdaki konum ve pozitif nesil numarası. Kimlik yeniden başlıyorsa koşuları birleştirmeyin. |
| `pid`, `swap_chain`, `qpc_hz` | PID, `trace` tarafından döndürülen küçük harfli onaltılık zincir adresi ve tam sayı QPC frekansı. |
| `first_qpc`, `end_qpc` | İlk ve son Application damgası. İlk dahil, son hariç. |
| `fence_id` | Mevcut tamamlanma sinyalinin hangi kuyruk ve fence nesnesine ait olduğunu belirleyen oturum içi metin. Biletler başka bir fence ile karşılaştırılamaz. |

Dış gözlemci `proof` JSON’una `schema=2`, `kind`, `window`, `boiling` (0 veya 0.2), `ghost503` (bool) ve `frames` dizisini yazar. Sentetik testler için `kind=synthetic` ve `context.hardware=false` zorunludur. Fiziksel ölçüm için ikisi de donanım türünü göstermelidir (`hardware` ve `true`). Bu beyanları kart, oyun ve bağımsız kaynak kaydıyla doğrulamak ölçümü yapanın sorumluluğundadır. Araç bu kaynaklara kendiliğinden erişmez. Geçerli bir sentetik kontrolün bile `hardware_accepted` alanı false olur.

`frames` tam olarak her gerçek aralığa bir kayıt içerir. Periyodik özetleri aralara çoğaltmayın. Bir kaydın kapsamını dosyadaki `window` belirler. Tekrarlanan kapsam alanları aynı olmalıdır. Son Application’ın ardındaki tam ölçülemeyen aralık için kayıt eklemeyin.

| Kare alanı | Kanıt |
|---|---|
| `qpc`, `input_id`, `source_id` | İlgili Application QPC, oturumdaki ardışık gerçek girdi kimliği ve bu iş için doğrulanmış model kaynağı. Sade 2,00 koşusunda kaynak güncel olmalıdır. |
| `network_calls`, `boiling` | Gerçek ağ çağrısı sayısı ve uygulanan Boiling gücü. Bir yüzey işaretçisi veya başarılı komut kaydı model çağrısı sayılmaz. |
| `generated` | Sağlayıcının gerçekten ürettiği ara kare sayısı. FG etkinken zorunludur. Sunuma ulaşmayan kare, Presented sayısına eklenmez. |
| `target_extra`, `skip` | `XeFG dynamic` durumunda SDK’nın o aralık için verdiği ek kare hedefini belirtin. Bilinçli atlamada `skip` nesnesinin `reason` değeri `cut` veya `transition`, `event` değeri doğrulanabilir sağlayıcı olay kimliğidir. Normal karede `skip` yoktur. |
| `depth`, `eligible`, `silver`, `recorded`, `history`, `with_boil` | #503 açıldığında gerçek derinlik, uygunluk, bu işe Silver onayı, #503 komutunun kaydı, kullanılabilir geçmiş ve aynı işte Boiling uygulandığı ayrı bool değerleridir. |
| `reason`, `reset_event` | #503 geçmişi varsa `reason=null`. Aksi halde `blocked`, `unconfirmed`, `declined`, `cut`, `gap`, `setting` veya `rebuild`. Yalnız kanıtlı kesme veya geçişte `cut` ya da `rebuild` ve olay kimliği `reset_event` ile geçmiş kaybı gerekçelendirilebilir. Bu bilgi FG atlamasını otomatik olarak doğrulamaz. |
| `submitted`, `completed`, `completed_qpc` | #503 komut listesinin gerçek gönderimden sonra işaretlenen fence değeri, aynı fence’in gözlenen değeri ve gözlemin QPC’si. İş yoksa üçü de 0. Sayaçlar değil, o işin biletleridir. |
| `changed_pixels` | Tamamlanan #503 işine bağlanan değişmiş piksel sayısı. Geçmiş yoksa değişim olamaz. Görüntü örneği olmayan karede null olabilir. Uygun hareketli rotada en az bir doğrulanmış değişim gerekir. |

`submitted` iş başına artar. Boiling veya diğer işlemler de aynı fence’i kullanabildiği için aradaki biletleri #503 saymayın. Her kaydedilmiş #503 için gönderim ve aynı fence’te en az gönderilen değere ulaşan gözlem gerekir. Aygıt kaybı değeri, ters giden fence ve henüz başlamamış bir girdiyi tamamlayan gözlem reddedilir. Mevcut bir gözlem birden çok işi doğrulayabilir. Pencereye girmeden önce gönderilen iş sayılmaz. Penceredeki işin sonradan gelen doğrulaması `completed_after_end` içinde görünür. Henüz doğrulanamayan son işi tamamlanmış varsaymayın. Dış gözlemci mevcut sonucu beklemeden okuyamıyorsa o tur için kanıt eksiktir.

#503 etkin ve ayrıntılı ölçüm açıkken `counters` içinde yalnız `SR` veya `Present` anahtarı bulunur. Pencere boyunca sayılan `calls`, altı bool alanın toplamları ve yedi geçmiş nedeni, kare kayıtlarıyla eşleşmelidir. Eski `old` kaydı yedi nedeni günlükte yazmaz. Bu durumda nedenleri dış kare kanıtından alın. Kapalı koşuda sayaçları null bırakın. `plain` koşuları da gerçek yükün ve üretimin eşliğini dışarıdan doğrulamak için kare kaydı gerektirir. Ek CPU/GPU profil zamanlamaları bu koşulda kullanılmaz.

`telemetry` içinde `network_calls`, `submitted_503`, `completed_503` ve `changed_pixels` aynı pencerenin bağımsız toplamlarıdır. Başlangıçta kurulum ve ilk tahsis sürelerini sıcak CPU kayıt ortalamasından ayırın. GPU aralıklarını aynı kuyrukta bitmiş işlerden alın. `warm_filter_gpu_ms` iki filtrenin toplamı, `warm_503_gpu_ms` yalnız bağımsız #503, `warm_nr_gpu_ms` tüm zincirdir. #503 kapalıyken veya birleşikken ayrı zamanı null bırakın. Tepe belleği gerçek karttan ölçün. Bilinmeyen süre ve toplamları sıfır yazmayın.

### Ölçümden önce sabitlenen kararlar

- Tek PID, sunum zinciri, katman ve görüntü kaynağı beklenir. Application saati artmalıdır. Aynı Application’a ait üretilmiş kare onun QPC değerini paylaşabilir. Sunum kimliği varsa sıra ve tekrar denetlenir. Yalnız geçerli pozitif `DisplayedTime` gösterim kanıtıdır. `NA` satırı sunulmuştur, gösterimi doğrulanmamıştır. Bu değerler giriş gecikmesi ölçmez.
- Sabit XeFG 2× için her belgelenmiş kesme veya geçiş dışındaki gerçek aralıkta tam bir ara kare beklenir. Eksik ve fazla üretim ayrı ret nedenleridir. Tek başına toplamın tutması yetmez. `longest_missing` gerekçesiz kesintiyi, `longest_without_generation` bilinçli atlamalar dahil en uzun üretimsiz diziyi verir. Üretilen ve sunulan ara kare sayıları aynı aralıkta eşleşmelidir. FG kapalıyken hedef 0’dır. Dinamik hedef açıklanmadıkça başarı yoktur.
- 89–91 saniye dışında, kopya, eksik veya yanlış penceredeki kayıtlar geçersizdir. En yavaş %1 FPS, yukarı yuvarlanan en uzun %1 aralığın ortalamasının tersidir. P95 ve P99 üst sıradaki değerlerdir. İstatistik birimi eşlenmiş turdur. En az beş turda tek yönlü %95 Student üst sınırı gerçek FPS, üretim dahil FPS ve sunum FPS kaybında %1, en yavaş %1 FPS kaybı ve P99 artışında %2’yi aşmamalıdır.
- A/A için her sürümde A2−A kayıplarının mutlak değer ortalaması alınır. En büyüğü `aa_noise_pct` değeridir. Kendi sınırını aşan gürültü ölçümü geçersiz kılar. Sabit 2× için üretilen/gerçek ve tüm hücrelerde gösterilen/sunulan oranlarının kayıp üst sınırı kendi A/A gürültüsünü ve %1’i aşamaz. Bu kararlar gerçek zaman sınırlarını gevşetmez. Fark gürültüden ayrılamıyorsa fayda iddia etmeyin. Yalnız önceden belirlenen ek turları çalıştırın.
- Eşleştirilen aktif #503 yollarında gerçek kare başına uygunluk, Silver onayı, kayıt, gönderim, tamamlanma veya geçerli geçmiş oranı düşemez. Gerçek kare başına ağ çağrısı farkında en çok küçük örnek kümesinin bir çağrılık payı kabul edilir. Kaynağı doğrulanamayan veya model çağrısı olmayan kare kabul edilmez. İki ya da daha çok çiftte artan 50 ms üzeri takılma, yeni gecikme veya görüntü doğrulama sorunu ayrıca engeldir.
- `analyze` karşılaştırmaları, `reasons` içinde gerekçeleri ve `blockers` listesini döndürür. Geçersiz dosya için CLI çıkışı 1, engelli rapor için 2, hücre sınır içindeyse 0’dır. Birleşik E ayrı değerlendirilir. E koşusu eksikse, eşlik bozulursa veya gerçek FPS farkı A/A gürültüsünü aşmazsa `experiment_accepted` false kalır. Başarısız E, ürün ölçümünü geçersiz kılmaz. Tek hücre tüm kart, çözünürlük ve FG koşullarına genellenemez.

### Sunum süresi ve sağlayıcı olayı

CSV içindeki `DisplayedTime` her gösterimin milisaniye süresidir. Yarım açık penceredeki gerçek ve üretilmiş tüm gösterimler hesaba katılır. Uçtaki eksik gösterimlerin izin verilen toplam farkı iki en uzun CPU aralığı veya pencerenin binde birinden büyük olanıdır. Ekran P95, P99, en uzun süre, 50 ms üzeri sayısı ve en yavaş yüzde bir ayrıca raporlanır. Tekrarlanan yeni ekran takılması, CPU aralıkları aynı olsa bile reddedilir. Bu veri fiziksel giriş gecikmesi ölçmez.

Bilinçli atlamayı belgelemek için `frames[i].skip` alanına ek olarak aynı oturumun bağımsız SDK kaydından `proof.provider_events` dizisini verin. Örnek kayıt `{"event":"cut-42","input_id":51,"reason":"cut","qpc":1000000}`. Olayın nedeni, o anda işlenen gerçek giriş kimliği ve o girdinin yarım açık QPC aralığı eşleşmelidir. Aynı olay yeniden kullanılamaz. Bildirilmeyen atlama, ilgisiz olay ve üretilmiş kareyle çelişki ayrı ret nedenleridir.

Bu araçta sabit 2× karşılaştırması için önceden belirlenen temsil koşulu, aralıkların en az %99'unda üretim fırsatı ve en fazla iki ardışık üretimsiz aralıktır. Çok sayıda gerçek kesme nedeniyle bu koşulu karşılamayan rota performans kabulü sağlamaz. Dinamik modda aralık başına SDK kararı gerekir. FG kapalıyken ek üretim kabul edilmez.

### #503 geçmişi ve sıfırlama kanıtı

#503 açıkken her `cut` veya `rebuild` için dış gözlemcinin kaydettiği bağımsız olayı `proof.reset_events` dizisine ekleyin. Örnek kayıt `{"event":"scene-42","input_id":51,"reason":"cut","qpc":1000000}`. Karedeki `reset_event` ile olayın kimliği, nedeni ve gerçek girdi numarası eşleşmelidir. Olay zamanı o girdinin başlangıcından sonraki girdinin başlangıcına kadar olan yarı açık aralığa düşmelidir. Son aralık `end_qpc` değerinde biter. Oturum ve nesil gibi pencere alanları olayda da varsa aynı olmalıdır. Tekrar kullanılan, ilgisiz veya eksik kanıt karşılaştırmayı engeller. FG olayları ve geçmiş sıfırlamaları ayrı doğrulanır.

Tüm karşılaştırma kollarında filtre aynı ölçüde devre dışı kalırsa yalnız oran farkına bakmak kaybı gizler. Bu nedenle #503 açık her tur için de sabit 2× ölçümündeki temsil eşiğini uyguluyoruz. Girdilerin en az %99’unda doğrulanmış geçmiş bulunmalı ve art arda en fazla iki girdi geçmişsiz olmalıdır. Raporda `longest_without_history` bu dizinin uzunluğunu verir. Eşik içinde kalan her geçmiş kaybı için de bağımsız olay kanıtı gerekir.
