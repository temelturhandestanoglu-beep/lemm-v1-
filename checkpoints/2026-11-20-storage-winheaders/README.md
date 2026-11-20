# Lemmylevni 2.0 Windows başlığı devam kaydı

Üretim kaynağı `fa558cc1ae7ff4007118d5fe14b51a8e75c8d355`, tree `97f89f9af144b39587e6c40faa4f181b43fac191`, 8568 takipli dosya. Kanonik kaynak manifesti SHA-256 `6b78ed2226a7c7fb68132a514ecd0a4df6185b55d4c56d84a0ca8b62f1478be6`. Bu klasör kaynak değişiklikleri, bağımsız incelemeler ve sınanmış kapsamın kanıtlarını içerir; ürün dağıtımı veya kararlı sürüm kabulü değildir.

## Değişiklikler

Son kaynak adımı ortak depolama başlığının Windows `min/max` makrolarını sonraki kontrol başlıklarına sızdırmasını engeller; çağıranın mevcut `NOMINMAX` ve makro durumunu korur. Başlığın işlev gövdeleri değişmez. Gerçek başarısız üretim dosyası ve dört Windows SDK başlık durumu RED/GREEN derlemeleriyle, ardından bağımsız inceleme ve temiz tam kaynak kapılarıyla bağlanır.

Mochi host, menü, profil denetimi ve runtime aynı veri kökünü kullanır. DLL'lerin `_storage_` gibi bir klasöre kopyalanıp ayar/model klasörlerinin EXE yanında kaldığı düzen desteklenir. Kök, mevcut C ABI içindeki yetenek/flag alanlarıyla bağlanır; yapı boyutları değişmez. Onarılan geçersiz kök tekrar denenebilir, taahhüt edilmiş kök sessizce değişmez. Klasörün sonradan güvensiz bağlantıya dönüşmesi yeniden kontrol edilir. Uygun eski runtime ile aynı klasördeki yerleşim korunur; ayrı kök bağlayamayan eski runtime sessizce başka ayar çalıştırmaz.

Vulkan FFX sürüm sorgusunun iki aşaması artık canlı çağıranın cihaz bağlamını alır. Cihazı olmayan menü çağrısı SDK sorgusunu tüketmez; gerçek feature başlangıcı tam kataloğu yeniler. Mevcut açık sağlayıcı seçimi kimliğiyle yeni indekse taşınır ve başarılı eşleme Kaydet işlemine yansır. Başarısız yenileme bağlam yaratmaz; son tamamlanmış katalog yeniden denemede seçim kaybını önler. Varsayılan/auto ve eksik kimlik fallback davranışları ayrıdır. INI'nin sayısal indeks sözleşmesi gelecekte değişen katalog sıraları arasında kalıcı sağlayıcı kimliği garantisi vermez.

Önceki Optimized profil/kaydet/geri al/sayfa sıfırlama düzeltmeleri korunur. Mevcut yapılandırma dosyaları, Old/Classic varsayılanı, görüntü kalite/çözünürlük seçimleri ve özel Daniel host/model dosyaları değiştirilmez.

## Gerçek doğrulama kapsamı

`VALIDATION.json` bu aynı kaynağın 13 CPU iş akışı adımını, altı temiz PE çapraz derlemesini, 79 kurucu model-seçim vakasını ve 82 gerçek PowerShell komutuyla 34 kurucu kaydını bağlar. Kurulum matrisinde 30 uygulanabilir geçiş ve dört uygulanamaz kayıt ayrıdır. Yeni depolama/Vulkan vakaları ile profil/menü testleri ayrı raporlanır. `new-native/` kaynak başlığının gerçek Windows dosya sistemi, junction, Unicode, drive-root ve uzun modül yolu sınırlarını içerir. Eski `prior-native/` COM/WARP 13 vakası yeniden çalıştırılmış sayılmaz; yalnız değişmeyen beş kaynak dosyasının tarihsel kanıtıdır.

`prior-failed-gates/` önceki `6a92b2c` kaynağının başarısız tam kapı denemesini korur: 13 CPU adımı ve beş diğer PE derlemesi geçerken core derlemesi durmuştur; iç paket ve kurucu başlamamıştır. Önceki iki bileşen incelemesi ve yükleyici GREEN kaydı bu eski Git baytlarına aittir. Üçüncü bağımsız inceleme yalnız yeni başlık farkını kapsar. Eski başarılar güncel koşum yerine sayılmaz; önceki 13 adımlı workflow aynı baytlarla korunur.

`new-native/history/` ilk Windows denemesinin girdi hash denetiminde durduğunu, derleme ve 20 vaka koşumuna ulaşmadığını kaydeder. Önceki 24 hazırlık/payload dosyası ve başarısız gerçek API kaydı korunur. ANSI içeren özgün günlük, `RETRIEVED.json` içindeki `job_log` alanından UTF-8 olarak aynı baytlarla geri oluşturulur; SHA-256 ve boyutu ayrıca bağlıdır. Yerel checkout deneyi satır sonu dönüşümüyle hash uyuşmazlığını yeniden üretir; ilk uzak koşumun kesin nedenini kanıtlamaz. Bu tarihsel deneme sonraki Windows kabulünün yerine geçmez.

İkinci Windows denemesinde kaynak hash denetimi, MSVC derlemesi ve ilk dört vaka geçmiştir; uzun EXE'nin başlatılması beşinci vakadan önce hata verdiği için bütün koşum başarısız kalmıştır. 35 korunmuş hazırlık/payload girdisi, gerçek API kaydı ve dışarı alınan 20 metin kaydı da tarihsel olarak saklanır. Son kabul hâlâ 20 vakanın tamamını, uzun yolda 260 UTF-16 biriminden büyük gerçek yolu ve en az iki callback'i zorunlu tutar.

Model sınırlarında denetimli girdiler ve SDK callback'leri kullanılmıştır. Gerçek özel NeuralHub/Daniel host'u, model ağırlığı veya dönüştürücü yürütülmedi. Fiziksel GPU/oyun, görüntülenen üretilmiş kare, kalite, FPS ve doğal tam ürün başlangıcı kabulü açık kalır. Yeni Windows testi de yalnız ortak yol başlığını çalıştırır; AmdBridge dahil tam ürün uzun yol desteğini kanıtlamaz.

`upstream-audit/` güncel resmî kaynak denetimini kaydeder. Denetim Vulkan uyarlamasından önceki a7629f2 kaynağına aittir; oradaki eksik Vulkan bulgusu bu devamda kontrollü testlerle ele alınmıştır. Yerel Mochi hâlâ v0.0.7 tabanı ve seçilmiş v0.0.9 portlarıdır; tam stock v0.0.9/yedi model kabulü değildir. OptiScaler'ın diğer üç geniş master değişikliği bu dar porta alınmamıştır. Başka sürümlerin DLL'si özel kaynağın yerine konmamıştır.

## Tam kaynak geri yükleme

[Mevcut bağımsız kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) `Lemmylevni-2.0.0-Tam-Kaynak.zip` SHA-256 `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab`. Arşivdeki `restore.py --out YENI_KAYNAK_DIZINI` ile bağımsız bundle'dan taban `1005060dda55b2422bcc6be60dca8e52fd9b04e8` boş hedefe geri kurulur. Ardından:

```bash
python3 -B replay-checkpoint.py --repo YENI_KAYNAK_DIZINI --checkpoint source-checkpoint.json --sha256 12f56ff6afccefcf78ce3925acacc6bd3df29396420f17fa3adffc5f1c2dc7bf --commit fa558cc1ae7ff4007118d5fe14b51a8e75c8d355 --tree 97f89f9af144b39587e6c40faa4f181b43fac191 --record YENI_GERI_KURMA_RAPORU.json
```

Sekiz kaynak adımı özgün doğrusal commit zincirini ve bütün takipli dosyaları geri kurar. İlk yedi adım önceki donmuş checkpoint ile, ilk beş adım da önceki profil checkpoint'iyle aynıdır. `REPLAY-RESULT.json` gerçek bağımsız geri yükleme ve Git fsck sonucudur; testler geri yükleme sırasında tekrar çalıştırılmış sayılmaz. Bu klasörü barındıran GitHub commit'i üretim kaynak commit'inden farklıdır. Yeni ürün ZIP'i, release, özel host veya model ağırlığı içermez.
