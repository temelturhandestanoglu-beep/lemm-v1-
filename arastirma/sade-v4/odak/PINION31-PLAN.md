# Girdi sınırında ölçek tanımlanabilir mi? · 3,00

[Shuttle](SHUTTLE28.md) modelindeki ikinci yuva, birinci katkıyı ölçümden geriye taşıyor. I ağın girdisi, D ölçülen artım, Z istenen girdi. v(x)=x(1−x)+1/255². Taşıma D·v(Z)/v(I). I tam 0 veya 1 olduğunda küçük sabit, sıfıra bölmeyi önler. Bu sabit bir yüzey gözlemi sağlamaz. 0,003526 kodluk gözlem 0,003922 kodluk paydaya bölünürse katsayı yaklaşık 0,899 çıkar. İki aktarım üst üste yapılınca fark büyür. [Işık testi](RIVETFENER27.md) ve 30. turdaki iç ölçüm bu durumu gölgede gösterdi.

Yalnız Shuttle'ın artım taşıma operatörünü değiştir. Ölçümün normu aşması halinde mevcut vektör kuralı korunur. Geri kalan durumda her renk kanalı kendi girdisiyle değerlendirilir. Yeterli bilgi yoksa o kanalda gözlemlenmiş artım D korunur. Güç, görüntü ve renk doygunluğu değişkenleri, okuma ve geçiş sayısı ile kabul eşikleri sabit. Komşu pikselin bitmiş rengi kullanılmaz.

- **Pinion** girdinin tam alt veya üst sınırda olduğu kanalda ölçek çıkarmaz.
- **Spindle** RGB8'in yarım kodu kadar bir girdi belirsizliği varsayar. Belirsizlik aralığı 0 veya 1'i içeriyorsa o kanalda ölçek çıkarmaz.
- **Capstan** D=s·v(I) varsayımını kanal düzeyinde sınar. I için yarım kod çevresinde v'nin düşebileceği en küçük değer v(I)−h·(|1−2I|+h), h=0,5/255. Girdi aralığı sınırdan içerideyse bu pozitif alt sınırdır. Ölçeği hedefe taşıdığımızda en büyük tahmin farkı |öncül|·h·(|1−2I|+h)/alt sınır. Bu fark yarım kodu aşıyorsa ölçülen artımı koru. Girdi aralığı sınırı içeriyorsa her durumda ölçek çıkarma. Bu bir model varsayımıdır, gerçek ağın hata sınırı değildir.

Önce sekiz eski koşulun özgün alan koruması. Ardından sabit kamera, çift saçak, ışık ve gölge. Tüm yöntemler için V3 ve Shuttle'la aynı adreslerdeki kazanç, kayıp, temiz eş, sıçrama ve taşmalar ayrı ölçülecek. Gölgedeki eski en kötü pikselin 7. ve 8. karelerini ayrı raporla. Yeni en kötü konumu ayrıca bul. Daha önce açılmış Harbor yalnız geliştirme kontrolü olarak kullanılabilir. Bir sonraki bağımsız sınav, seçimden önce açılmaz.
