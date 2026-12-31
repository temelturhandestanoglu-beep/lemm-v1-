# İkinci yaş için tek değişkenli kontrol

G2T-pilot-391 deneyinde geçmişin kapalı olduğu koşula göre ikinci yaşta eski renk büyüklüğü yaklaşık 0,001972 arttı. İlk açılış anında hizalı derinlik eski nesneyi reddetse de o karedeki komşuluk bulaşması bir sonraki kareye taşınabilir. Bu hipotezi sınamak için ağırlıkları sabit tuttuk. Deney geliştirme verisiyle sınırlıdır. Kilitli sınava aday eklemez.

`guarded2.guard` bir önceki karede hizalı derinlik farkının 0,03'ü aştığı konumları tutar. Bu ikili haritanın güncel kareye çift doğrusal izdüşümü 1e−5 üzerindeyse geçmiş bir kare daha reddedilir. Gerçek yüzey yaşı ve HUD bilgisini bu kararda kullanmaz. Etkiyi korumak için güncel uzamsal düzeltme bırakılır. Yeni bir uyuşmazlık oluşmazsa ek ret sonraki kareye taşınmaz. Hareket veya derinlik yoksa kontrol uygulanmaz.

[G2T-pilot-391-depth-veto](../evidence/guarded2.json) ilk pilotun aynı dondurulmuş gövdesi, aynı yedi katsayı ve dört geliştirme dizisini kullanır. Üç yol da V2 ölçerle tekrar çalıştırıldı.

|Kip|Yaş 2 iz|Yaş 2 ters iz|Titreşim|Yüzey 2→3|MAE|
|---|---:|---:|---:|---:|---:|
|Kapalı|0,0000002|0|0,0189927|0,0258722|0,0542294|
|Öğrenilmiş|0,0019717|0,0002821|0,0183925|0,0268847|0,0541064|
|Ek ret|0,0003478|0,0008012|0,0184628|0,0261237|0,0541322|

Ek ret, öğrenilmiş kapıya göre pozitif izi 0,001624 azaltırken ters izi yaklaşık 0,000519 artırdı. Yüzey sıçraması azaldı, ortalama mutlak hata ve titreşim arttı. Tek başına pozitif yönün azalması yeterli değildir. Kontrolü doğrudan benimsemek için örnek sayısı ve bağımsız kanıt yetersizdir. Yeni model koşusunda doğrulama ayrı gerekir.

İki otomatik test, hareketle yer değiştiren ret bölgesini, tek kare süreyi, kesmeyi ve derinlik eksikliğini denetler. Yeniden ölçmek için `guarded2.compare(dev_paths, spatial_fn, frozen)` çağrısında ilk pilotun `models/pilot.g2` dosyasını, `evidence/guarded2.json` içindeki version ve weights alanlarını kullanın. Sonuç sözlüğü hiçbir dosya yazmaz.
