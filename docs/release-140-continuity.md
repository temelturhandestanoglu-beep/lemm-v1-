# Lemmylevni 1.4.0 kaynak sürekliliği

Final-image NR, kaynak kimliğini dönen arka tamponlardan bağımsız olarak swapchain'in özel verisindeki `SourceStamp` ile izler. Yerel FG ve D3D11/D3D9 köprüleri bu damgayı kendi görünür zincirlerinde kurar. Aynı boyutlu iki kaynak ve aynı kaynağın iki nesli ayrı geçmişler kullanır.

- Depth yalnızca o karede gelen, aygıtı ve kopya biçimi eşleşen örnekten alınır. Yakalama boşluğunda veya depth kapatıldığında kılavuz dokusu sentetik değere temizlenir. Yeni gerçek depth geldiğinde kılavuzlar güncel örneği kullanır. Residual geçmişinin ağırlığı için geçerli akışla birlikte güncel gerçek depth veya aynı kareye ait F5 ret maskesi gerekir.
- Yerel FG'de iki özellik de kapalıysa, D3D11 köprüsünde gerçek giriş kopyası atlanırsa veya D3D9 sunucusunda kare işlenemezse gerçek giriş sahibi kendi damgasıyla geçmişi keser. TEST ve üretilen çıktı bu kesintiyi tetiklemez. Bekleyen GPU kaynaklarının ömrü mevcut kuyruk ve fence kurallarına bağlı kalır.
- Kaynak veya nesil, HUD'lu/HUD'sız giriş ve kullanılan warp grid'i değiştiğinde palet yeniden edinilir. Aynı girdide normal kamera hareketi paleti korur. Önceki döneme ait tamamlanmış okuma güncel paleti hazır gösteremez.
- Residual geçmişi kaynak dönemi, hazırlanmış model ve ayar nesli, ardışık runtime karesi ve ilgili kabul kaydıyla eşleşir. İşlenmeyen veya kanıtı eksik kare eski residual geçmişini yeniden yetkilendirmez.

CPU, SwiftShader ve Windows çapraz derleme kontrolleri çalıştırıldı. Fiziksel GPU, oyun içi görüntü ve kare zamanlaması bu çalışmada ölçülmedi.
