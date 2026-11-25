# 2.3.8.2 — İptal edilmiş pre-SR kaydında NR geçişinin ilerlemesi

## Kanıtlanan kusur

`PreSrGameSubmission::GameSubmissions::Quiescent()` daha önce, hiç gönderilmemiş bir kaydın `runtimeRecorded=true` işaretini süresiz bekleyen iş sayıyordu. Başarılı `Reset`/son `Release`, kaydı iptal edip gerçek `Lease::CanReuse(0)` sonucunu `true` yaptığı hâlde `Quiescent()` hâlâ `false` dönüyordu. `Live::Owner` hedef hazırken `Draining=true` durumuna geçtiğinde yeni eski-motor kayıtlarını durdurur; dolayısıyla bu slotun normal `Reserve()` ile yeniden kullanılıp işaretinin temizlenmesi de gerçekleşmez. Daniel hedefi ve Off hedefi bu durumda ilerleyemez.

Gerçek kaynak zinciri:

1. `CommandListProxy::Reset` yalnız başarılı `logical.Reset` sonrasında `NotifyRecycled` çağırır; son `Release` de aynı bildirimi üretir.
2. `NotifyRecycled` önce backend dinleyicisini, sonra LUT/pool dinleyicisini çağırır.
3. `LmxxfBackend::ListRecycled`, henüz özel producer'ı gönderilmemiş eşleşen işi `CancelUnsubmitted` ile iptal eder, runtime geçmişini sıfırlar ve `pendingJobInfo` kaydını temizler.
4. `AmdBridge::LutListReset` üzerinden `GameSubmissions::Recycled` başarılı reset maskesini yayınlar.
5. Eski `Quiescent`, bu tamamlanmış iptal kanıtını okumadığı için geçişi bekletmeye devam eder.

## Dar değişiklik

Üretimde yalnız `PreSrGameSubmission.h::Quiescent()` değişti. Fence hedefi sıfır olan slotta `!submitted && lease.recorded && lease.CanReuse(0)` başarılı iptal kanıtıdır. `CanReuse` gerçek üretim sınıfından sealed durumunu, gerekli reset maskesini ve tam reset bildirimini denetler. `recorded` ayrıca kontrol edilir; `CanReuse` boş bir lease için de true dönebilir.

Önceki `inFlight`/poison reddi ve sıfır olmayan fence hedefinin gerçek completion denetimi korunur. Gönderilmiş veya belirsiz iş için sıfır fence hedefi tamamlanma sayılmaz. Bu değişiklik kaynakları serbest bırakmaz; yalnız NR geçiş sınırının iptal edilmiş iş yüzünden beklemesini kaldırır. Runtime'ın kendi muhafazakâr orphan/retention davranışı testte ayrıca korunur. Bekleme, GPU geçişi, kalite, çözünürlük veya eşik değişikliği yoktur.

## RED → GREEN

Mevcut `tests/pre_sr_admission_140.py` ve `.cpp` genişletildi; yeni CI grubu gerekmez. Gerçek `FinishRecord`, `ListRecycled`, `CancelUnsubmitted`, `ResetHistory`, pool `Quiescent`/`Recycled` fonksiyonları kaynak dosyalarından alınır; gerçek `PreSrSubmission::State`, `Foveation::Lease` ve `NrLiveSwitch::Owner` başlıkları derlenir. Cihaz/komut yürütme sınırları CPU doubles kullanır.

- `red.json` / `red.log`: üretim değişikliğinden önce exit 1, beş beklenen assertion başarısızlığı. Daniel ve Off geçişi ile set-aside slot iptali ilerleyemiyordu.
- `green.json` / `green.log`: aynı testlerle exit 0, sıfır assertion başarısızlığı.
- Negatifler: in-flight, submitted ama hedef yok, poison, unsealed, kısmi reset, gereken maskenin yokluğu, recorded=false, tamamlanmamış fence, device-removal fence. Tamamlanan gerçek fence hâlâ geçişe izin verirken, replayable kopyalar retained kalır; yeni replay in-flight ise geçiş yine reddedilir.
- Mevcut pre-SR admission, fallback/replay, history ve FIFO fence senaryoları aynı runner içinde çalıştı.

Komut: `ASAN_OPTIONS=detect_leaks=0 python3 -B tests/pre_sr_admission_140.py`. Bu ortamda LeakSanitizer ptrace nedeniyle çalışamadığından yalnız leak detector devre dışıdır; AddressSanitizer/UndefinedBehaviorSanitizer derleme bayrakları korunur. İlk ortam hatalı koşu kanıt setine alınmadı; burada temiz assertion RED ve GREEN bulunur.

## AC Black Flag oturumuyla ilişki ve sınırlar

Bu, kaynakta yeniden üretilebilen bir geçiş canlılığı kusurudur. `OptiScaler(20261125-191438).log` dosyasında ilgili unsubmitted-job cancellation uyarısı görülmediği için, kullanıcının bu oturumdaki bütün oyun donmalarının nedeni olduğuna dair kanıt yoktur.

Mochi logundaki 22:12:46–22:13:08 ilk model hazırlığı yaklaşık 21,9 saniyedir; bu sırada OptiScaler kaynak frame/tag kayıtları sürer. Son submitted kare ile 22:13:39.455 session end arasındaki yaklaşık on saniye, `MochizukiIdle::Policy::Due` içindeki 10.000 ms grace ile uyumludur. Bu aralık tek başına GPU fence beklemesi değildir. Daniel tarafındaki düzenli uzun denemeler ayrı incelemedir.

Buradaki sonuç yalnız CPU/source regresyonudur. Windows, gerçek oyun, fiziksel GPU, host modelinin gerçek çıktısı veya FPS iyileşmesi bu kanıtla doğrulanmış sayılmaz. Önceki F5/native hold değişiklikleri bu çalışma sırasında değiştirilmedi.

## Bağımsız inceleme

İkinci inceleyici gerçek `Quiescent`/`Recycled`/`Each` gövdelerini ayrı bir CPU matrisiyle çalıştırdı; gerçek `Foveation::Lease`, `PreSrSubmission::State` ve `NrLiveSwitch::Owner` başlıkları kullanıldı. Native fence ve pool depolaması test sınırıdır. ASan ve UBSan açık, yalnız LeakSanitizer bu ortam için kapalıdır.

- `independent-red.json` / `independent-red.log`: eski Quiescent gövdesiyle **27 kontrol, 6 beklenen başarısızlık**. Bu gövde değişiklik öncesi Git HEAD ile ayrıca karşılaştırıldı; birebir eşleşti. Makbuzda ayrı `quiescent_snapshot` ve gövde hash'i bulunur; diğer gövdeler ve başlıklar son kaynaktan alınmıştır.
- `independent-green.json` / `independent-green.log`: son kaynakla **27/27**, exit 0. Başarılı iptal, parked/ring birleşimi, Daniel ve Off geçişi, yanlış/başarısız/kısmi Reset, eksik recorded/sealed/mask kanıtı, poison, in-flight, submitted ama fence hedefi yok, bitmemiş/eksik/device-removal fence denetlendi. Sorgunun slot kayıtlarını veya kaynak sahipliğini değiştirmediği de doğrulandı.
- `independent-matrix.cpp`: bağımsız derlemede kullanılan gövde ve senaryolar.
- `independent-composed.log`: genişletilmiş gerçek backend/runtime cancellation zincirini içeren mevcut `pre_sr_admission_140.py` ikinci inceleyici tarafından yeniden çalıştırıldı; exit 0.

İncelenen üretim dosyası `OptiScaler/dlssnr/amd/PreSrGameSubmission.h` SHA-256:
`d411e8020030ea3d6bbf9bbc3d4033da78d79d251b07b821a92898b3738e4223`.
Makbuzlardaki son kaynak hash'leri kopyalanmadan önce mevcut dosyalarla tekrar karşılaştırıldı. Bu dar değişiklikte kalan kritik bulgu yoktur; oyun oturumundaki donmanın bu koşuldan kaynaklandığı veya Daniel modelinin çalıştığı sonucu çıkarılmadı.
