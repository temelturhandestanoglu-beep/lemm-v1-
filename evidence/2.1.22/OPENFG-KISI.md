# OpenFG ve kişi koruması

Kaynak karşılaştırması `work/lemmylevni-2.1.22` dalının `61846f325a507993dc4e08cc1cfc097a398b3105` kaydıyla yapıldı. Buradaki sonuçlar Linux üzerinde üretim kodunu kullanan CPU, ImGui ve SimpleIni sınamalarına aittir. Gerçek oyun kareleri, GPU sunumu veya fiziksel gecikme ölçülmedi.

## OpenFG

- Düzeltme öncesi, normal x64 Vulkan Native, yükseltmesiz NR ve Upscaler → OpenFG seçiminde Final Image sırasıyla Auto, kapalı ve açıkken açılış izinleri 0/0/1 idi. Düzeltme sonrası 1/1/1 oldu. Çocuk pencere yolunda gereken izinler ve çalışma zamanı denetimi korunur.
- Yalnız yükseltmesiz NR kutusunu değiştirmek, çalışan OpenFG ve FSRFG örneklerinde yeniden başlatma uyarısı vermiyordu. Her iki örnekte de uyarı göründü. 30.720 müdahalesiz çizimde değişiklik sayısı sıfır kaldı.
- Üç Vulkan anahtarı ile `PresentWithoutUpscaler` için açıkça kaydedilen kapalı seçimi Auto'ya dönüşebiliyordu. Yeni test seçilen değeri ve geçici oturum zorlamasını ayrı okur. 64 HUD ve Final Image disk turu, 320 API, giriş, çıkış ve seçim birleşimi ile yalnız NR'nin değiştiği sekiz kayıt ve açılış geçti. 700 yöntem seçimi ve yedi sağlayıcıya ait eski kayıt sınamaları korundu.
- 224 API ve köprü kararı, sekiz Vulkan ret durumu, oyun girdileri ve x86 yardımcı sürecinin Auto, kapalı ve açık tercihi sınandı. x86 Auto zorlaması yalnız oturum içindir. Başlangıçta API bilinmiyorsa karar gerçek API'ye kadar ertelenir. Bunlar yönlendirme kararlarını sınar. DX11 köprüsünün, Vulkan çiziminin veya oyun sağlayıcısının donanımda kare üretmesini kanıtlamaz.

## Kişi koruması

- Yerel olarak incelenen üç önceki standart arşivde (`Lemmylevni-2.1.22-Tam-Kurulum.zip`, `-2e5005e.zip`, `-503.zip`) yardımcı süreç, ONNX Runtime ve kişi modeli bulunmadı. Paketleme tarifinde bu isteğe bağlı bileşenler eklenmiyor. Dosya yerleri, kaynak derlemesi, model adları, lisans ve yerel test adımları [kullanıcı kılavuzunda](../../lemmylevni/OKU.md) yer alıyor. İkili dosya indirilmedi veya dağıtılmadı.
- Önce boş yardımcı dosyası eksik dosya sayılıyordu. Sade tek geçiş, kişi gücü ve ayrıntısı 1,00, maske kapalıyken kurulum sorunu gösteriliyordu. Son sınamada boş, eksik ve okunamayan dosyalar ayrıldı. Etkisiz tek geçiş dosyalara bakmadan bildirildi. 0,80 yalnız yükseltme öncesindeki deneme girdisidir.
- 100.000 tekrarda tek dosya taraması, kapalıyken 100.000 sorguda sıfır denetim gerçekleşti. Elle yeniden denetim sonucu önceden sekiz çizimin birinde, düzeltmeden sonra tek taramayla sekizinde göründü. Yardımcı süreç hatasıyla birlikte önceki etkinlik iletisinin gösterilmesi engellendi.
- Onarım, model değişimi, süresi geçmiş ve farklı nesilden maske denetlendi. 6.275 kare yaşı ve süre birleşiminde maske ağırlıkları başlangıç hesabıyla eşleşti. 21 profil döngüsünde Sade 2,00, ten, pozlama ve kişi gücü ile ayrıntısı korundu. 1.280 ten kontrolü geçti.
- Durum ekranı 308 piksel genişlikte, %100 ve %175 ölçeklerde Türkçe ve İngilizce sınandı. 50.000 yayımlama ve 50.000 okuma denendi. NR menüsü 34.803 kontrolü geçti.
- Windows'ta `person222.py` içindeki ayrı IPC sınaması bir test süreci kullanır. Gerçek yardımcı, lisanslı ONNX Runtime ve model bu ortamda yoktu. Gerçek modelle maske üretimi veya algılama kalitesi doğrulanmadı.

## Yerel tekrar

```sh
for test in menu_routes222 menu_round222 nr_menu218 person222 skin222 status222 menu_tr210
do
    python3 -B "tests/lemmylevni2/$test.py" || exit 1
done
python3 -B tools/i18n/i18n.py check
```
