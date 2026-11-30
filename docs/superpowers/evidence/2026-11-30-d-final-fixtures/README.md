# D — son CPU koşusunun fixture uyumu

İlk temiz kaynak kimliği `6a8391046e1f605a9d33383150bdbf0031f40be7`, ağaç `147d0da2a2af34ade328efbe4e4b8a9147a4c138`.
Tam koşu 640,224 saniyede **48/53 başarılı, 5/53 başarısız** sonuçlandı; kaynak önce/sonra değişmedi. Başarısız gruplar 13, 21, 22, 35 ve 44. Native ürün derlemesi bu aşamada başlatılmadı.

13/21/22/35 test taklitleri B1/B5 ile eklenen gerçek alanları veya alıntı sınırını içermiyordu. Bunlar derleme/çıkarma hatasıdır; davranış RED kanıtı sayılmadı. Dört fixture, mevcut assertionları ve vakaları koruyarak gerçek kaynak sınırına uyarlandı. Ek kontroller ordered F5, unordered FG, Legacy, snapshot ve yeni pacing ayarının gerçek Load/Save yolunu çalıştırır. Scratch üzerinde seçilmiş 9/9 komut başarılı; 10.261 üretim dosyası önce/sonra aynı.

44. grubun 60 testinden biri güncel ürün başlığında eski `1.1 base-r5-hf7` kimliğini arıyordu. Güncel sözleşme, iş emrindeki `1.1.3` PE/menu/log kimliğini ve değişmeyen upstream `10.0.0` API kimliğini derleyerek doğrulayacak şekilde güncellendi. Tarihsel test gövdeleri korunuyor; hedefli koşu 60/60 başarılı.

Bu commit üretim davranışını, varsayılanları veya madde kabul kararlarını değiştirmez. B4 geri alınmış kalır. B1/B3/B6 kısmi sınırları devam eder. Kurucu belgeleri Linux PowerShell testinin Windows çalıştırması olmadığını açıkça belirtir; “Oyunda test edilmedi” ibaresi aynen yazılır.

Hedefli sonuçlar tam koşunun yerine geçmez. Sonraki adım bu yeni temiz commit üzerinde tekrar 53/53 CPU, son madde ve teslim kapılarıdır. Bunlar başarılı olmadan tek temiz native ürün derlemesi başlatılmaz.

`first-full-cpu.json` ilk tam koşunun sonucunu, beş `first-full-*.log` gerçek hataları, `fixture-targeted-results.json` ve `version-targeted-results.json` scratch doğrulamalarını saklar. Ara ANR Save alıntısı ve eksik ASAN/LSAN ortamı denemeleri silinmedi. `files.json` eklenen ham kanıt baytlarının SHA-256 listesidir. Tam üretim dosyası hash listeleri scratch kanıtında kendi SHA kimlikleriyle kayıtlıdır; bu küçük kaynak checkpoint'ine tekrar kopyalanmadı.

Windows, fiziksel GPU ve oyun çalıştırılmadı.
