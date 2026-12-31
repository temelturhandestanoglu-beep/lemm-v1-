# Konveks düzeltmenin hata sınırı

Mevcut ağın tam boyutta zayıf kalmasının yalnız izin verilen düzeltme aralığından kaynaklandığını söyleyemeyiz. 1080p'de her pikselde hedefin değerini doğrudan bilen bir seçici aynı X ile dört komşunun ortalaması arasında kalıp daha düşük hata üretebilir. Gerçek G2-F bunu öğrenemedi. Hedef bilgisini oyun içinde kullanmak mümkün değildir. Bu hesapta yeni bir model, çalışma eşiği veya görüntü üretilmedi.

|Genişlik|Kanal konumu|Ham|Canlı|Aralığa uygun en küçük hata|Bir kod daha geniş aralık|Yalnız 8 bit sınırı|
|---|---:|---:|---:|---:|---:|---:|
|320|4.147.200|0,00412022|0,00387272|0,00172913|0,00152525|0,00052575|
|1920|149.299.200|0,00101237|0,00093317|0,00051904|0,00048285|0,00033812|

Her kanal için geçerli uçlar kod değerinde artan sRGB transferiyle sınırlanır. Doğrusal orta noktalarda en yakın kod seçilir. 1080p'de hiç kullanılmayan teorik aralık hâlâ var. İdeal seçicide hamdan kazancın %95 alt sınırı 0,000237, gerçek F'de 0,000026. İlk sayı elde edilebilir eğitim başarısı değil, benzerlik matematiği için bir tavan. Hedef düzeltmenin işareti 1080p'deki kanal konumlarının %10,57'sinde komşu yönüne ters, %8,53'ünde o yöndeki en uzak karışımdan daha ileri. Tam aralık kontrolü [320](../evidence/ceiling-320.json) ve [1920](../evidence/ceiling-1920.json) satırlarında. [2560](../evidence/ceiling-2560.json) kayıtlarında yedi geçerli bölüm bulunduğu için toplu sınır yok.

[Ön kayıt](erisim-plan.md) ve [sayısal test](../tests/test_ceiling.py). Küçük örneklerde tüm kodlar tüketilerek doğrulandı. Yerel ham kayıtlar mevcutsa G2 dizininde `python3 ceiling.py 1920 .work/nativequality/1920 .work/yeni-sinir.json` örnek çağrıdır. Girdiler kayıtlı X, Y, T kimlikleriyle eşleşmelidir.
