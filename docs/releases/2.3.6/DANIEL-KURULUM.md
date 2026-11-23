# Daniel NR ve Daniel FG kurulumu

Daniel NR için NeuralHub 0.10.0-pre.1 hostu ve kullanıcıya ait NR modeli gerekir. Daniel FG, kullanıcıya ait FG modeliyle bağımsız çalışır. Yalnız FG için önceki v0.9.0-pre3 host desteği sürer. İki özellik aynı anda seçildiğinde 0.10 hostu ve iki modelin aynı veri dizinindeki indeks kayıtları gerekir.

1. Çalışan bir NeuralHub kurulumunuz varsa onu kullanın. İlk kurulumda isteğe bağlı `Ekler/NeuralHub_v0.10.0-pre.1.zip` içindeki kurucuyu Windows'ta kendiniz çalıştırabilirsiniz. Lemmylevni kurucusu bu kurulumu otomatik başlatmaz.
2. Kullanacağınız modelleri NeuralHub'ın normal içe aktarma yoluyla ekleyin. Veri dizinindeki `index.ini` dosyasında NR için `[nr]`, FG için `[fg]` bölümünde geçerli `File` ve `Sha256` kaydı bulunmalıdır. Mod seçili dosyanın SHA-256 değerini salt okunur biçimde doğrular. Yalnız seçtiğiniz özelliğin modeli gerekir.
3. Otomatik aramada kayıtlı NeuralHub kurulum yolları ve çalışan x64 çekirdeğin yanındaki `DanielMFG/runtime/neuralhub_host.dll` ile `DanielMFG/data/index.ini` kullanılır. Özel kurulumda `[DanielMFG]` altındaki `RuntimePath` host klasörünü, `DataPath` indeks klasörünü göstermelidir. x86 oyunlarda bu yollar x64 yardımcının görebildiği konumlar olmalıdır.
4. NR sayfasında dosyaları denetleyip Daniel motorunu seçin. Gerekiyorsa Daniel FG sağlayıcısını kendi bölümünden seçin. Ayarları kaydedip oyunu yeniden başlatın. Kalite, geçiş sayısı, yapı ve ton ayarları da açılışta hosta verilir.
5. Durum satırında eksik model, indeks, host kimliği veya taşıyıcı uyarısı varsa belirtilen öğeyi kontrol edin. Ürüne ait taşıyıcı `OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll` ve yanında `.dll.sha256` dosyasıdır. Eksikse Lemmylevni kurulumundan onarın. Bu dosyaları kullanıcı model dizinine taşımanız gerekmez.

Lemmylevni ek bir NR veya FG modeli dağıtmaz. Önceki sürümde bulunan kullanıcı tarafından sağlanmış isteğe bağlı NeuralHub arşivi korunur. Arşiv 46.927.379 bayttır ve SHA-256 değeri `0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e` olur. Kabul edilen 0.10 hostu 15.724.544 bayt, ABI 1 ve SHA-256 `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89` kimliğine sahiptir.

Dosyaların doğrulanması ile hostun açılması ayrı aşamalardır. Daniel'in aynı kare için değiştirilmiş bir kaynağı kopyaladığı gözlenirse görüntü kullanılabilir. Ölçülen olayın kapsamı ve gerçek model testinin durumu `OLCUM.md` içindedir.
