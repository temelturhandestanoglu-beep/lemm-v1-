# Görünüm referansının doğrulanması

**Silver Optimized karşılaştırması bekliyor.** Etkin Quality + Sade V3 2.00 için izinli ve eşleşmiş iki koşu yok. Kayıt şeması testindeki sabit sayılar yalnız dosya sözleşmesini sınar. Geçmişte standart Silver ile ölçülen ilk iki kare Optimized hakkında kanıt sağlamaz. Geometri ve iz için T kullanılır. T ile ölçülen kazanım R ile görünüm kabulü sağlamaz.

## Sabit kaynak bulguları

`63312fbb6eed0e4ce8f803119dc171c88f5ac9be` altındaki `OptiScaler/dlssnr/backend/` kaynakları salt okunur incelendi.

* `MochizukiBackend.cpp` 174–204, 271 ile `mochizuki_runtime/MochizukiNrControls.h` 215–218, 270–282. Aile `CC_SILVER_AARDWOLD_OPTIMIZED`. İstenen Quality için `optimized_layers=0`, etkin çalışma bilgisinde `optimized=1+layers=1`. `MochizukiNrApi.h` 87–91 ACO ve RDNA4 koşullarını, standart ağa düşme ihtimalini açıklar. Etkin ACO ve katman düzeyi ayrıca gereklidir.
* `MochizukiNrRuntime.cpp` 6244, 7680–7692. İlgili yolda `4+sade` hesabı V3 için 7 verir. Boyuta bağlı alanlar için alt sınır pass_path 368, depth_path 372 ve frame_calls 376 bayttır. Bu üç alanı birlikte kullanan ilk içe aktarıcı en az 376 ister. Hazırlık ve sıfırlama sırasında farklı yol olabilir.
* İlk ışık şeridini ağdan önce, ağ düzeltmesinde, geçmiş bileşiminde ve koruma sonrasında ayrı incelemek gerekir. Bir aşamanın kontrollü deneydeki hatası her oyun için genellenemez.

## LNR-R1 klasörü

Yalnız izinli yerel kayıtlara uygulanır. `tests/test_reference.py` içindeki `fixture` alanların makinece okunabilen şema örneğidir. Her klasörde tek sahne, tek profil ve sabit ayarlar kullanılır. Kayıtları Git dışında tutun. Her gerçek kare için bir satır vardır.

* `capture.json` UTF-8 nesnesi format=LNR-R1, authorized=true, provenance (kaynak ve izin açıklaması), mask_source (bağımsız etiket kaynağı), pair ve sha256 alanlarını içerir. sha256 diğer dokuz dosyanın uzantılı adı ile ham dosya SHA-256 özetini eşler.
* `x.npy`, `r.npy`, `repeat.npy` sırasıyla ham giriş, görünüm referansı ve tekrar görüntüsüdür. Şekil F×H×W×3, Rec.709 tam aralık doğrusal RGB [0,1]. `mv.npy` F×H×W×2 piksel cinsinden şimdiden öncekiye hareket, `valid.npy`, `hud.npy`, `skin.npy` F×H×W ikili bağımsız maskelerdir. Bütün diziler float32, pickle kapalı. Hareket ve etiketler yalnız ölçümde kullanılır.
* `r.json` ve `repeat.json` iki bağımsız çalışmanın etkin günlükleridir. Her biri ayrı session, ilgili çıktı dosyasının rgb_sha256 değeri, birebir aynı pair ve rows içerir. pair içinde scene, first_id, width, height, frames, warmup (başlangıç dahil en az bir), stage (pre_sr veya post_sr), hud_included, color=linear709-full, fg=false, x_sha256, etkin model_size=[en,boy] ve kabul edilmiş settings bulunur. Farklı işleme noktaları, aralıklar ve pozlamalar karıştırılmaz.
* settings içinde family, optimized_layers, reno_passes_mode=1, reno_fast_method=4, reno_fast_interleaved_passes=2, reno_fast_interleaved_preset=2, reno_fast_sade=3, power=2.00, profile=Original zorunludur. Orijinal profilde elle girilmiş değerlerin etkisini izlemek için tone, person, skin, exposure, sharpness, protection, boiling, filter503, frame_reuse, scale ve other da kaydedilir. other kalan ayarların dökümüdür.
* rows sıralı id, time_us, phase (startup, reset, warmup, skipped, steady), history, info_size, pass_path, depth_path, frame_calls, optimized, aco ve fallback alanlarını içerir. Ağın atlandığı gerçek karede frame_calls sıfırdır. Sıralama kopması kabul edilmez. Başlangıç, sıfırlama ve atlama geçmişi geçersiz kılar. İki kayıt aynı zaman çizelgesine uymalıdır.

## Kullanım ve sınırlar

`tools.reference.compare(klasor, oynat)` her iki günlüğü, özetleri, biçimi ve eşleşmeyi denetledikten sonra `oynat({"x": x, "cut": cut})` çağırır. İşlev ham kareler ve sıfırlamalar ile bütün diziyi A koşulunda işler, aynı boyda doğrusal RGB döndürür. Doğrudan dizi verilirse eşleşmeyi çağıran ayrıca kanıtlamalıdır. R eğitime ve motora taşınmaz. Yalnız steady ve geçerli HUD dışı pikseller sayılır. `r_static_*` ile `r_moving_*` aday ve X'in R'ye uzaklığını, `repeat_*` ikinci çalışmanın ilkine farkını verir. Hareket maskesi, etki, doku ve koruma kuralları [ölçüm protokolündedir](olcum.md). Özellik haritaları tek karede hesaplanır. Oranlar tüm geçerli örneklerin toplamları üzerinden bulunur.

Bu denetim dosya uyumunu sınar. Günlüğün hangi programdan geldiğinin ve izin beyanının bağımsız doğrulaması ayrıca gerekir. Tek klasörle kabul kararı çıkmaz. Daha eski ABI'lı veya eksik kayıtlarla kabul açık kalır. Diğer Silver seviyeleri ayrı yardımcı incelemeye aittir.
