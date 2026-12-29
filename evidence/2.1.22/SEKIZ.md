# 2.1.22 son inceleme ve sekiz düzeltme

İnceleme ve devam başlangıcı `61846f325a507993dc4e08cc1cfc097a398b3105` idi. Yerel çalışma ağacı temizdi ve uzak uçla aynıydı. [İlk karşılaştırmanın](REFERANS.md) `d0cff78` tabanı, 2.1.21 kaynakları ve önceki testler korunuyor. Bu belge yerel yazılım sonuçlarını anlatır. Son Windows koşusu ile indirilen arşivin özeti, o arşivi üreten kayda ait sonuç raporunda yer alır.

| Madde | Önce | Düzeltme ve denetim |
|---|---|---|
| 1. Ölçüm | Sabit 2× için 1.800 fırsatta tek ara kare veya tek tamamlanma başarılı sayılıyordu. | [Ölçüm ve maliyet](OLCUM-503.md) kontrolü kabul edip iki kaybı ayrı reddediyor. Çözünürlük, geçmiş, çalıştırma sıklığı ve etkin pikseller korunuyor. |
| 2. CoD2 | INT4 anahtarı teslim anında değişince 1/137 ve 1/141 eksik sonuç. | [Geçiş testi](GRID-DERINLIK.md) 0/137 ve 0/141. Kaynak kimliği ve son kurulan hedef de denetlenir. |
| 3. DX11 | Ters derinlik, kopyada düz kabul edilebiliyordu. | [Derinlik deneyi](GRID-DERINLIK.md) iki yönü ve belirlenemeyen yönü ayırır. Yön bilinmiyorsa yalnız #503 bekler. |
| 4. OpenFG | Yükseltmesiz Vulkan Native için menü ve açılış izinleri uyuşmuyordu. | [Profil testleri](OPENFG-KISI.md) açılış, bekleyen seçim, geçici değer, kayıt ve sonraki açılışı birlikte denetler. |
| 5. #503 açıklaması | Zamansal geçmiş kapalıyken genel bir bekleme veya kabul hatası görünüyordu. | [ImGui testi](../../tests/lemmylevni2/status222.py) üç yolda, iki dilde, iki görünüm ve ölçekte doğru gerekçeyi arar. |
| 6. Kişi koruması | Etkisiz güç, eksik dosya ve süreç sorunu karışıyordu. | [Durum ve dosya testi](OPENFG-KISI.md) ile [isteğe bağlı kurulum](../../lemmylevni/OKU.md). Standart ZIP harici modeli, çalışma zamanını ve isteğe bağlı kişi yardımcısını içermez. |
| 7. Model kanıtı | İşaretçinin dolu olması ölçümü başlatabiliyordu. | [Gönderim testi](../../tests/lemmylevni2/reuse217.py) kayıt, iptal, gönderim, kaynak yaşı, eski DLL ve hata yollarını ayırır. [Ölçer](../../tests/lemmylevni2/benchmark222.py) ilk geçerli kaynağı bekler ve kesilen ölçümü geçersiz sayar. |
| 8. Frame Reuse | Kalıcı kaynak hatasından sonra da filtre güncel kare ayırıyordu. | [Hata enjeksiyonu](../../tests/lemmylevni2/boil_pass222.py) tek hatadan sonraki 1.024 uygun kareyi, Boiling bağımsızlığını ve yenilenen bağlamı sınar. |

## Komut, kaynak ve tamamlanma

Kayıt, gönderim ve tamamlanma ayrı olaylardır. SR iş kimliği, komut listesi ve giriş eşleşmesi gerekir. Kaynağın güncel, gecikmeli, özgün geçiş veya belirsiz olduğu, işin kaynakları serbest bırakılmadan önce okunur. Aynı girdinin ikinci Evaluate çağrısı bekleyen ilk ölçümü ezmez. Gönderilmeden sıfırlanan listede ölçüm reddedilir. Geç iptal yeni bir durum neslini geçersiz kılmaz. Present ve SR için var olan çit gözlemi kullanılır. Bu bilgi tek başına değişen piksel sayısını veya fiziksel GPU süresini göstermez.

[Durum kodu](../../OptiScaler/dlssnr/Status222.h) gerçek derinliğin renk ve hareketten ayrı olmasını, hareketin etkin boyutunu, sıfır olmayan ölçeğini ve yön bilgisini dikkate alır. Birden fazla engel birlikte gösterilebilir. Zamansal geçmiş anahtarı kapalı olduğunda gücü artırmak bu engeli kaldırmaz. Kayıtlı seçim kendiliğinden değiştirilmez.

## Son kod incelemesi

- Hazır ağın ikinci kilit denemesinde kaybedilebilmesi, tamamlanmış hazırlık işinin karar sırasında devralınmasıyla giderildi. Farklı ayar veya uyumsuz dış yüzey için önceki sonuç yeniden sunulmaz.
- Liste iptali, model bilgilerinin kesilmesi ve yardımcı süreç durduktan sonra kalabilen maske yazısı ayrı hata enjeksiyonlarıyla yakalandı. Ayar değişimi ve eski bir biletin yeni oturumu geçersiz kılmaması sınandı.
- Tek karelik meşgul kaynak ile kalıcı arızanın etkileri ayrıdır. Boiling ve #503 bağımsız ve kapalı başlar. E yalnız deneydir. Deskriptör ve kaynakların ömrü korunur. Yeni çit, tamponlu kare, CPU–GPU beklemesi veya kare sınırı eklenmedi.
- [Kaynak denetimi](../../tests/lemmylevni2/timing_review217.py) bu turdaki farkları tam nesne kimliği ve ters değişikliklerle ayırır. Yeni OpenFG karar tablosu da tam kimlikle doğrulanır. Eski görüntü ve zamanlama kontrolleri önceki sabit değerleriyle çalışır.
- İki 2.1.22 kaydıyla karşılaştırmada Sade 1,00, 2,00 ve 3,00 için 240'ar kare aynı RGBA özetini verdi. Gerçek RenoDX, yazılımsal Vulkan ve deterministik vekil ağ kullanıldı. Bu sonuç Silver Optimized üzerinde fiziksel gecikme, gerçek oyun FPS'si veya kartta görüntü eşliği ölçümü sağlamaz.

Windows denetiminde [tekrar oynatma](../../tests/lab222/ghost_replay.cpp) türü `GhostReplayScene` olarak adlandırıldı. Böylece `warp214.h` içindeki `Scene` ile çakışmaz. Kaynaktan derlenen HLSL ve gömülü DXBC ayrı çalıştırılır. Eski 2.1.22 arşivinden yükseltme ve yeni arşivin tekrar kurulması da ayrı sınanır.
