# Windows x64 bağımsız Neverball araştırma kopyası

Geliştirme deneyi. İstemcinin gerçek Windows, ekran sürücüsü ve RX 9070 XT sonuçları doğrulanmadı. Mevcut oyun klasörünüze kopyalamayın. Kaynak paketini boş, kısa bir yerel dizine açın. AMD64 Windows ve 64 bit Windows PowerShell 5.1 kullanın. Açılmış dizin adında Türkçe karakterler ve boşluk bulunabilir. Uzun dizin sınırları için tam yolu en çok 96 karakterde tutun. Yönetici izni veya sistem kurulumu gerekmez.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\s32-win.zip'
Set-Location -LiteralPath 'C:\LNR\Türkçe Deneme'
.\LNR.ps1 -Action Kontrol
.\LNR.ps1 -Action Kur
.\LNR.ps1 -Action Dogrula
.\LNR.ps1 -Action Oyna -Height 1440 -Level easy
.\LNR.ps1 -Action Test -Level fence
.\LNR.ps1 -Action Olc -Height 1080 -Level easy
.\LNR.ps1 -Action GeriAl
.\LNR.ps1 -Action Asil
.\LNR.ps1 -Action Kur -Offline
```

ZIP özetini teslim kaydıyla karşılaştırın. Kurumsal PowerShell betik kısıtlamalarını değiştirmeyin. Belgelenen komutlar imzasız yerel araştırma betiklerinin izinli olduğu bir oturum içindir.

**Oynama.** Varsayılan kapalı. Başlıkta adayın adı, SHA-256 değerinin ilk 12 karakteri, etkinlik durumu, son işlenmiş kare ve hata bilgisi görünür. F3 ile açın veya kapatın. Oyun menüsünden ya da normal pencere kapatma düğmesinden çıkın. Kullanım boyunca başlatıcı açık kalır. Başka oyun kurulumu, kullanıcı kayıtları ve masaüstü görüntüsü okunmaz. Her oyun oturumu kendi ayarlarını `local/run-*` altında tutar. Ses ve çevrimiçi özellikler kapalıdır.

**Yerel hazırlık.** İlk komut Microsoft PowerShell içinden Python Software Foundation CPython 3.14.4 AMD64 gömülü sürümünü sabit SHA-256 ile doğrulayıp yalnız `local` içine açar. Kaynak paketi bir defa yerel derleme gerektirir. `Kur` Zig 0.13.0, SDL2 2.32.10, SDL2_ttf 2.24.0, libjpeg-turbo 3.2.2, libpng 1.6.59 ve zlib 1.4 arşivlerini `pins.json` değerlerine göre doğrular. Neverball 1.6.0 için `284c53808bd5fc29bc31f4adc6a55583f58d693f` revizyonunun seçilmiş dosya ağacı ve her dosyanın nesne özeti denetlenir. Kaynaklar GitHub Neverball, libsdl-org, MSYS2 ve PyPI dağıtımlarından gelir. İlk indirmede yaklaşık 1.500 ayrı oyun nesnesi istenir ve derleme uzun sürebilir. En az 4 GiB boş alan önerilir. Bağlantı kesilirse aynı komutu tekrar çalıştırın. Yanlış özetli önbellek girdisi otomatik değiştirilmez. Tam indirmeden sonra `-Offline` ağ erişimini kapatır. Dağıtım kaynaklarına ve lisanslarına üçüncü taraf paketlerin kendi kayıtlarından ulaşılır. Neverball GPL-2.0 veya sonrası lisanslıdır.

**Denetim.** `Kontrol` paket bütünlüğü ve işletim sistemi bilgisi verir. `Dogrula` kurulum kaydını, ikilileri ve ağırlığı yeniden denetler. Testte model yükleme öncesi ve sonrası sabit ağırlık baytları karşılaştırılır. 320×180 tanısında yön girdisi, kamera, kapalı/açık/kapalı/açık geçişi, RGB8 CPU farkı, HUD öncesi ve sonrası pikseller, aynı karede tekrar çizim ve çift referans ölçülür. Yalnız oyun penceresinin OpenGL ön tamponu takastan sonra okunur. Siyah, eksik veya farklı tampon kabul edilmez. WGL ön tamponunun eşitliği Windows masaüstü birleştiricisi veya fiziksel monitör kanıtı sağlamaz.

**Ölçüm.** `Olc` seçilen çözünürlükte 3 çift, kapalı/açık, açık/kapalı, kapalı/açık sırasıyla başlatır. Her deneme 120 sunum ısınması ardından en az 120 saniye ve 1.000 ayrı fizik adımı gerektirir. Gerçek kare görüntüsü kaydı kapalıdır. İşlemci ve OpenGL ölçümleri `local/run-*/frames.csv` altında kalır. Bu komut girişten ekrana gecikmeyi veya VRAM'i ölçmez. Silver ve kart kabulü ayrıca doğrulanmalıdır.

**Geri alma.** Önce oyundan çıkın. `GeriAl` yalnız doğrulanmış `local/active` dosyalarını kaldırır. Etkin oturum, bilinmeyen dosya, bağ, eksik veya değiştirilmiş içerik kaldırmayı durdurur. `Asil` kaldırma sonrası aynı test kopyasının LNR içermeyen, çevrimdışı ve ayrı profilli derlemesini başlatır. Kurulu ticari ürünlere erişmez. `local/stock`, indirme önbelleği, gömülü Python ve yerel kanıtlar inceleme ve çevrimdışı tekrar için kalır. Bu dizinleri paylaşmayın.
