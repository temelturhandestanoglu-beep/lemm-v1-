# Task 2 · Düzeltme turu 1

`96cde5f2d40b96c1190a2b6cfa99ee3c98d994aa` → `f1a56aa1d6f74a051b73f46b93a36e65e40aea54`.

**Önceki Important bulgu — ADDRESSED. Tur kararı — Approved.** Tahsis ve zamanlama sınırı sağlanıyor. Yeni bulgular: Critical 0, Important 0, Minor 1.

Tükenmiş A ve olağan B beklemesi artık ayrı, sabit sayıda kayıtta tutuluyor. B’nin bütçeden reddi A’nın anahtarını, hata sayısını veya bekleme başlangıcını değiştirmiyor. A’nın yeniden OOM vermesi de B’nin bütçe backoff’unu temizlemiyor. Gerçek B kurulumu eski beklemeyi kaldırıyor.

Yeni `tests/nr_oom_recovery25.cpp.in:375` kontrolünün önceki üretim koduyla düştüğü assertion’ı, düzeltilmiş sürümün gerçek ağ ve geometri çağrı çıktısını ve özgün hatayı geri getiren on beşinci mutasyonun aynı assertion’da yakalandığını ham kayıtlarda gördüm. 155032 ms’de A’ya dönüşte bütçe sorgusu ve tahsis artmıyor. B 155016 ve 165016 ms’de kontrol ediliyor, ikinci ret 185016 ms’ye kadar bekletiyor. A için 218000–223000 ms arasındaki altı yeterli örnekten sonra tek tahsis yapılıyor. Son fixture çıkışı 0. İki 30 dakikalık iz dosyasının SHA-256 değeri birebir aynı.

**Minor · Son ret başka bir anahtara aitken menü bu anahtarın süresini gösterebilir.** `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp:3474` ve `:3911`, A’ya erken dönüşte doğru hata mesajını seçiyor. Telemetrinin reason/tick alanları son ölçümü yapan B’ye ait kalıyor. `OptiScaler/menu/ModelComparisonMenu.h:39` bu zamanı bir sonraki denemenin alt sınırı olarak yazıyor. Örneğin B’nin 185016 ms’de üçüncü reddi 225016 ms’ye kadar bekletir. Hemen A’ya dönüldüğünde A’nın kendi en erken tahsisi 220000 ms olduğu hâlde ekranda başlangıçta B’nin yaklaşık 40 saniyesi görülebilir. Son bütçe ölçümünün yaşı geçerlidir. Bu, kısa süreli gösterim sorunu olup B’nin ve A’nın gerçek tahsis aralıklarını etkilemez. Aktif anahtar değiştiğinde neden ve yeniden deneme zamanını güncellemek veya UI zamanını açıkça son reddedilen isteğe bağlamak yeterlidir.

Kapsam dışı engel yok. Bu turda üretim farkı ve mevcut RED/GREEN/mutasyon kayıtları incelendi. Testler yeniden çalıştırılmadı.
