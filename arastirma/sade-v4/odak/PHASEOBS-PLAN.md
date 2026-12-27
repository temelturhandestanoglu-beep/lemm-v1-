# İlk iki açık yaşta gözlemler · Ön kayıt

[Variance](WEIGHTSTATS.md) iki ağda koyu doku hatalarını iyileştirdi. İkinci ağın düz 60 koşulunda mutlak hatanın %99,97’si ilk iki açık yaşta. Düzeltmeler görüntüye gelmeden önce iki katkının gerçekten nasıl oluşturulduğunu izlemek gerekiyor.

## Aynı girdide saklanan değerler

3,00 gücündeki Variance kaydı değişmeden tekrarlanacak. İki vekil ağ, dört sahne ve olaylı ve olaysız eşler. Her gözlem kopyası yalnız gösterim çıkışına değer yazacak. Ağ girişleri, renk kanalları ve serinin referans baytları doğrulanacak. Koordinatların çevresi için bütün kare saklanacak. X kaynak renk, N güncel katkının paylaşılan bellekteki FP16 karşılığı, O önceki diğer katkı, I ağın o yuvada gördüğü giriş. X, N, O ve I için RGB başına alt ve üst bayt ayrı geçişlerde. Ek işaretler gruplanmış okuma, merkez geçerliliği, boş geçmiş, güncel yuva, güven ve duvar koşulunu kaydedecek. Ham bilgi bir ölçüm kopyasına ait, ürün yoluna eklenmeyecek.

## Hangi gözlemler yeterli?

- Aynı ağ, aynı sahne ve aynı yuvada ilk iki açık yaş birlikte. Yalnız X, X ve N, X ve I ve N, önceki üçlüye O eklenmesi, son olarak dört eksendeki bir piksel uzaklıktaki kaynaklarla daha geniş imza. Her anahtar için birebir özdeş girdiye karşılık gelen birden fazla olaysız RGB8 hedefini say. Gözlenen kümedeki her kanalın medyanı ile en düşük mutlak hata ve gerçek değerli ortalamayla en düşük karesel hatayı hesapla. Çelişki yoksa farklı verilere genelleme çıkarımı yapılmaz. Bu ölçü yalnız listelenen girişlerle sınırlıdır.
- Aydınlanmada eşin başlangıcında olay değiştikten sonra bile ağın geçmişi farklıdır. Her koşulu ayrı tut. X eşitliğini, N ve I farkını, olaylı karedeki I = X iken eşte I ≠ X sayısını yuvaya ve yaşa göre ayır. Eşin hedefi aynı yöntemin olaysız görüntüsüdür.
- Yerleşmiş başka bir merkezde aynı kaynak değeri varsa iki katkıyı oradan doğru tahmin etmek mümkün mü? Gerçek gölgelendiricinin okuduğu dört çapraz ve dört eksen adresinde önce tam X eşliği, sonra aynı kaynak ve güncel artım uyumu, iki yuvanın yer değiştirmesi ve yerel yapı koşulları incelenecek. Komşunun son görüntüsünü kullanarak ürün görüntüsü oluşturulmayacak. Kaynak ve yanıt eşiğine göre analitik bir eşleme önerilecek.
- Bu bilinen sahneler bağımsız kabul sınavı değildir. V3 ölçümü karşılaştırma dışına çıkarılmayacak. V3 hesabı, olaysız eşin verisi veya sabit konumlar aday kodunda kullanılmayacak. Yeni giriş ölçümlerinde olaylı ve olaysız çiftlerin aynı geliş sırası, her aday için gerçek RGB8'e geri dönüş ve tüm kayıplar denetlenecek.
