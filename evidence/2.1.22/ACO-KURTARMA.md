# 2.1.22 ACO hata kurtarma

Başlangıç kaydı `ed33f8780f461226049fad831bfbc70a63ae0da3`. ACO içe aktarımı `nr::binary::check` ile sayısal sonucu saklıyor. `create_or_default` üç hata için istisna tipini koruyor. `KindOf(const std::exception&)`, `import binary: -1` gibi bir mesajda eski `VkResult=` biçimini bulamadığı için `Other` döndürüyordu. Üründe yalnız `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp` içindeki bu sınıflandırıcıya iki satır eklendi. Önce `NrError`, ardından `VkFailure.result` için var olan `KindOf(VkResult)` kullanılıyor. Metin ve kod çeliştiğinde kod geçerli.

| Girdi | Önce | Sonra |
|---|---|---|
| RAM −1 | Other, tekrar yok | OutOfMemory, 5 / 30 / 120 sn |
| VRAM −2 | Other, tekrar yok | OutOfMemory, 5 / 30 / 120 sn |
| Cihaz kaybı −4 | Other, oturum açık kalıyor | DeviceLost, oturum duruyor, tekrar yok |

## Yeniden üretim

- `python3 -IB tests/lemmylevni2/aco_recovery222.py --root <kaynak>` aynı test ve `aco_recovery222.inc` ile başlangıç kaydından alınan kaynakta çalıştırıldı. Derleme başarılı oldu. A01, A02, A03, A04, A08, A09, A10 beklentileri sağlanmadı. Çıkış kodu 1. Eski tek seferlik metin testi bu durumda da geçti.
- Düzeltme sonrası A01–A14, C++20, uyarılar hata kabul edilerek ASan ve UBSan ile geçti. Taşınabilir türler ve Vulkan başlıklarıyla iki çalıştırmanın sonuçları aynı. `.github/workflows/lemmylevni-2.yml` içindeki zorunlu `test217` işi yeni testi çalıştırır.
- Test, `network_switch.cpp.in` içindeki CPU düzeneğini paylaşır. Gerçek istisnaları, sınıflandırıcıyı, Build yakalama ve sonuç yazımını, ağ ve geometri anahtarlarını, Hold, Install, BuildFailed, EnsureNetwork, EnsureFrameNetwork, Guard, Failed ve Lose kesitlerini derler. Saat, işçi, ayırıcı, donanım ve kuyruklar taklittir. Cihaz kaybında ilk işaret bir kez en büyük değere getirildi. Sonraki çağrılar yeni kurulum başlatamadı.
- İki bellek hatası için ayrı ayrı ilk giriş ve üç tekrar, her sınırda −1 / 0 / +1 ms, dördüncü hatadan bir gün sonra engelleme, başarıdan sonra ilk süreye dönüş, farklı model, boyut veya biçimde yeni bütçe kontrolü geçti. Uyumlu ağ ve geçmiş, ayrı ve ortak kuyrukta korundu. Uyumsuz tampon ve rezervasyon isteği yanlış başarı üretmedi. Bütçe reddi 10 saniye, geçersiz argüman beklemesi yalnız `invalidToo` ile etkin.
- A13, gerçek tam ağ `create_or_default` ve Build’in iki geri dönüş dalıyla çalışır. Gerçek uyumsuzluk sınıfında standart ağ, gerekirse sürücü derleyicisi seçildi. Üç geçici hata kendi başına ACO’yu kalıcı kapatmadı. İçe aktarım ve sürücü çağrıları CPU üzerinde taklit edildi. Üçüncü tarafın kimi FP16 yolları hataları sınıflandırıcıya gelmeden yerel olarak ele alır. Bu yollar değiştirilmedi.
- `tests/lemmylevni2/timing_review217.py` içinde yalnız ilgili dosyanın ters yaması güncellendi. `2336d7064b11e878a191871e1f322f19f5911af2` adayından `c798adc1f1bea1db1467675eafd2ae8b86c199ac` girdisi birebir geri alındı. 5.000 ms sınırını veya sınıflandırmayı ayrıca değiştiren iki kopya reddedildi.

Sade, Boiling Filter, Silver Optimized seçimi, katmanlar, hareket, zamanlama, kurulum ve üçüncü taraf kodu aynıdır. Gerçek bellek tüketilmedi veya cihaz düşürülmedi. Fiziksel kart, oyun kararlılığı, görüntü ve gecikme hakkında bu testten sonuç çıkarılamaz.
