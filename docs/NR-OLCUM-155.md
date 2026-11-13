# Aynı modelde süre ve ham çıktı karşılaştırması — 1.5.5

Bu sürüm eski modelin varsayılanını veya görüntüsünü değiştirmez. Mevcut Optimized yolu yalnız **Quality** düzeyini içerir. Balanced, Performance ve Ultra Performance için gerekli ağırlıklar/işlem yolları bu kaynakta yoktur. Quality de ReLU, sabit attention ve değiştirilmiş ağırlıklar kullanır; kayıpsız hızlandırma sayılmaz. Varsayılanı kapalı kalır. HUD katman koruması ve cilt seçenekleri birer performans kanıtı değildir.

Yeni `tools/nr-benchmark-155.py`, mevcut `NR-TEKRAR.exe` aracını ayrı süreçlerde dönüşümlü AB/BA sırasıyla çalıştırır. Python 3.11 veya üzeri gerekir; ek paket gerekmez. GPU/model hazırlığı süre ölçümünün dışındadır. Her süreç sekiz karelik aynı geçmiş sırasını yeniden kurar. Kareler tek örneklemde toplanmaz: sıfırlama/ısınma maliyeti ve sahne farkları korunarak her kare indeksi ayrı raporlanır. Bu, uzun bir oyun oturumunun kararlı durum ölçümü değildir. Isıl durum, sürücü önbelleği ve arka plan yükü yine etkili olabilir.

1. Oyunda eski modeli seçin; karşılaştırılacak normal/Fast/Interleaved seçeneklerini belirleyin ve menüdeki sekiz karelik kaydı alın. Kayıt sırasında hız ölçmeyin. Sekiz kare tek sahneyi temsil eder; hareket, kesme, karanlık sahne, HUD ve cilt için ayrı kayıtlar gerekir.
2. A ve B çalışma zamanını ayrı klasörlere koyun. Her DLL'nin **kendi yanında** `dlssnr-amd` varlık klasörü ve açık `dlssnr-amd.ini` bulunmalıdır. Mochizuki bu dizini kendisi çözer; başka bir varlık klasörü seçilmez. INI içerikleri aynı olmalıdır. Farklı ayarların hızını karşılaştırmak için her ayar için ayrı bir eşleşen kayıt alın.
3. Kayıtla aynı GPU modelinde, Windows üzerinde çalıştırın:

```powershell
python tools/nr-benchmark-155.py --tekrar C:/arac/NR-TEKRAR.exe --kayit C:/kayit/nr-kayit-136 --a C:/A/MochizukiNrRuntime.dll --b C:/B/MochizukiNrRuntime.dll --cikti C:/sonuc/yeni-olcum --cift 10
```

Çıktı klasörü yeni olmalıdır. Her tekrarın günlüğü ve ham çıktıları korunur. Bir tekrar başarısızsa tamamlanmış `OLCUM.json` oluşmaz. Eksik DLL/kayıt, farklı model/girdi/geçiş sayısı, değişen DLL/INI/kayıt özeti, kayıtla eşleşmeyen veya bilinmeyen Fast isteği, geçersiz süre ve bozuk çıktı reddedilir. `.lmr` dosyasının tamamını kapsayan girdi SHA-256 özeti; renk, varsa depth/motion, kayıtlı pozlama ve oturum ayarlarının aynı olduğunu doğrular. Fast isteğinin eşleşmesi uygulanan bütün işlemlerin aynı olduğunu tek başına kanıtlamaz.

`OLCUM.json` içindeki `A_cpu_gonderim_gpu_bekleme_ms` ve B karşılığı, **CPU gönderimi + GPU tamamlanmasını bekleme** süresidir. p50/p95/p99 en yakın sıra yöntemiyle hesaplanır. Üç çift yalnız aracın çalıştığını denemek içindir; 10 örnekte p95/p99 maksimuma eşittir. Daha fazla örnek de bunu oyun FPS, saf GPU Stage süresi veya sunum gecikmesine dönüştürmez. Araç hız kazanım yüzdesi veya kalite kabulü üretmez.

`kanal_hatasi` RGB ve alfayı ayrı ölçer: MAE, RMSE ve maksimum mutlak hata. Desteklenen çıktı biçimleri DXGI 2 (RGBA32F), 10 (RGBA16F), 24 (RGB10A2 UNORM), 28 (RGBA8 UNORM), 87 (BGRA8 UNORM). UNORM kanalları 0..1'e çevrilir; float/HDR değerleri kırpılmaz. Ton eşleme, pozlama telafisi veya renk uzayı dönüşümü uygulanmaz. NaN/Inf varsa hata ölçümü reddedilir. Diğer biçimler desteklenene kadar reddedilir. Bu analiz süre ölçümü bittikten sonra CPU üzerinde yapılır; büyük görüntülerde yavaş olabilir.

Bayt eşliği yalnız bu kayıtlı ham NR çıktısını kapsar. Sayısal fark veya eşlik; algısal kalite, ghosting, HUD, cilt, son kompozisyon ya da oyun içinde görüntü bozulmaması için tek başına kabul ölçütü değildir. Tekrarlar arası A/B bayt kararlılığı ayrıca raporlanır. Optimized/INT4 gibi başka ağırlık kimliği kullanan yollar bu aynı-model kıyasına zorla dahil edilmez; ayrı referans ve görsel değerlendirme gerekir.

Önceden üretilmiş iki sonuç için sayısal karşılaştırma:

```powershell
python tools/nr-compare-136.py --a C:/sonuc/A --b C:/sonuc/B --rapor C:/sonuc/fark.json
```

CPU test komutları:

```text
python tests/test_nr_reference_155.py
python tests/nr_capture_files_tests.py
python tests/replay_capability_139.py
```

Test verisi örneği: RGB `(0, 1, 2)` ve `(1, 3, 4)` için MAE `1,6666666666666667`, RMSE `1,7320508075688772`, maksimum hata `2`. Bunlar bilinen RGBA16F **CPU test verisi** sonuçlarıdır; oyun/GPU ölçümü değildir. Bu ortamda fiziksel RX 9070 XT, gerçek sekiz karelik oyun kaydı veya çalıştırılabilir NR-TEKRAR bulunmadığından GPU performansı ve görüntü kalitesi ölçülmedi.
