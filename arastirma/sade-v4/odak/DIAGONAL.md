# Ayrı Vulkan sınavı • Eğik yarıklar ve geri dönüş

Aday kodu 33e774e kaydında donduruldu. Bu sınav daha sonra tasarlandı. 384 × 216 görünümde eğik, üç ince yarık ve tek taraflı açıklık içeren bir nesne çapraz ilerler, iki kare boyunca durur ve yön değiştirir. Duvar ya karanlık bir parlaklık eğimi ya da aynı eğimin yüksek karşıtlıklı doku ve ince çizgiler eklenmiş halidir. İlk iki koşul doğru hareket vektörleriyle, son iki koşulda ise öndeki nesnede her beş konumdan ikisinin vektörü silinerek çalışır. Duvarın hareketi hep sıfır. Derinlik kılavuzu açık. Adaylar bu maskelere veya sayaçlara erişemez.

Her aday için aynı vekil ağla nesneli görüntü ve boş duvar ayrı oynatılır. Duvarın yeniden görünmesinden sonraki ilk üç karede iki görüntü arasındaki mutlak kanal farkı sayılır. Dalgalanma, ikinci ve üçüncü karelerde bu işaretli farkın kareler arasındaki değişimidir. Duruşta aynı işlem bütün açık piksellerde yapılır. Henüz örtülmemiş alan için ayrı sayaç vardır. V3’te R−G ve B−G'nin ikisi birden sabitken, ardışık iki karede açık olan merkezde bunlardan birinin bir koddan fazla değişmesi yeni adım sayılır. V3 yalnız son ölçümde bir karşılaştırma maskesi sağlar.

Bu yeni yerel sınav, önceki yazılımsal Vulkan kayıtlarının arşiv eşitliğini veya fiziksel donanım kanıtını karşılamaz. Puanları eski CI toplamlarına girmemeli. Her vekil 4 koşul × 8 yöntem × 2 eş × 12 kare = 768 kare içerir.

Kaynaklar [sahne](diagonal.cpp) ve [derleme ve denetim](diagonal.py). Kurulumdan sonra depo kökünde `python3 -B arastirma/sade-v4/odak/diagonal.py "$V3DIR"` çalıştırılır. Tüm shader kaynaklarının statik denetim kaydıyla eşleşmesi, ağ girdileri ve çağrı sayıları, oyun RGB'si, sürüm, yeniden başlatmalar ve maske sayıları kontrol edilir.
