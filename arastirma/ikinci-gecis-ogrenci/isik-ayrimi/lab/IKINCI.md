# Ayrı tanı deneyi · doğru birinci geçiş

Ön kayıt a44202a'nın ana adayı ve kabul kararı aynen korunur. Bu ayrı soru ilk birkaç Komşu ve Sade satırı görüldükten sonra, 40–47 için 0 tohumlu bağımsız birinci geçiş koşusundan ve aşağıdaki birleştirmeyi puanlamadan önce yazıldı. Bu yüzden yeni bir kör sınav olarak sayılmaz.

Önceki Bölgesel yöntem ilk geçişi her zaman o karede ölçemiyor. Tam bir Ekstrapolasyon görüntüsü hazır olsaydı, ilk iki karede o görüntüyü kullanmak iz ve genel kaliteyi birlikte korur muydu?

- Sabit hareket işaretinin yaş 1 ve 2 olduğu pikselleri her karede birinci geçiş yapan bağımsız Ekstrapolasyon'dan al. Diğer pikselleri Sade'den al. İki akışın geçmişi birbirine karışmasın. Girişler, nesnesiz ikiz ve nesneli ikiz dahil her koşuda yeniden hesaplansın. Yumuşatma ve kazanç ayarı yok. Çıkış FP16.
- Aynı ölçüleri ve aynı beş koşulu bildir. Bu karşılaştırma, eksiksiz birinci geçiş varken sert birleştirme fikrini denetler. Başarısızlık, başka bir kuralın da başarısız olacağının kanıtı sayılmaz. Başarı da tek ağ çağrısıyla aynı sonucun alınabileceğini göstermez.
- İki bağımsız ağ akışına ihtiyaç duyduğu için üründe tek çağrılı bir çözüm olarak önerilemez.
