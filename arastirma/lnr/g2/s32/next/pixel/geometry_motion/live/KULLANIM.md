# LNR geometri ve hareket araştırması • Windows x64

Aday araştırma aşamasındadır. Genel kabul açık. Bu kaynak arşivinde tek FP32 ağı ve açık kaynak oyun için kod bulunur. Windows, ekran kartı, hız, kararlılık ve görüntü hedefleri doğrulanmış değildir. Önce SHA-256 değerini karşılaştırın. Dosyaları kısa, boş ve yazılabilir bir klasöre çıkarın. Önceki pakete ve kişisel oyuna kurmayın.

Geometri yalnız tek örnekli WGL 3.3 uyumluluk yolunda işlenir. MSAA desteklenmez. D ve V oyun sırasında ek çizimden gelir. Kapsam karıştığı için varsayılan yarı saydam topun altında yüzey geçersiz kalır. Opak topun dönüşü de ayrı Linux tanısında ölçülür. Renk geçmişi yok. F3 açıldığında ilk karede önceki poz ve derinlik sıfırlanır.

İlk kurulum 64 bit Windows PowerShell 5.1, internet ve boş disk ister. Yerel Python, derleyici, SDL, Neverball 1.6.0 kaynakları ve sessiz oyun verisi içerik özetleri ile indirilir. PyTorch, eğitim dizini ve öğretmen gerekmez. Önbellek ve çalışma dosyaları paketin local dizininde kalır. Ölçümler için en az 4 GiB ek alan ayırın. Önceki komut tamamlanmadan diğerini başlatmayın.

```powershell
.\LNR.ps1 Kontrol
.\LNR.ps1 Kur
.\LNR.ps1 Dogrula -Offline
.\LNR.ps1 Oyna -Level easy -Height 1440 -Offline
.\LNR.ps1 Oyna -Level fence -Height 1080 -Offline
.\LNR.ps1 Test -Level easy -Offline
.\LNR.ps1 Olc -Offline
.\LNR.ps1 Uzun -Offline
.\LNR.ps1 GeriAl -Offline
.\LNR.ps1 Asil -Offline
.\LNR.ps1 Kur -Offline
```

| İşlem | Beklenen sonuç | Hata halinde |
|---|---|---|
| Kontrol | Platform, paket ve aday kimliği | Arşiv özeti, izinler, internet, PowerShell sürümü |
| Kur | Yalıtılmış özgün oyun ve tek aday yüklenir | Konsoldaki kaynağın pin ve önbellek uyarısını okuyun. Bozuk kurulumu ayrı tutun |
| Dogrula | Kurulum kimliği doğrulanır | Model ve paket dosyalarını özgün arşivle karşılaştırın |
| Oyna | F3 ile açıp kapatın. Başlıkta ad, özet ve ON/OFF görünür | Kapalı başlar. Oyun sırasında en az bir kez açın, oturum günlüğünü okuyun |
| Test | 320×180 otomatik F3, tam kare C++, HUD sonrası merkez ve ön tampon denetimi | local altındaki run.log, frames.csv ve varsa front.json |
| Olc | 1080p ve 1440p için 12 ayrı AB/BA/AB süreci | Hız planı ve raporundaki issues ve missed alanları |
| Uzun | 1440p sürekli, aç/kapa ve ayrı yeniden giriş süreçleri | İkinci rotada odak kaybı ve geri dönüş deneyin. Süre ve bellek raporunu kontrol edin |
| GeriAl | Yalnız doğrulanmış active kurulumunu kaldırır | Oyunu kapatın. Bozuk bütünlükte silme zorlamayın |
| Asil | Ayrı özgün oyun açılır | stock kimliği ve yerel oturum günlüğü |
| Kur -Offline | Eksiksiz, sağlam önbellekle yeni kurulum | Eksik nesne belirtilirse çevrimdışı deneme durur |

Ölçümde ağır iş, eğitim ve görüntü yakalama çalıştırmayın. A kapalı, B açık aynı ayarlardır. İlk 120 sunum, durağan fizik ve yanlış çözünürlük kuralları raporda ayrı işlenir. Her B için 60 FPS ve p99 16,667 ms tekil sınırları ile tüm çiftlerde sıfır gerileme ayrı kararlardır.

Ölçümün başında ayrı plan ve oturum içinde watch.json oluşur. Bağımsız yerel izleyici varsa watch.json içindeki oturum, PID, başlangıç, adaptör ve plan kimliklerini eşleştirerek süreç sonundan önce independent.json sağlamalıdır. record.py ve pixel_audit.py alanları denetler. Fiziksel gecikme doğrudan, GPU ve kuyruk süreleri ayrı ölçülür. VRAM ayrılmış bayt dizisidir. RAM bu değeri karşılamaz. Uzun oturumda kuyruk büyümesi, eski kaynağa erişim ve aygıt kaybı ayrıca incelenir. Harici izleyici, fiziksel gecikme düzeneği ve bağımsız inceleme arşive dahil değildir. Eksik veri kabul sağlamaz. WGL ön tamponu fiziksel ekran sonucu vermez.

Özetleri local altında *-report.json içinde okuyun. Haricen incelenmiş oturum defteri olmadan native onay verilmez. Kendi raporunuzun ledger değerini onay olarak girmeyin. Görüntü ve kişisel kayıtları paylaşmayın. Kaynak paketi Linux üzerinde üretilir. Windows komutları ve fiziksel ölçümler burada sınanmadı.
