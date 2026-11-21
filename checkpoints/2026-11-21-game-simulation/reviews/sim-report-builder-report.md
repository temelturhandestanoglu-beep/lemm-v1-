# WARP HTML raporu teslim notu

Rapor üreticisi `298a8d9` commit'iyle `simulation/report-viewer-20261121`
dalında. Değişiklik yalnızca `tests/game_simulation/report/` altındaki
`build.py`, `template.html` ve `README.md` dosyalarını kapsar.

```sh
python3 -B tests/game_simulation/report/build.py \
  --evidence /path/to/restored-evidence \
  --native-verifier /path/to/frozen-payload/ci/game-simulation/verify.py \
  --out /path/to/new-report-dir \
  --timeline /workspace/scratch/3c3b899aa66a/simulation-integrated-timeline-21/results.json
```

## Teslim içeriği

- `report.html` internet bağlantısı olmadan açılan Türkçe rapordur. Aynı
  grup, zincir, nesil ve kareye ait kaynak ve ilk sentetik çıktıyı çarpan
  seçicisiyle yan yana gösterir. PNG'ler doğrulanan P3 piksel baytlarından
  Pillow ile kayıpsız çevrilir. Grafik, uzun oturumdaki ölçülen grup iş
  süresini gösterir. 300'den fazla grup varsa eşit zaman dilimlerinin her
  birinden gerçek maksimum çalışma süresi ve ölçüm zamanı alınır.
- `summary.json` süre örnek sayıları, doğrusal aradeğerlenmiş p50/p95/p99,
  maksimum, kaynak ve koşu kimlikleri, profil doğrulama kayıtları, kapsam
  bayrakları ve PPM/PNG SHA-256 özetlerini içerir. Grup hedefi doğrulanan
  `pacing.targetUs` alanından okunur. Grup tamamlanma aralığı, grup işi ve
  iletilen DXGI Present süreleri ayrı hesaplanır.
- CLI, dondurulan yükle doğrulayıcı ve kaynak bildirimi baytlarını eşler.
  `verify()` iki profil için yerelde çalışır. CI doğrulama kayıtları yerel
  sonuçla karşılaştırılır. CI PE dosyalarının çalışma yerinde özetlenmesi ile
  yerel PE özetleme bayrakları ayrı tutulur. Derleme kayıtları CI işlem
  kimliği ve Windows imaj sürümüyle karşılaştırılır.
- GitHub bağlantısı `runner.json` içindeki `github_run_url` alanından,
  kayıtlı çalıştırma numarasıyla eşleşirse oluşturulur. CPU zaman
  çizelgesinin sonuç ve varsa ham iz dosyaları kendi doğrulayıcısıyla
  kontrol edilir ve sanal süresi ayrı gösterilir.

## Doğrulama

- `sim-report-local-check.py` yerel testinde yüzdelikler, iş/tempo/Present
  ayrımı, maksimumun grafikte korunması, bağlantı kontrolü, P3 → RGB PNG
  piksel eşitliği ve CI JSON kayıt karşılaştırması geçti.
- Tam eksik kanıt ile gerçek 4d73d96 dondurulmuş doğrulayıcıya ulaşıldı.
  Eksik smoke profili reddedildi. Doğrulayıcıya fazladan bir LF eklenince
  dosya çalıştırılmadan SHA-256 uyuşmazlığıyla reddedildi. İki denemede de
  çıktı dizini oluşturulmadı.
- `sim-report-format-check.py` geçici ve etiketli şablon girdisiyle HTML,
  10 gömülü RGB PNG, beş seçim seçeneği, seçici olayının Node davranışı,
  çevrimdışı varlık adresleri, grafik ve kaynak alanlarını doğruladı.
- Depodaki metin taşıma testleri 6/6 ve dondurulmuş Windows doğrulayıcısının
  yerel oracle testleri 9/9 geçti. Mevcut gerçek Linux CPU kaydı 162 olay
  ve 17,065 sanal saniye için ham iziyle yeniden doğrulandı.
- Python derlemesi, `git diff --cached --check` ve commit sonrası dal
  temizliği kontrol edildi.

Chromium'u çalıştıran yerel ortam AF_UNIX soketini EPERM ile engelledi.
Masaüstü ve telefon ekranı için tarayıcı görsel kontrolü bu ortamda
doğrulanamadı. Yalnız şablon biçim testinde geçici test pikselleri kullanıldı.
Tam Windows smoke ve soak kanıtı bu görev sırasında mevcut değildi.
HTML rapor ve JSON özeti gerçek Windows CI dışa aktarımı üstünde ancak
iki profil doğrulamasından sonra üretilebilir.

## İnceleme düzeltmeleri

Düzeltme commit'i `eb69054a60df9892f6422dbbcf96635a0ee124c7`.
CLI çağrısı aynı kaldı. Doğrulayıcının CI gönderiminden önce dondurulmuş
dizinindeki kardeş `game-simulation-tools/payload-manifest.json` güvenilir
başvuru olarak kullanılır. Geri yüklenen bildirimin tam bayt dizisi bu
bildirimle karşılaştırılır. Kaynak ve doğrulayıcı özetleri bu eşleşmeden
sonra dondurulmuş bildirim üzerinden kontrol edilir.

Hosted doğrulama kaydı artık türleri ve içeriği koruyarak karşılaştırılır.
İki CI PE kaydında `locallyRehashed=true` zorunlu, yerel bayraklar ayrı
kalır. Yinelenen JSON nesne alanları reddedilir. İki çıktı dosyası geçici
kardeş dizinde yazılır ve son dizin ancak çift hazır olduğunda taşınır.
HTML, “İlk sentetik kare” etiketini ve NGX test arka ucu kaynağını
gösterir. GitHub bağlantısında `github.com`, `github_repository` ve
çalıştırma numarasının tam eşleşmesi gerekir.

`sim-report-review-regression.py` 6/6 geçti. Kontroller, kaynak
kimliğini veya yalnız baytları değiştiren yük bildirimlerini, JSON tür
değişikliklerini, eksik hosted yeniden özetleme kanıtını, yinelenen
alanları, ikinci dosya yazma hatası sonrası temiz tekrar denemesini,
yanlış host/depo/koşu bağlantılarını ve sentetik kare etiketini kapsadı.
Yerel yardımcı ve HTML biçim testleri de tekrar geçti. Dondurulmuş
oracle 9/9, metin taşıma 6/6 geçti.

Gerçek R1 geri yüklemesi aynı dondurulmuş doğrulayıcıyla tekrar denendi.
CLI `pass=False, expected True` ile kod 1 döndürdü ve çıktı dizini
oluşturmadı. Tam Windows raporu yayımlanmadı.
