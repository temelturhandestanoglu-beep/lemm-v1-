# 2.3.8.3 doğrulama kapsamı

Paketin kabulü aynı temiz kaynak kimliğine bağlı `TEST-SONUCLARI.json`,
`evidence/2.3.8.3/` ve dış `delivery-receipt.json` kayıtlarıyla belirlenir.
Önceki sürümün başarılı koşusu yeni sonuç sayılmaz.

| Alan | Aranan kanıt |
| --- | --- |
| Kaynak | Commit, Git ağacı ve bütün izlenen dosyaların kanonik SHA-256 envanteri |
| Native derleme | Aynı kaynaktan yedi bileşen; doğru x64/x86 PE, export, shader ve temiz derleme makbuzları |
| F5 | Aynı sunumun SDK durumuyla doğrulanmış reset sonrası tek toparlanma; kapalı/hatalı SDK, kesim, boşluk, başarısız tag/Present ve eski nesil reddi |
| Daniel NR | Kendi gerçek kaynak listesinden kuyruk devri ve geri dönüş; alakasız liste, cihaz, epoch ve eski serial reddi |
| Daniel MFG | Sonraki açılış tercihi, eşzamanlı yol snapshot/güncelleme, değişen yolların yeniden değerlendirilmesi ve özel model/runtime ayrımı |
| Tam otomatik iş akışı | Güncel YAML adımlarının tümü, gerçek çıkış kodları ve günlük SHA-256 kimlikleri |
| Kurucu | Gerçek PowerShell süreçleri; x64/x86 yükseltme, yeniden uygulama, geri alma ve ayar/model koruma |
| Teslim | ZIP ve açılmış paket envanteri, aynı kaynak kimliğine bağlı kurucu ve native dosyalar |

CPU testleri üretim fonksiyonlarını kontrollü işletim sistemi/SDK sınırlarıyla
çalıştırır. Yazılımsal Vulkan varsa kendi makbuzunda ayrı belirtilir.
Windows hedefli çapraz derleme Windows oyun çalıştırması değildir.
Kurucu testleri Linux PowerShell ve sentetik oyun klasörleri kullanır;
özgün host dosyası kimliği doğrulanır, vendor GPU çıkarımı çalıştırılmaz.

Fiziksel RX 9070 XT, gerçek Warhammer/Black Flag oturumu, sürekli FPS,
1% low, gecikme, ghosting ve monitörde gösterilen ara kareler bu ortamda
ölçülmedi. Bu nedenle kullanıcıdaki üç şikâyetin tamamının kesin çözüldüğü
bu makbuzlardan çıkarılamaz.
