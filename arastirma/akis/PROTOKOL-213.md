# Lemmylevni 2.1.3 ölçüm protokolü

Referans kaynak 0efe3cab07788441f3d9352b92b46064f74bb016. Aynı görüntü, aynı hareket alanı ve aynı izdüşümle sabit 0,5 derinlik ve yüzeyden hesaplanan D3D derinliği karşılaştırılır. Yakın ve uzak düzlemler 0,1 ve 1000. HUD derinlik yazmaz. Başlangıçta görünmeyen bir yüzey için geometrik vektör, aynı yüzeyin önceki konumuna uzatılır. Gerçek etiketler düzeltme algoritmasına verilmez.

Her çözünürlükte (2560×1440, 3840×2160) malzeme, gürültü, sis, karanlık. Her dizide beş kaynak ve dört XeFG 2× ara karesi. Panel ve ince şerit bağımsız hareket eder. Hızlı dönüş, duruş ve ters yön her dizide var. F5 ve SDK FidelityFX ayrı. WARP'ın dar wave grubuna uyarlanmış FFX64 yalnız ek kontrol. Geometrik hareket derinlik deneyinin referansıdır.

Daha düşük ortalama mutlak hata daha iyi. Skor üçlüsü örnek sayısı, mutlak hata toplamı, iz eşiğini aşan örnek sayısıdır. İz eşiği extreme_score.py içinde sabit. Bölgeler örtüşebilir. Her çözünürlük ve motor ayrı değerlendirilir. Dört dizinin toplam hata ve örnek sayılarını topla, sonra böl. Her sahneyi ayrıca raporla. Önce tekli, sonra beraber. Kapalı durumda eski sürümle aynı baytlar. Hedef en az yüzde 15 daha az iz, ince şerit, hareketli kenar ve HUD hatalarında artış yok. Görülmemiş doğrulama sahnesi kurallar dondurulunca oluşturulur.

Derinlik önceliği için önerilen eşik iki çözünürlükte de aynı gerçek motorla üç bölgeden en az ikisinde (ince, hareketli kenar, yeni açılan) en az yüzde 5 daha düşük hata ve üçüncüde en çok yüzde 1 kayıp. Eşiği geçmek ürün kabulü anlamına gelmez. WARP zamanları fiziksel GPU için kullanılmaz.

## Bağımsız karşılaştırmalar

- raw. Seçenekler kapalı. 2.1.2 hareket baytları ve ara kare özetiyle denetlenir.
- depth. Yalnız deneyde geometrik derinlik, aynı ham vektörler.
- expand. Yalnız FidelityFX 8×8 blok genişletme, renk benzerliği ve beş örnekli eşleşme. F5'e uygulanmaz.
- camera. 2.1.2 deneysel kamera seçicisi, iki yeni güven kontrolü de kapalı.
- objects. Kamera adayına tek başına hareketli nesne reddi. İki ölçekte komşu yüzeylere bakar.
- reverse. Kamera adayına tek başına yerel ters eşleşme. Önceki uçtan güncel görüntüye 33 adaylı bağımsız arama. Tüm kareyi kapsayan ikinci akış hesabı yapılmaz.
- trusted. İki kontrol birlikte. Kamera seçeneğini ayrıca açmak gerekmez. Kontrollerin katkısı camera satırıyla da karşılaştırılır.
- combined. FidelityFX'te genişletme ve iki kamera kontrolü. F5'te trusted ile aynı.
- hud ve hud_all. Ara kare üretimi bittikten sonra sırasıyla ham ve birleşik çıktıya gerçek kareden sabit görüntü geri koyma deneyi. İlk çift ısınma, sonrasında önceki ve güncel görüntülerde sabit, keskin ayrıntılar seçilir. Etiketler yalnız puanlamada. Deney çevrimdışıdır.

Her seçenek oturum başında kapalı. İki kamera koruması ayrı menü seçenekleridir ve seçimleri birbirinden bağımsızdır. Tüm ölçümler 8 bit gri kanallı sentetik sahneler kullanır. GPU kesme eşiği kalite ölçümünde devre dışı, oyunda değişmedi.

## Kör doğrulama

Ürün kuralları ve deneysel HUD algılayıcısı ed1037117226ce1411f13d5f59b4330b3f47e8a0 ile donduruldu. Daha sonra üretilen unseen dizisinde ters yönde başlayan kamera, öteleme, farklı görüş açısı ve mesafeler, yanal yürüyen siluet, çapraz şerit, değişen yüzey deseni ve başka konumlarda sabit HUD kullanılır. Beş ara kare sabit sete katılmaz. İş akışı bu denemeden önce dondurulan dosyaları karşılaştırır ve önceki motoru ayrı derler.
