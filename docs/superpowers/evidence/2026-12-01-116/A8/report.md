# A8 birinci aday inceleme raporu

**Durum:** Üretim ağacı ilk adayda donduruldu. A8 hedefi yeni CPU koşusunda 89/89 geçti. Mevcut E2 karşılaştırması, ilk aday `LmxxfBackend.cpp` dosyasına yazdığı için kaynak eşitliği önkoşulunda durdu. İkinci ürün denemesi yapılmadı. Bu sürüm inceleme içindir.

## Kaynak ve kurtarma

- RED tabanı `b885f390ef6a8266ad364555c2e809855eb46ef7`, ağaç `b937e4c86efee330409c3d29990e09e9afa860a1`.
- A8 öncesi kabul edilmiş HEAD `8a602c3057f766f2ecd71764887619c24d41619b`, ağaç `0dd802cf1fcaa4a8a260cb2e199fe67aa9a3d4fd`. Geri yüklenen kaynak/index başlangıçta temizdi. Yeni pinned RED sırasında üretim farkı yoktu.
- İlk ortamın ham dosyaları kayıp. Önceki üretim ve fixture girdileri `/tmp/a8-recovery` altından geri kuruldu. Bu dizinin bütünlük kontrolü 6/6 geçti. Önceki çalışma ağacına karşı bağımsız bayt eşitliği kurulamadı. `/tmp/a8-recovery/observed.md` tarihsel gözlemdir. Buradaki RED, GREEN ve F5 sonuçları yeni çalıştırmalardan gelir.
- Yeni ham kök `/tmp/lemmylevni116-evidence/A8/recovery-run`. Bu raporda `E` bu kökü belirtir.

## Ürün değişikliği

`VramAdmits` gerçek Insufficient kararında şu nedeni üretir: “Mochizuki: ekran kartı belleği yetmedi (gereken X MB, boş Y MB). NR şu an çalışmıyor; bellek boşalınca yeniden denenir.” X ve Y mevcut `>> 20` hesabıdır. Ölçülü boşluk bütçenin mevcut %90 kabul payından hesaplanır. RecoveryMargin mevcut 4–64 MiB nedenini ayrı korur. Bu ilk aday, TLS'de zaten bulunan Mochizuki önekini `LmxxfBackend::SetStatus` yolunda ikinci kez eklemez.

NR menüsü zaten `AmdBridge::Status()` okuyor. Kontrollü çağrı düzeninde gerçek sıra `VramAdmits → PrepareFrame/Fail → GetLastError → LmxxfBackend::SetStatus → Present status → shown → AmdBridge::Status → NR menüsü`. FPS mevcut StatusLine ve NR açıkken aynı güncel yolu okur ve sadece tanınan bellek uyarısını durum satırının altına ekler. `observationDetail → NrContinuity.lastProblem` tanı kolu durur. Aktif uyarı buradan veya bellek anlık kaydından beslenmez. Yeni API/ABI veya depolanan uyarı durumu eklenmedi. Varsayılan ayar, çözünürlük, probe/backoff ve sahiplik değişikliği yok. Upstream kod alınmadı, Ported-from yok.

## Gerçek çalıştırmalar

Çalışma dizini `/workspace/lemmylevni-src`. Araç ortamı `source /workspace/lemmylevni-tools/build-env.sh`. Ana CPU ve F5 komutlarında `ASAN_OPTIONS=detect_leaks=0 LSAN_OPTIONS=detect_leaks=0 PYTHONDONTWRITEBYTECODE=1`. Ana fixture derlemesi GCC 14.2.0 ve ASan/UBSan ile yapıldı. Komut/çıkış, `receipt.json` ve sonuç dosyalarının asıl içeriği ham kökte.

| Komut | Gözlenen sonuç |
|---|---|
| `python tests/test_nr_oom_recovery25.py --source-ref b885f390ef6a8266ad364555c2e809855eb46ef7 --out "$E/pinned115-red"` | Derleme 0, yürütme 1. 89 karşılaştırmada 40 davranış hatası. Üretim değişikliği öncesi. |
| `python tests/test_nr_oom_recovery25.py --source-ref 8a602c3057f766f2ecd71764887619c24d41619b --out "$E/prior-red"` | Derleme 0, yürütme 1. 89 karşılaştırmada 40 davranış hatası. |
| `python tests/test_nr_oom_recovery25.py --out "$E/green-candidate-1"` | Derleme 0, yürütme 0. 89/89 geçti. |
| `python tests/test_f5_auto_ffx115.py --out "$E/f5-prior"` | 0. E2'nin gerçek varsayılan cb755caca tabanı, 5 sözleşme, ünite geçti, 68/68 ham çıktı eşit. |
| `python tests/test_f5_auto_ffx115.py --out "$E/f5-candidate-1"` | 1. Aynı taban, 5 sözleşme, ünite geçti. 68 karşılaştırma kaynak önkoşulunda durdu. |
| `python tests/test_status_line114.py --out "$E/status-line-candidate-1"` | 0, 20/20, mevcut Config ve overlay status çizimi. |
| `python tests/nr_vram_replacement136.py` | 0, çalışan model ve gerçek yeniden açılma eşiği regresyonu. |
| `python tests/test_overlay_1471.py --out "$E/overlay-candidate-1"` | Sonuç JSON'unda bütün vaka çıkışları 0. Gerçek ImGui CPU çizimi. |
| `python tools/generate-turkish-catalogue.py --check` | 0, mevcut katalog ve format sözleşmeleri. |
| `g++ -std=c++20 -O1 -g -pthread -no-pie -fsanitize=address,undefined -fno-sanitize-recover=all tests/nr_continuity.cpp -o "$temp/nr_continuity"` ve aynı derleme ile `tests/turkish_dynamic_status.cpp`. İki ikili native CPU'da koştu. | Her iki logda PASS. Geçmiş tanı ve dinamik Türkçe durum korundu. |
| `git diff --check` | 0. |

RED'de gerçek 2440/0 ve 701/123 durumları, TLS ve menüde eski İngilizce nedeni, FPS'te uyarı eksikliğini gösterdi. GREEN'de tam Türkçe metin gerçek iki arayüz çağrısında eşit. Önizlemedeki Admit'i takip eden gerçek ret uyarıyı korudu. Bilinmeyen bütçe uydurma boş değer üretmedi. RecoveryMargin ayrı kaldı. Contention altında `shownMutex` tutulurken worker bitirdi, önceki yayın görünmeye devam etti, sonraki başarılı `Lock` yayını uyarıyı kaldırdı ve mevcut building durumunu gösterdi. Eski anahtara dönüşte gerçek yayın running oldu, önceki `lastProblem` tanısı kayıtta durdu. UI çağrıları probe/attempt eklemedi.

Üç koşuda fixture SHA'ları aynı. 39 çıkarılan bölümden 34'ü bayt kimliği aynı. Farklı beşi `@HOST_UNAVAILABLE@`, `@BRIDGE_WARNING@`, `@FPS_OVERLAY@`, `@ADMIT@` ve `@MEMORY_HEADER@`. Kontrolör makbuzu 46 + 46 + 47 = 139 kaynak/başlık SHA'sını gerçek Git blobları veya aday dosyalarına karşı doğruladı. Üç `trace.csv` dosyası 408 veri satırı, 14.307 bayt ve SHA-256 `069c127d595f0d729a1ec2620aa425edf91ea50070a27d5e3d4f6b8828317a0b` ile bayt eşit. A8 olay izinde 10 satır var. Pinned ve prior izlerin GREEN ile karşılaştırması rapor ekindeki ham `retry-equality.json` kaydında.

Kontrolör kaynak ve iz makbuzu `/workspace/scratch/fd8a2e7ada80/work116/a8/recovery-source-and-trace-verification.json`. Sonuç JSON'ları ve loglar korundu. Alınan fixture/derleyici bağımlılıkları ve test komutları her çalıştırmanın makbuzunda.

## F5 engeli ve öz inceleme

`E/f5-candidate-1/result.json` mesajı “A shared production dependency changed; baseline comparison was not run.” E2'nin `SHARED` önkoşulunda tek uyumsuzluk `OptiScaler/dlssnr/backend/LmxxfBackend.cpp`. A8 öncesi bütün kaynaklar eşit ve 68/68 koştu. Adaydaki 0/68, 68 davranış vakasının bozulduğu anlamına gelmez. E2 davranış karşılaştırması işlenmeden durdu. Guard değiştirilmedi. Mevcut etiket testi aynı `Format` parametrelerini doğruluyor. İlk aday bu bağımsız kabul önkoşulunu karşılamıyor. İnceleme sonrasında aynı host dosyasının taban baytlarını koruyan aday tasarımı değerlendirilebilir.

Birinci aday, gerçek `EnsureNetwork` ve `PrepareFrame` hata parçasını, TLS'yi, gerçek host status ve RecordProducer gövdelerini, Present kompozisyon/yayın gövdelerini, AmdBridge seçimini, iki menü çağrısını, locale scope ve ImGui display callback'ini çalıştırdı. CPU saati, D3DKMT bütçesi, SDK allocation/build/RecordInputs, log, refresh, guide değerleri ve son çizim hedefi kontrollü sınırdır. Windows, fiziksel GPU, oyun veya 53 gruplu CPU kabul koşusu bu uygulayıcı tarafından çalıştırılmadı. Stage/commit/push yapılmadı. Bağımsız inceleme bekliyor.
