# D — Windows başlık sırası derleme düzeltmesi

İlk temiz native koşu, temiz `b291d82e1610dded141b16f540552449c7702a59` kaynağında **8/9 tarif başarılı, 1/9 başarısız** sonuçlandı. 348 gerçek clang derleme çağrısının 347'si geçti. Çekirdekte 284 kaynak biriminin 283'ü geçti; ayrıca ön derlenmiş başlık başarılıydı. Bütün dokuz tarif çalıştırıldı; kaynak önce/sonra aynı kaldı. Süre 1211,126 saniye. Bu başarısız koşudan paket üretilmedi.

Tek başarısız dosya `F5LegacyFlow.cpp`. B1'de eklenen `Config.h` üçüncü include olduğu için F5 başlıkları önce Windows başlıklarını açıyordu. Daha sonra `SysUtils.h` içindeki mevcut `NOMINMAX` tanımı, önceden tanımlanmış `max` makrosunu silemiyordu. `Config.h` üzerinden gelen iki değişmemiş lifecycle başlığındaki `std::numeric_limits<unsigned>::max()` çağrıları bu yüzden derlenmedi. Dört tanı aynı iki makro çakışmasına aittir.

## Değişiklik

Yalnız mevcut `Config.h` include'ı üçüncü satırdan ilk satıra alındı. Böylece zaten var olan `SysUtils.h` tanımı Windows başlıkları açılmadan uygulanır. Yeni bağımlılık, global derleyici bayrağı, çalışma zamanı gövdesi, ayar veya tanılama sarmalayıcısı eklenmedi. Runtime gövdesinin önce/sonra SHA-256 değeri aynı: `e464751f5071371617cc01a77480e16ff8f35299b05052da51780a3bc1b1fbb8`.

## Doğrulama durumu

RED kanıtı, gerçek Windows hedefli ilk temiz derlemenin başarısız komutu ve günlüğüdür; davranış fixture RED'i olarak sunulmaz. Bu commit üretim davranışını genişleten üçüncü bir B1 kabul denemesi değildir. B1'in iki kabul kararı ve kısmi sınırları, B4 geri alma kararı aynen kalır.

Bu commit oluşturulurken yeni native GREEN henüz çalıştırılmadı. Sonraki adım yeni temiz commit üzerinde bütün 53 CPU grubu, son madde ve teslim testleri; sonra yeni boş dizinde gerekli ikinci temiz native koşudur. İlk koşunun hiçbir nesnesi yeniden kullanılmayacaktır. Tek temiz koşu hedefinin ilk derleme hatası nedeniyle sağlanamadığı final raporunda açıkça yazılacaktır. İkinci koşunun sonucu ayrı gerçek receipt ile kaydedilir; ilk başarısız kanıt değiştirilmez.

`first-native-result.json` bütün ilk native koşuyu; `first-core-receipt.json`, `first-core.log`, `RED-command.json` ve `RED-F5LegacyFlow.log` gerçek komut/hata sınırlarını saklar. `evidence.json`, taban dosyalarının aynı olduğunu, PCH kullanılmayan bu birimin include zincirini ve dar değişikliğin gövde eşitliğini kaydeder. `files.json` ham kanıt hash'lerini içerir.

Windows üzerinde uygulama, fiziksel GPU ve oyun testi yapılmadı.
