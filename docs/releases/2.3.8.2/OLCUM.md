# Lemmylevni 2.3.8.2 doğrulama ve kanıt kapsamı

Bu belge kabul koşullarını tanımlar. Bir kapının başarılı olduğunun tek
otoritesi, dağıtılan paketteki `TEST-SONUCLARI.json`, ilgili
`evidence/2.3.8.2/` kayıtları ve paketin dışındaki
`delivery-receipt.json` dosyasıdır. Kayıtlar aynı kaynak commit'ine ve aynı
paket kimliğine bağlı olmalıdır. Eksik kayıt, başarısız sonuç veya kimlik
uyuşmazlığı o kapıyı kapatmaz. Kaynak belgesinin başlığı veya önceki sürümün
test sonucu başarı yerine kullanılamaz.

| Kapı | Makbuzda aranacak kabul koşulu |
| --- | --- |
| Kaynak kimliği | Temiz ürün commit'i, Git ağacı, tam dosya envanteri ve sabit checkpoint'lerle geri yüklenmiş GitHub kaynak yedeği birbiriyle eşleşir. |
| Yedi native bileşen | Yedi bileşen aynı kaynaktan temiz derlenir; binary kimliği, PE mimarisi, export ve ilgili shader kontrolleri başarılıdır. |
| Tam CPU iş akışı | Güncel YAML komutlarının tamamı çalışır; her grubun çıkış kodu ve günlük SHA-256'sı kayıtlıdır. |
| Kurucu matrisi | Gerçek PowerShell süreçleriyle her senaryo çalışır; senaryo makbuzları ve değişmeyen girdi kimlikleri doğrulanır. |
| x64/x86 yükseltme ve geri alma | Tam b332/2.3.8.1 tesliminden yükseltme, yeniden uygulama ve geri alma yaşam döngüsü doğru paket kimliklerini korur. |
| Model ve ayar koruması | Kullanıcı dosyaları, DataPath/RuntimePath ve tercih örneklerinin baytları korunur; normal 3 geçiş, kapalı Fast ve 2,30 kuvvet örneği varsayılan ayara dönüştürülmez. |
| Tam paket | Tam kurulum ZIP'i, GitHub kaynak yedeği, iç kanıtlar ve dış teslim makbuzu aynı ürün commit'ine bağlanır; paket ve arşiv mühürleri doğrulanır. Teslim raporu bu kimliklerin bağlantısını kaydeder. |

Grup ve vaka sayıları gerçek makbuzlardan okunur; burada sabit başarı
sayısı kullanılmaz. Odaklı geliştirme testleri, son temiz kaynak üzerinden
tam iş akışının çalıştırılması yerine geçmez. Derleme kayıtları
`evidence/2.3.8.2/*-build.json`, CPU günlükleri
`evidence/2.3.8.2/cpu` ve kaynak envanteri
`evidence/2.3.8.2/source-manifest.json` altında bulunur.

## Bu makbuzların kanıtlamadığı sonuçlar

Fiziksel RX 9070 XT üzerinde F5 + FG'nin ilk hazırlık ve sürekli çalışma
FPS/kare zamanı sonucu, görüntü kalitesi, Anti-Lag 2 gecikmesi ve monitöre
ulaşan kare sayısı bu sürüm için kanıtlanmış değildir. Daniel MFG'nin
gerçek oyunda başlatıldığı, modelin GPU'da çalıştığı ve üretilen çıktının
ekrana ulaştığı da kanıtlanmış değildir. Native rol adaptörünün CPU testi,
bu fiziksel sonuçların ölçümü değildir.

Kurucu sınamaları Linux üzerinde gerçek PowerShell ve sentetik oyun
klasörleri kullanır. Host fixture'ı özgün dosya kimliğiyle doğrulanır;
Windows kurucusu, gerçek vendor host ve GPU çıkarımı bu testlerde çalışmaz.
Yazılımsal Vulkan çalıştırılmışsa kendi makbuzunda ayrı kayıtlanır.
Kaynakta kılavuz beklemesinin, tanı sınırlarının ve rol eşleştirmenin
doğrulanması fiziksel oyun ölçümü olarak yorumlanamaz.
