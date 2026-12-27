# Filament · 36 geliştirme koşulunda temiz eş ve ayrıntı

**Temiz eş, altı yaşın tamamında 422.176 merkezin 422.176’sında Echo ile aynı.** Olaylı görüntülerde 31.660 merkezin en az bir yaşında RGB değişti. Filament’in ortalama RGB kenar hatası düştü. Buna karşın V3’te renk değişiminin sıfır olduğu geçişlerde Echo’ya göre 2.273 yeni büyük renk adımı oluştu, 1.073’ü kayboldu. Net artış 1.200. Artışın kaynağı saçak grubu.

[Seçim](evidence/selection27.json) · [Ölçüm kaydı](evidence/clean27.json) · [Betik](clean27.py) · [Sınamalar](test_clean27.py)

Güç 3,00. Yalnız seçilen Filament ve karşılaştırma için V3 ile Echo ölçüldü. Önceki 8 duvar, 12 kamera ve 16 saçak koşulunun tümü geliştirmeye açık. Bu denetim yeni çekim, yeni hedef veya kabul eşiği eklemiyor.

## Eşlik ve renk adımları

Sabit V3 rengi, olaylı görüntüde R−G ve B−G değerlerinin aynı merkezde ardışık iki yaşta değişmemesi anlamına geliyor. Adım, bu iki farkın değişiminden mutlak değeri büyük olanı. Sıfır ve bir kod da sayıldı. Son iki sütun V3’ün sabit olduğu aynı adreslerde bir kodu aşma durumunun Echo’dan Filament’e geçişte nasıl değiştiğini gösteriyor.

|Grup|Temiz eş Echo ile aynı / merkez|V3 sabit|Filament 0|1|>1|Echo >1|Yeni|Giden|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Duvar|208.268 / 208.268|588.444|565.915|21.357|1.172|1.351|29|208|
|Kamera|78.132 / 78.132|223.570|198.898|19.191|5.481|5.634|87|240|
|Saçak|135.776 / 135.776|361.248|342.977|14.424|3.847|2.315|2.157|625|
|Tümü|422.176 / 422.176|1.173.262|1.107.790|54.972|10.500|9.300|2.273|1.073|

- Echo rengi sabit olan 1.664.048 geçişte Filament 1.661.175 kez sıfır, 1.409 kez bir kod, 1.464 kez birden fazla kod değiştirdi. Tüm 2.110.880 geçişte Filament renk adımının büyüklüğü Echo’ya göre 27.038 kez küçük, 2.068.733 kez aynı, 15.109 kez büyük.
- V3’te üç RGB kanalı da sabit olan 1.142.148 geçişte Filament 1.084.450 kez sıfır, 49.917 kez bir kod, 7.781 kez birden fazla kod değiştirdi. Echo’nun son sayısı 6.425. Filament’te yenileri 1.821, gidenleri 465.
- Temiz eşin 2.533.056 RGB örneği Echo ile birebir. V3 ile altı yaşın tamamında aynı kalan merkez sayısı 14.986. V3 ve Filament arasındaki temiz görüntü farkı tek başına doğruluk ölçüsü vermiyor.

## Uzamsal ayrıntı

Yalnız ilk açılma karesi aynı yatay ve düşey komşular kullanıldı. Her komşu çifti altı yaşta ölçüldü. Her yöntemde olaylı kenar vektöründen aynı yöntemin temiz eşteki kenar vektörü çıkarılıyor. RMS, bu farkın bileşen başına kare ortalamasının karekökü. RGB üç bileşen, renk ise R−G ve B−G olmak üzere iki bileşen kullanıyor. Grup toplamında her çift ve yaş eşit ağırlıkta. Birim RGB8 kodu.

|Grup|Çift × yaş|RGB V3|Echo|Filament|Renk V3|Echo|Filament|
|---|---:|---:|---:|---:|---:|---:|---:|
|Duvar|2.451.648|1,23639|0,54396|0,54065|0,94298|0,48555|0,48876|
|Kamera|863.388|3,25585|1,06291|0,96380|3,14091|1,26559|1,23757|
|Saçak|1.217.568|1,92490|2,01003|1,22368|2,19280|2,18686|1,58535|
|Tümü|4.532.604|1,95995|1,20854|0,85865|1,91096|1,31045|1,04695|

Filament’in RGB kenar hatası V3’ü aşan koşul yok. Renk kenar hatası base/flat/walk30 koşulunda V3’ü aşıyor. Echo ile karşılaştırıldığında RGB hatası alt/dark/rise, renk hatası base/dark/rise ve alt/dark/rise koşullarında daha büyük.

Temiz eşin RGB kenar RMS değeri Filament ve Echo’da 32,27180. Olaylıda Filament 32,18258, Echo 32,06112. Temiz eşteki renk kenarı RMS 16,88520, olaylıda Filament 16,90874 ve Echo 16,87885. Toplam kenar enerjisinin korunması yerel ayrıntı kaybını dışlamıyor.

### Yeni yerel kayıplar

Kayıp, temiz eşteki sıfırdan farklı kenarın olaylı görüntüde sıfır olması. Terslik, olaylı ve temiz kenar vektörlerinin iç çarpımının negatif olması. Yeni kenar, eşin düz olduğu bir çiftte olaylı görüntünün sıfırdan farklı kenar taşıması. Her olay, ilgili karşılaştırıcıda aynı adreste ve yaşta o durum yoksa yeni sayılıyor. Parantez içi, yaşlar bir kez sayıldığında etkilenen ayrı komşu çifti sayısı. Koşullar birbirinden ayrı tutuldu.

|Kanal ve karşılaştırıcı|Yeni terslik|Yeni kayıp|Yeni kenar|
|---|---:|---:|---:|
|RGB · V3|2.660 (2.582)|11.392 (9.318)|31.107 (27.758)|
|RGB · Echo|43 (36)|33 (31)|63 (63)|
|Renk · V3|13.901 (11.652)|26.580 (23.855)|47.208 (35.296)|
|Renk · Echo|190 (176)|46 (44)|69 (69)|

Echo’ya göre RGB’de 360 terslik ve 283 kayıp giderildi. Yeni 43 tersliğin 41’i duvar, ikisi kamera grubunda. Yeni 33 kaybın altısı duvar, beşi kamera, 22’si saçak grubunda. Renk kanallarındaki 190 yeni tersliğin 188’i duvar grubunda. Ayrı ayrı kazanım ve kayıp sayıları, zayıflayan kenarlar ve her eksenin en büyük artış adresi kayıtta yer alıyor.

- RGB kenar hatasının kareler toplamındaki en büyük artış V3’e göre alt/cool_near/jitter_offset koşulunda (199,117)–(200,117), 5. kare, ilk yaşta +978. Renk için alt/warm_near/offset içinde (260,82)–(260,83), 1. kare, ilk yaşta +1.201.
- Echo’ya göre iki en büyük artış da alt/strand/counter koşulunda (156,91)–(156,92), 4. kare, ilk yaşta. RGB +460 ve renk +551. Bunlar tek çiftin normalleştirilmemiş kare farkları.

## Tekrar

~~~sh
source /workspace/scratch/env.sh
taskset -c 3 python3 -B clean27.py
taskset -c 3 python3 -B -m unittest -v test_clean27
~~~

Depodaki odak dizininde çalıştırılır. Betik varsayılan olarak /workspace/scratch içindeki crest26, cam26e/run ve rb26d/run ile denetimler için orchardsurface/tmpil6ayty9, fix26, cam26fix/run ve blind26a dizinlerini okur. --root ile başka ham arşiv kökü, --out ile henüz var olmayan bir sonuç yolu belirtilebilir. Varsayılan işlem mevcut kanıtı değiştirmeden yeniden hesaplar.

Seçim özeti, yöntem listesi, seçilen GLSL ve iki SPIR-V, özgün ve tekrarlı kontroller, ham dosyalar, yöntem başına çift ve işaretli fark özetleri doğrulandı. Betik açılma adreslerinin özetini denetliyor, aynı açılma zamanına sahip komşuları yeniden kuruyor ve eski kayıtlardaki beş geçiş ile altı yaşın RGB kenar toplamlarını karşılaştırıyor. Görüntü ağı veya Vulkan çalıştırılmıyor. Sıfır tabanlı konum ve kare, bir tabanlı yaş kullanıldı. Ölçümler kayıtlı merkezlerle sınırlı. Görsel keskinlik, fiziksel cihaz başarımı ve yeni sahnelerde genelleme ayrıca değerlendirilmeli.
