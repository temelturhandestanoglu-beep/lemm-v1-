# C3 — FPS katmanında Lemmylevni durum satırı

Durum: **TAMAM**. `[Menu] LemmylevniStatusLine=false` varsayılanı, gerçek Config bool okuma/yazması ve MFG telemetri bölümündeki istenen Checkbox eklendi. FPS katmanında Line 1'in hemen ardından ayrı satır gösterilir. Kapalıyken metin üretilmez; açılışta mevcut sayaçlar başlangıç alınır.

Hareket kaynağı mevcut snapshot varlığı (`context!=0`), `usingF5` önceliği ve tanımlı Legacy motoru (`LegacyFlowEngine==0`) ile seçilir. Snapshot yokken Oyun / MFG hayır gösterilir. F5CutLate ve NrCapSkip+NrQueueBusy ham farkları statik örnekleme durumuyla 1000 ms'de bir güncellenir. Talimattaki gibi farklar kullanılır; aralığa göre ek normalizasyon yapılmaz. İsteğe bağlı satır kapatıldığında örnekleme sıfırlanır. Biçim fonksiyonu ImGui'den bağımsızdır.

## RED → GREEN

Dondurulan fixture yalnız bildirimlerle söz dizimini geçti. Gerçek başlangıç kaynağında yeni başlık ve Config alanı bulunmadığı için RED oldu; 20 davranış vakası çalışmış sayılmadı. Üretim eklendikten sonra aynı test baytlarıyla **20/20 GREEN**: formatter 7, gerçek Config/SimpleIni 7, gerçek menü parçası/checkbox 6. Kaynak ve test SHA-256 değerleri raporlarda; test boyunca kaynak değişmedi.

Gerçek menü kodu Line 1 başlangıcından sonraki oran satırına kadar aynen çıkarılıp çalıştırılır; ayrı bir overlay algoritması kullanılmaz. Checkbox okuma/atama ifadeleri de gerçek kaynak parçalarıdır. Snapshot, Config depolaması ve zaman sınırları kontrollüdür; gerçek Measure::Totals ve biçim fonksiyonu çalışır.

Bağımsız kod incelemesinde kritik/önemli kusur bulunmadı. Bu CPU kabulüdür; Windows, fiziksel GPU ve oyun çalıştırılmadı. D'de son temiz kaynak üzerinde tekrar doğrulanacaktır.

## Eski overlay fixture uyumu

Mevcut `test_overlay_1471.py`, eklenen gerçek kodu otomatik çıkardığından önce eksik Config/helper/snapshot bağlarıyla derleme RED'i verdi; 11 vaka çalışmış sayılmadı. Yalnız gerçek başlıklar, iki Config alanı, Snapshot getter sınırı ve yerel Config pointer'ı eklendi. Aynı 11 eski beklentiyle **11/11 GREEN**. Extraction başlangıcı, C++ vaka gövdeleri ve Python vaka/rapor sonu tabanla byte düzeyinde aynı; karşılaştırma `overlay-green/compatibility.json` içinde. Üretim değişmeden doğrulandı.
