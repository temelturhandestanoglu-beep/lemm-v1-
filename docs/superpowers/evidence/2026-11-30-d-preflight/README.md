# D — kaynak dondurma öncesi kanıtlar

Bu kayıtlar hazırlık ve bağımsız inceleme sonuçlarıdır; ürünün derlendiği, bütün son testlerin çalıştığı veya paketin tamamlandığı iddiası değildir.

- Sürüm ve tarihsel fixture hazırlığı: 157/157 hedefli test. Eski 1.6.4 transaction fixture'ı kendi değişmez sürümünden alınmıştır; gerçek üretim hash kapısı değiştirilmemiştir.
- D-fsr-fixture, B1'in eklediği gerçek arayüz alanlarına mevcut FSR fixture'larını uyarlar. Native guides fixture'ındaki iki alan B6 commit'inde zaten yer alır. B4 çalışma zamanı kodu geri getirilmemiştir.
- Teslim kapsamı guard testleri: 36/36; kısmi/geri alınmış madde, eksik grup, bozuk hash, yanlış sürüm, fazladan/eksik sürüm girdisi ve değişmiş vendor/model dosyası reddedilir.
- B4 geri alma sonrası üç etkin INI varsayılanı için scratch PowerShell sınır testi: 32/32. Bu, son mühürlü paket üzerinde yapılması gereken 12 senaryo/42 işlem ve 32 sınır testinin yerine geçmez.
- Native koşucu hazırlığı: beş sözleşme testi; gerçek ürün compile çağrısı sıfır. Plan 9 tarif, 10 owned PE rolü ve 348 clang compile çağrısı içerir. Gerçek sayılar son komut günlüklerinden doğrulanmalıdır.
- D entegrasyonu ve native koşucu bağımsız incelemelerinde Critical/Important bulgu yok.

Sıradaki kapılar aynı temiz kaynak commit'inde tam 53 CPU grubu, bütün etkin madde regresyonları, sürüm/teslim guard testleri ve ardından temiz native derlemedir. Tek kaynak snapshot'ı, bütün PE sürümleri, ABI/owned rol kimlikleri, kurucu ve değişmeyen dosyalar doğrulanmadan runtime teslimi tamamlanmış sayılamaz.

Windows süreçleri, fiziksel GPU ve oyun çalıştırılmadı. CPU fixture veya Linux PowerShell sonucu bunların yerine sunulmaz.
