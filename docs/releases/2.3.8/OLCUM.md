# Lemmylevni 2.3.8 doğrulama kayıtları

| Kayıt | Denetlenen kapsam |
| --- | --- |
| `TEST-SONUCLARI.json`, `evidence/2.3.8/cpu` | Arşiv kaynağına bağlı CPU iş akışının komut, çıkış kodu ve günlükleri |
| `evidence/2.3.8/*-build.json` | Windows hedefli yedi bileşenin derleme makbuzları |
| `evidence/2.3.8/source-manifest.json` | Kaynak revizyonu ve dosya SHA-256 envanteri |
| `delivery-receipt.json` | Dış teslim makbuzu, ZIP kimliği ve PowerShell test kayıtlarının SHA-256 bilgisi |

Kurucu matrisi 2.3.1 taban geçişi dahil 34 senaryoyu çalıştırır. x64
ve x86 yaşam döngüsü, özgün **2.3.7 NR Dahil** teslimi
(`fabf2633a28f2a3a88f929a0bf61e06428fe5a73`) üzerinden etkin Daniel
profiliyle yükseltme, geri alma, yeniden uygulama ve kaldırmayı sınar.
Ek `settings-retry/results.json` kaydı normal Daniel geçiş tercihi 3'ün
yükseltmede korunmasını, sonradan kaydedilen kapalı Fast ve 2,30 kuvvet
ayarının yeniden kurulum ve geri almada bayt düzeyinde korunmasını
sınar. Kullanıcı dosyası örnekleri model ve ayar korumasını denetler. Tek KUR doğrulamasında ayrıca gerçek resmi host ile NR ve FG model dosyaları boyut ve SHA-256 üzerinden denetlenir.

PowerShell işlem sınamaları, 2.3.7 yükseltmesinden sonraki geri almayı, kaldırmayı, x86 yardımcı süreç dizinini ve tanınan bağımsız `winmm.dll` dosyasının geri yüklenmesini kapsar. Yayınlama sonrasına yerleştirilen hata, işlem günlüğünden kurtarma yolunu çalıştırır. Bu denetimler Linux üzerinde yürütülür. Yerel Windows kurucusunun çalışması ve ilk kullanımda GPU'nun ağırlıkları değerlendirmesi için ayrıca Windows ve fiziksel GPU gözlemi gerekir.

48.384 satırlık yapılandırma taraması, 2.3.8 geliştirme kaydında üretim kodunun NR/FG seçimlerini, API kısıtlarını ve koşula bağlı yönlendirmeyi sınıflandırır. Satır sayısı oyun veya GPU oturumu sayısı olarak kullanılmaz. Belirli bir cihazdaki destek ve kare sunumu, o cihazın yürütme kaydıyla değerlendirilir.

Canlı ayar regresyonları gerçek Config seçeneklerini, ImGui kontrollerini
ve özel INI yazımını çalıştırır. İstenen ayarın hedef dosyaya yazılması,
Windows'ta gerçek vendor hostun onu kullandığına dair ölçüm sağlamaz.
Shader derlemesi ve varsa yazılım GPU çalıştırması ayrı günlüklerle
raporlanır. Eski 2.3.7 WARP sonuçları kendi kaynak kimliklerinde kalır.

Fiziksel RX 9070 XT oyunu, görüntü kalitesi, FPS ve monitör sunumu
ayrı ölçüm kapsamıdır. Sonuçları yorumlarken makbuzlardaki çalışma
ortamı ve kaynak kimliğini kullanın.
