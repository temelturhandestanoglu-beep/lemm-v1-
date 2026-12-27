# Ayrı Vulkan sınavı • Eğik yarıklar ve geri dönüş

Aday kodu 33e774e kaydında donduruldu. Bu sınav daha sonra tasarlandı. 384 × 216 görünümde eğik, üç ince yarık ve tek taraflı açıklık içeren bir nesne çapraz ilerler, iki kare boyunca durur ve yön değiştirir. Duvar ya karanlık bir parlaklık eğimi ya da aynı eğimin yüksek karşıtlıklı doku ve ince çizgiler eklenmiş halidir. İlk iki koşul doğru hareket vektörleriyle, son iki koşulda ise öndeki nesnede her beş konumdan ikisinin vektörü silinerek çalışır. Duvarın hareketi hep sıfır. Derinlik kılavuzu açık. Adaylar bu maskelere veya sayaçlara erişemez.

Her aday için aynı vekil ağla nesneli görüntü ve boş duvar ayrı oynatılır. Duvarın yeniden görünmesinden sonraki ilk üç karede iki görüntü arasındaki mutlak kanal farkı sayılır. Dalgalanma, ikinci ve üçüncü karelerde bu işaretli farkın kareler arasındaki değişimidir. Duruşta aynı işlem bütün açık piksellerde yapılır. Henüz örtülmemiş alan için ayrı sayaç vardır. V3’te R−G ve B−G'nin ikisi birden sabitken, ardışık iki karede açık olan merkezde bunlardan birinin bir koddan fazla değişmesi yeni adım sayılır. V3 yalnız son ölçümde bir karşılaştırma maskesi sağlar.

Bu yeni yerel sınav, önceki yazılımsal Vulkan kayıtlarının arşiv eşitliğini veya fiziksel donanım kanıtını karşılamaz. Puanları eski CI toplamlarına girmemeli. Her vekil 4 koşul × 8 yöntem × 2 eş × 12 kare = 768 kare içerir.

Kaynaklar [sahne](diagonal.cpp) ve [derleme ve denetim](diagonal.py). Kurulumdan sonra depo kökünde `python3 -B arastirma/sade-v4/odak/diagonal.py "$V3DIR"` çalıştırılır. Tüm shader kaynaklarının statik denetim kaydıyla eşleşmesi, ağ girdileri ve çağrı sayıları, oyun RGB'si, sürüm, yeniden başlatmalar ve maske sayıları kontrol edilir.

## Sonuçlar

Her satırın ilk beş ölçüsü sekiz koşul ortalaması, parantez içi V3’ten kötü koşul sayısıdır. Son iki sütunda toplam yeni renk adımı ve tek merkezdeki en büyük adım gösteriliyor.

| Yöntem | İz | İlk açık kare | Dalgalanma | Duruş | Henüz örtülmedi | Yeni adım | En büyük |
|---|---:|---:|---:|---:|---:|---:|---:|
| V3 | 1,11370 (0) | 1,28988 (0) | 0,45176 (0) | 0,07389 (0) | 0,05139 (0) | 0 | 0 |
| Shield | 1,05044 (2) | 1,22806 (4) | 0,47901 (5) | 0,06492 (0) | 0,04201 (0) | 8.832 | 8 |
| Track | 1,08798 (4) | 1,29961 (6) | 0,52695 (8) | 0,06737 (0) | 0,04211 (0) | 9.537 | 22 |
| Settle | 1,13478 (6) | 1,35898 (8) | 0,54718 (8) | 0,07174 (2) | 0,04385 (0) | 17.893 | 14 |
| Joint | 1,26671 (6) | 1,47165 (6) | 1,20772 (8) | 0,16843 (8) | 0,05318 (7) | 86.483 | 22 |
| Radial | 1,17431 (8) | 1,40343 (8) | 0,81528 (8) | 0,10622 (8) | 0,04696 (2) | 46.002 | 15 |
| Collar | 1,26992 (6) | 1,47953 (6) | 1,18956 (8) | 0,16538 (8) | 0,05244 (6) | 84.554 | 20 |
| Rebuild | 1,25009 (6) | 1,45518 (6) | 1,13394 (8) | 0,15835 (8) | 0,05263 (6) | 76.103 | 21 |

Yeni açılmayı kullanan dört yöntem de sekiz koşulun tamamında dalgalanmayı ve duruş hatasını artırdı. Radial’da doğru vektörlerle dahi iki vekil ve iki dokuda 22.921 yeni renk adımı görüldü. Eksik vektörlerle 23.081 adım oluştu. Joint’in 22 kodluk tepe örneklerinden biri ikinci karede (x=30, y=42) alternatif vekil ve bozuk vektörlü dokuda görüldü. Kare sayımı sıfırdan başlıyor.

Yeni adım toplamı biricik piksel sayısı değildir. Aynı yer farklı karelerde yeniden sayılır. Çıktı adımının hangi bölümünün iki artışta zaten bulunduğunu incelemek için aynı maskede giriş ve çıkış ayrı tutulmalı. [Ölçümler](evidence/diagonal.json) ve [özet denetimi](diacheck.py).
