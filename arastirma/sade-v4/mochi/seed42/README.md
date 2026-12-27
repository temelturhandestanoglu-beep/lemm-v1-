# Tek Akış · İki ağ durumu ve ortak sayaç

[Tek Akış'ın birinci Small koşusunda](../stream42/small-first.json) her iki yuvanın güncel görüntüsünü RGB8'e döndürünce girişle eşleşti. Yedi karede geçmişin RGB16F bileşenleri, bir önceki ağ yanıtı ile birebir aynı. Buna rağmen üçüncü görüntüde doğrudan tek değerlendirmeden sapma başlıyor. Bu **tek aday tekrarıdır**. Karşılaştırılan doğrudan kayıt iki tekrarlıdır.

[Çekirdek](../../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) ağın ön işlemine giden gürültü alanını bir durum sayacıyla seçiyor. Aynı görüntü ve aynı geçmiş bile farklı sayaç değerleriyle aynı girdi demek değil. Öngörülen çağrı sırası şöyledir. Sıfırdan başlar, ilk iki çağrı aynı fiziksel kareye aittir.

| Fiziksel kare | 0 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Yuva | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 1 |
| İki ayrı özellik kimliğinde tahmin | 0 | 0 | 1 | 1 | 2 | 2 | 3 | 3 | 4 |
| Tek özellik kimliğinde tahmin | 0 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |

[Başlatıcı](build_seed.py) özgün ağ ve sahne nesnelerini yeniden kullanır. İki kol da aynı iki Tek Akış shader dosyasına bağlıdır. İlk iki blokta yuvaya göre iki ayrı özellik kimliği, son iki blokta her çağrıda birinci özellik kimliği verilir. Her kol aynı şeritsiz ikizi ve hareketli diziyi çalıştırır. Sıfırlamalar, kareler, girişler, komut sırası ve ağ ayarları korunur. İki ayrı kolda şerit konumuna hiçbir müdahale yapılmaz.

[Gözlemci](seed_log.hpp) hesaplama gönderimlerini değiştirmeden yalnız ağ çağrısı içindeki push sabitlerini inceler. Ön işleme komutunu ayırmak için 128 bayt uzunluğun yanında 80 × 80 karo, kayma ve 320 × 320 kaynak alanı aranır. Birden çok eşleşme veya eksik eşleşme geçersizdir. Sayaç, gürültü alanı adresi ve gönderim sırası kaydedilir. Sıfıra zorlayan tanı değişkeni kullanılmaz.

[Okuyucu](clock_trial.py) her blok için dokuz gerçek değerlendirme, yedi geçmiş tüketimi ve iki bağımsız çalıştırma gerektirir. Kimlik değişimi sayacın yanı sıra diğer özellik durumlarını da etkileyebilir. Böyle bir karşılaştırmanın tek başına salt sayaç etkisini kanıtladığı varsayılamaz. Yalnız sabit 1,00 gözetilir.
