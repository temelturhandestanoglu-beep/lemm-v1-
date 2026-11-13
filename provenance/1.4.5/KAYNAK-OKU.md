# Lemmylevni 1.4.5 kaynak arşivi

Bu arşiv 1.4.1 doğrulanmış kaynak tabanı, manuel NR ton yaması, FSR runtime/SDK
çalışması ve NR komut listesi kilit düzeltmesini içerir. Ana DLL sürümü 1.4.5.
SOURCE_REVISION.txt derleme kimliğidir; RELEASE-BUILD-INFO.json teslim kaynak
kimliğini ayrıca kaydeder. Aradaki değişiklikler paketleme/test belgelendirmesidir.
Yerel Git geçmişi bu oturumda oluşturuldu; upstream geçmişi olarak sunulmaz.
Eski manifest ve derleme notları provenance/1.4.1 altında tarihsel olarak saklanır.

Windows çapraz derleme: packaging/h025/rebuild/build-optiscaler-cross.py;
--repo bu kaynak dizini, --tools-root Clang20/MSVC SDK/PowerShell araç dizini,
--out yeni çıktı dizini, --no-pch --clean. Araç zinciri ZIP'e dahil değildir.
Gerçek 274 birimli derlemenin komutları ve sonuçları evidence/release145 altındadır.
Fiziksel Windows/GPU/PBZ testi yapılmadı. Eski oyunlarda FSR renderer bağlantısı
henüz yok; FPS overlay ve XeMFG sorunlarının çözüldüğü doğrulanmadı.

Yeniden giriş regresyonu: python3 tests/pre_sr_recycle_reentry_145.py
FSR: python3 tools/test-fsr141.py; python3 tools/test-fsr-sdk141.py;
python3 tools/test-fsr-sdk141.py --context. --sanitize kullanılabilir.
İki eski testin baz commit karşılaştırmaları upstream Git geçmişi isteyebilir;
bu arşiv var olmayan geçmişi taklit etmez.

Devralınan Mochi DLL ve diğer bileşenler değiştirilmedi. RenoDX SPIR-V ve özgün
GLSL'si bulunmayan teşhis modülleri devralınmış baytlardır; tüm shader'ların
kaynaktan yeniden üretilebildiği iddia edilmez. Model ağırlıkları dahil değildir.
