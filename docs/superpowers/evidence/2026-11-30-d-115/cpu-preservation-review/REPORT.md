# D inceleme düzeltmesi: CPU sonuç ve günlük koruması

Önceki `cleanup_group()` geçici grubun tamamını siliyor; iç `results.json`, `test.log` ve `test.out` kayboluyordu. Yeni hedefli testte bu üç bayt kaybı mevcut fonksiyon üzerinde RED olarak gözlendi (`red.log`). Test ayrıca henüz eklenmemiş doğrulayıcı çağrısında hata verdi; üç dosyanın kaybı ayrı assertion'larla kaydedildi.

Tek uygulama geçişinde `run_cpu.py` düzeltildi: `.json/.jsonl/.log/.out/.txt/.trace` dosyaları silmeden önce `group-evidence/group-XX` altında korunur. Her dosyanın özgün ve saklanan boyut/SHA-256 kimliği kaydedilir; 200.000 bayt üstündeki ham dosyalar kayıpsız gzip olur. Manifest de aynı boyut kuralına tabidir. Önce bütün korunan dosyalar doğrulanır; ardından geçici grup silinir ve manifest referansı/hash'i grup receipt'ine yazılır. Mevcut hedef dizinin üzerine yazılmaz; hata halinde özgün grup silinmez.

`evidence.py::validate_cpu_retained()` kayıp/ek/değişmiş dosya, yanlış grup/yol, hash, boyut ve gzip açılımını denetler. `validate_cpu()` bu kanıtı zorunlu tutar ve bütün dosyaları döndürdüğü assembly girdilerine ekler. `release.py::assemble()` zaten bu dönen `cpu_files` envanterinin tamamını kopyalayıp hash'ini kontrol ettiğinden orada ek değişiklik gerekmedi. Yeni test, bu aynı envanteri kopyalayıp özgün dizini sildikten sonra `validate_cpu()` ile yeniden doğrular.

Aynı adlı `nested.log` ve `nested/` sonuç dizininin birlikte bulunduğu gerçek workflow düzeni de hedefli teste eklendi. Path bileşen sırası ile POSIX metin sırası farkı RED olarak gözlenip manifest envanteri için tek POSIX sıralaması kullanıldı.

Yeni hedefli test: `test_cpu_preservation.py`. Mevcut `test_evidence.py` relocation fixture'ı yeni zorunlu manifestle uyarlandı; ek dosya açıkça `fixture_only` işaretlidir, üretim CPU sonucu değildir. README koruma ve saklama kuralını açıklar. `integration.json` ve madde runner'ı değiştirilmedi.

Son gerçek sonuçlar: hedefli **4/4**, mevcut dış helper **14/14**, mevcut paket guard **27/27 GREEN**, bütün komutlar exit 0. Yeni final CPU/native/kurucu koşusu yapılmadı. Kaynak repo/index/dallar değiştirilmedi.

Korunan ham payloadların tamamı release kanıtıdır (`storage_scope=release-only`); git'e eklenmez. Git'e girebilecek inceleme kanıtı yalnız bu küçük rapor/özet/test loglarıdır. `result.json` boyut envanteri bu dizindeki her kanıtın 200.000 bayttan ve toplamın 2.000.000 bayttan küçük olduğunu denetler. Bu `review-fix-evidence` dizini üretim `packaging/v115` kopyasına otomatik alınmamalı; root küçük uygun kanıtları kendi D kanıt dizinine yerleştirebilir.
