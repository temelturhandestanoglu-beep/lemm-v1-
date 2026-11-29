### Önceki bulgunun kararı

- **Important 1. Özel yayın planı kaynak kontrol noktasını teslimat kimliğine bağlamıyor. — ADDRESSED.** `notes/prepare-publication.py:30` ve `:44` iki makbuzu, sıralı yamaları, ham commitleri ve toplu yamayı zorunlu kılıyor. `:47`–`:58` teslimat tabanını, son commit ve ağaç kimliğini, başarılı yeniden kurma sonucunu ve commit sayısını eşleştiriyor.
- **Sıralı zincir ve bayt denetimi.** `notes/prepare-publication.py:60`–`:82` her adımın parent ve ağaç başlığını, ham commit SHA-256 ve Git nesne kimliğini, yama SHA-256 değerini ve zincirin teslimat kimliğine ulaştığını denetliyor. `:34`–`:42` her yamanın baytlarını ilgili Git nesnelerinden üretilen farkla karşılaştırıyor. `:86` ve `:116` doğrulanan baytları planın hash girdisi olarak kullanıyor. Tüm denetimler `:129` öncesinde gerçekleşiyor.
- **Yayın yardımcısının arşivlenmesi.** `notes/prepare-publication.py:110`–`:118` incelenen yardımcının kendisini arşiv listesine ekliyor ve baytlarını hash'liyor. İncelenen dosyanın SHA-256 değeri `fcfc4c4a67eeaa937100dc98fdebc47c516829c972caf8dc2e6dd3a31211c4a7`.
- **Kayıtlı odaklı kanıt.** `reviews/branch/external-fix-report.md` içindeki komutlar ve RED/GREEN günlükleri karşılaştırıldı. Önceki yardımcı 17 geçersiz girdinin tamamında plan oluşturdu. Yeni yardımcının kayıtlı çalıştırmasında 18/18 beklenti karşılandı. Geçerli girdi 26 dosyalı plan üretti. Geçersiz 17 girdi çıkış kodu 1 ile sona erdi ve plan üretmedi. Günlük ve JSON dosyalarının SHA-256 değerleri düzeltme raporuyla eşleşti. Test takımı bu incelemede tekrar çalıştırılmadı.

### Düzeltmenin getirdiği yeni bulgular

0 Critical / 0 Important / 0 Minor.

### Kapsam dışı gözlemler

Yok.

### Karar

**Important 1 kapatıldı.** Tüm dal incelemesinden ve bu odaklı yeniden incelemeden sonra açık kod inceleme bulgusu sayısı 0. Temiz derleme, tam CPU iş akışı, DLL/ZIP, gerçek GPU/oyun ve özel yayın doğrulamaları ayrı kabul adımlarıdır.
