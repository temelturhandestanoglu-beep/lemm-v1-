# Duruş ve dönüş hatasını üçe ayırma

[Loopshade](LOOPSHADE-SCENE.md) bağımsız sınavında dört Orchard adayının da kamera durduktan sonraki RGB hatası 32 koşulun tamamında V3’ten yüksek. Bu sonuç görüldüğü için aşağıdaki ayrıştırma bir geliştirme tanısıdır. 3,00, yalnız CPU, olaylı akışın 32 koşulu. İlk puanları değiştirmez.

Her karede aynı X için hedef, vekil ağın art arda üç kez uygulanmış çıktısı. Şu üç hesabı hem sürekli hem de FP16 ve RGB8 saklamasından sonra ayrı inceleyeceğiz.

1. Aynı kareden iki geçişi de yeniden hesapla. Eksik katkı yok, tam güven, geçmiş farkı sıfır. Çıktıya A diyelim. Bir ek ağ geçişi gerektiren bu tanı uygulanabilir hız varsayımı taşımaz.
2. Asıl deneyde gösterime verilen P,Q’yu kullan. Güven yine tam, geçmiş farkı sıfır. Bu çıktı B. İçinde kısmi güven nedeniyle önceden doldurulan katkı bulunabilir.
3. Önceki sınavın değişmeyen girişleriyle gerçek aday çıkışı C. Girdi, hedef ve 12 çıkışın özeti önceki ölçümle birebir uyuşmalı.

Böylece C−hedef = (A−hedef)+(B−A)+(C−B). Sırasıyla aynı kare gösterimi, taşınan çift ve gösterim anındaki geçmiş işlemlerinin farkı. Aynı ayrımı hareketle eşlenen önceki hata çıkarıldıktan sonra da yapacağız. Her bileşenin toplam hatayla iç çarpımı ortalamada işaretli enerji katkısını verir. Toplamları MSE’dir. Negatif değer diğer terimlerin hatasının bir bölümünü telafi eder. Bu, müdahale sırasına bağlı bir ayrıştırma. Nedenlerin istatistiksel bağımsızlığı varsayılmıyor.

Tüm görüntü, karakter, saç, düz duvar, ortaya çıkan alan, ışık, gölge, dönüşler, duruş, son kare ve hatalı rehber ayrı tutulacak. Son karede A ve B aynıysa taşıma hatası kalmamış olabilir. Aynı RGB’nin yuvarlama nedeniyle görünmesini ayırmak için sürekli değerler de denetlenecek. V3 ve önceki V4’ler her durumda yalnız ayrı kıyas sütunları.
