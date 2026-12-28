# Sahne ölçümü ve önce/sonra

## Kullanım

Alt çubuktaki **Ölçüm** düğmesiyle başlatın. Menü kapanır. NR açıksa ilk çıktı beklenir. 3 saniye yerleşmenin ardından 90 saniye boyunca aynı sahnede kalın. Sonucu görmek ve kopyalamak için tekrar **Ölçüm** düğmesine basın. Çalışırken aynı düğme iptali açar. Menü açılır, sağlayıcı, çözünürlük veya izlenen ayarlar değişirse sonuçta uyarı görünür. Yeni özellikler açılışta kapalıdır ve INI’ye yazılmaz.

| Kaynak | Ölçülen olay | Sınır |
|---|---|---|
| XeFG | Gerçek sunumdan dönen SDK durumu | Geçersiz işaret veya eksik sayı toplam FPS’yi belirsiz bırakır. |
| OpenFG kendi sunucusu | Gerçek kare ve başarıyla sunulan ek kareler | Kuyruğa eklenmek yeterli değildir. |
| OpenFG yalnız FFX | Başarılı gerçek giriş | Üretilen sayı bilinmez. |
| FG kapalı | DXGI, D3D9, Vulkan veya OpenGL sunumuna giriş | Ekranın kareyi gösterdiğini kanıtlamaz. |
| 32 bit oyun | Yardımcı süreçteki yukarıdaki kaynak | Oyun sürecinin iç zamanları ölçülmez. |

Gerçek FPS, geçerli aralık sayısının toplam etkin saniyeye bölümüdür. 3 saniyeyi aşan kesintiler ayrı sayılır. En yavaş yüzde birlik dilimde örnek sayısı yukarı yuvarlanır. FPS bu aralıkların ortalama süresinin tersidir. P99 en yakın üst sırayı kullanır. En uzun üç aralığın bitişleri ölçüm başlangıcına göredir. 100 aralıktan az veride FPS raporlanmaz. Ölçüm GPU zamanı, fiziksel ekranın gösterdiği hız veya oyun içi gecikme iddiası taşımaz.

## Aynı karenin iki tarafı

Temel ve gelişmiş NR menülerindeki **Önce / sonra çizgisi** açıldığında özgün oyun görüntüsü solda, işlenmiş görüntü sağda kalır. Menü açıkken çizgiyi veya yüzde kaydırıcısını kullanın. Çizgi son görüntüde, modelin gerçekten çalıştığı ve aynı kaynağı gösterdiği doğrulanırsa çizilir.

1. Present önce girdiyi saklar. Hareket, derinlik, FG kılavuzları, ağ, geçmiş, korumalar ve normal birleştirme her zamanki sırada çalışır.
2. Çalışma zamanı gönderim sırasında girdi ve sonuç kimliklerini bildirir. Bu anda yaş sıfır, kimlikler eşit, tanılama temiz, model etkin ve renk aktarımı uyumlu olmalıdır.
3. Mevcut girdinin yalnız sol sütunları son görüntüye kopyalanır. Aynı kuyruk, kare ayırıcısı ve bitiş sinyali kullanılır. Karşılaştırma kendi doku geçmişini oluşturmaz. İki kaynak da önceki D3D12 durumuna döner. Yüzde sıfırda kopya gerekmez. Kapalıyken ek liste gönderilmez.

Kırpılmış veya değişen yüzey, gecikmiş cevap, eksik kimlik, HDR ve belirsiz aktarım tam NR çıkışını korur. Oyun komut listesine kaydedilen yükseltici içi NR, karenin gönderilmiş kimliğini o noktada doğrulayamaz. Bu durumda çizgi devreye girmez ve menüde neden görünür. Ayrı bir model çağrısı, ikinci yükseltme veya geçmiş değişimi yapılmaz.

## Doğrulama

Devir taslağında menü bağlantısı yoktu ve ilk test bu noktada başarısız oldu. Sağlayıcının yalnız ilk harfi kullanılıyor, kuyruk ve sunum ayrılmıyordu. Yeni kapı tam sağlayıcı ve aşamayı, ardından üreticiyi denetler. Eski üreticinin geç kalmış çağrısı yeni ölçüme yazamaz. Örnek alanı 131.072 aralıkla sınırlıdır. Sıralama ve pano aktarımı yalnız modül ömrünü tutan Windows iş parçacığı havuzunda yürütülür.

- Linux üzerinde `python3 -IB tests/lemmylevni2/benchmark222.py` ASan ve UBSan ile geçti. 4.500 adet 20 ms aralık, aralık başına iki doğrulanmış ek kare ile 50 gerçek ve 150 toplam FPS verdi. Bunlar sentetik saat girdileridir. Bir bilinmeyen sayı toplamı gizledi. 213,961 ve 154,605 ms iki aralık eşiği aştı. 50 ms dahil edilmedi. P99 bu örnekte 50 ms çıktı. Geri giden saat, üretici değişimi, tampon taşması, yarış, iptal, yeniden başlatma, model bekleme ve sahte pano denetlendi.
- `nr_menu218.py`, `nr_control220.py`, `menu_owner221.py`, `menu_fence220.py`, `input_return220.py`, `profile221.py`, `fg221.py`, `capture216.py`, `references216.py`, `diagnostics220.py`, `events213.py`, `bridge221.py` ve `tools/karsilastir221.py --self-test` yerel kontrolleri geçti.
- `tests/divider222_warp.cpp` Windows üzerinde gerçek D3D12 kopyasını 45 durumda RGBA8, BGRA8 ve RGB10A2 için denetler. 643, 2560 ve 193 piksel genişlikte kapalı, yüzde 0/50/100 ve tekrar kapalı dizisinin her baytı karşılaştırılır. Çalıştırma kanıtı CI günlüğüdür. Fiziksel GPU, oyun, fare ve gerçek pano kabulü bu CPU denemelerinden çıkarılamaz.

GPL-3.0 tasarım kaynakları [OpenNR ölçümü](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/commit/57378a2b6e34cf4099998a775a3a020343545c07) ve [AMD çizgisi](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/commit/66498b53348c2ddf44ef17558d1da9bbcc0cc7b8). Ürüne özgü uygulama Lemmylevni’nin sayaçları ve kayıt sonrası kare kimliği denetimine dayanır.
