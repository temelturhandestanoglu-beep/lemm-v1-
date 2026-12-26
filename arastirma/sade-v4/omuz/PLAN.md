# Shoulder ve hareketli yüzey

Önceki kayıt 47e6bc48. V3 yalnızca kontrol. V3 kaynakları ve 1.00 ile 2.00 uçları korunur. Geçiş için toplam görüntü hatası azalmalı, iz ve titreme kötüleşmemeli, yeni renk hatası veya artefakt oluşmamalı. Fiziksel ölçüm gelmeden FPS ve gecikme koşulu geçemez.

Guarded renk şeritli duvarda sekiz koşulun sekizinde V3’ten büyük dalgalanma verdi. İlk grupta aynı kontrol ve daha önce CPU’da sınanan Channel, Aligned ve Shoulder denenir. Diğer gruplar ayrı müdahaleleri ölçer. Önceki kayıtlarla karşılaştırılabilirlik için KPART ve JPART korunur. Ayrıca KPATH ve JPATH satırlarında ardışık fark, büyüme, sönme ve sıfırı geçtiğinde iki taraftaki küçük mutlak değerin iki katı olarak üç parçaya ayrılır. Toplamlar tam sayı olarak denetlenir. Her parçanın kenar ve iç yüzey katkısı ayrı ölçülür. Aynı koşuldaki daha kötü sonuç ortalamayla gizlenmez.
