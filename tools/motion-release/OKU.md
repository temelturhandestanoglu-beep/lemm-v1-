# Lemmylevni 2.1.2 XeFG H1

**32 bit eski oyunlar için deneysel hareket düzeltmesi.** Sabit 3× ve 4× sırasında kamera dönüşlerinde ve farklı yönde hareket eden nesnelerde F5’in belirgin hareket hatalarını azaltmayı hedefler. Menüde başlangıçta kapalıdır. Her oyun açılışında seçim sıfırlanır.

## Kurulum

1. Oyun kapalıyken ZIP’in tamamını oyun klasörünün dışında bir yere çıkar.
2. **HAREKET-KUR.bat** dosyasını aç ve oyunun EXE dosyasının bulunduğu klasörü seç.
3. Oyunda **Insert → Upscaling olmadan NR → Hareket motoru → F5** yolunu aç. Mochizuki NR, SDR ve sabit XeFG 3× veya 4× seçiliyken **XeFG 3×/4× hareket düzeltmesi (deneysel)** kutusunu işaretle. Hazır yazısı göründüğünde menüyü kapat.

Var olan 2.1.2 veya XeFG E4 kurulumunda yalnız eşleşen OptiScaler.dll değişir. Köprü, gecikme seçenekleri ve OptiScaler.ini korunur. E4'te oturuma bağlı ayarlar yine oturuma bağlıdır. İlk defa kuruyorsan standart 32 bit kurulum ve Mochizuki kullanılır. 64 bit oyunlar için paketteki özgün KUR.bat yürürlüktedir.

## Kapatma ve geri dönüş

- Kutuyu kaldırmak veya oyunu yeniden açmak düzeltmeyi kapatır. 2×, dinamik çarpan, menü ve uyumsuz görüntü yollarında özgün hareket kullanılır. 2× için ek görüntü işlemi çalışmaz.
- Oyun kapalıyken **HAREKET-GERI-AL.bat**, H1 öncesindeki standart veya E4 çekirdeğini geri yükler. İki komut da tanımadığı DLL’i değiştirmeden durur.
- **KUR.bat** doğrudan özgün 2.1.2’yi, **DENEYSEL-KUR.bat** doğrudan önceki E4’ü kurar. Bu iki kurulumda H1 menüsü yoktur.

## Sınırlar

**Kodda doğrulandı.** Ayrı hareket dokusu yalnız XeFG’ye verilir. Renk, NR girdileri, kare sayısı, çözünürlük ve sunum ayarları aynı kalır. Hazırlık menüde yapılır. Geçişten sonra önce özgün hareketle bir kare alınır. Ek GPU işlemi tek ölçümde 1 ms’ye veya art arda iki örnekte 0,5 ms’ye ulaşırsa H1 kapanır. Bu sınırlar tasarım tercihidir. İlk sekiz uygulama ve ardından her 32 uygulamada bir örneklenir. Yüksek örnekten hemen sonra yeniden ölçülür. Menüdeki uyarı bu korumanın devreye girdiğini gösterir.

**Benzetimde/WARP'ta ölçüldü.** Testler bilinen yapay sahne hareketiyle F5 tahminlerini karşılaştırır. Düzeltme dar bir konum grubunda etkilidir. 4 pikseli aşan hataların büyük kısmı kalır.

**Oyunda doğrulanmadı.** World at War ve Black Ops II’de görünür izlerin ne kadar değişeceğini bilmiyorum. Bu paket fiziksel GPU'da akıcılık, gecikme veya görüntü iyileşmesi garantisi vermez.
