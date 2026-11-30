# C3 — C2 sayaç bağımlılığı nedeniyle uygulanmadı

FPS katmanı ve LegacyGuideStatus arayüzleri mevcut. Ancak istenen Geç kesme/sn ve NR atlanan/sn verileri, C2'deki Measure::Totals ve Count bağlantılarına bağlıdır. C1 reddedilip geri alındı; C2 mevcut menü/telemetri yaşam döngüsü nedeniyle durduruldu. Son kaynakta LemmylevniMeasure.h/.cpp ve Measure sayaç bağlantıları yoktur.

Kullanıcının bitmemiş maddeyi pakete almama ve alternatif tasarım uygulamama talimatı nedeniyle C2'nin yalnız bir parçası taşınmadı; sahte sıfır oranlar üreten durum satırı eklenmedi. C3 YAPILMADI.

Config'e LemmylevniStatusLine anahtarı ve menü checkbox'ı eklenmedi. Bu bir arayüz testi başarısı veya C3 kabul GREEN sonucu değildir.
