# Parametre sayısı ve çıktıya etkisi

G2-F için 41 ayrı eğitimli ağırlık ve ofsetin tamamının son çıktıya etkisini gözledik. G2-S için ağ boyutunu ve belirli girdilerde etkisi görülen değerleri ayrı saymak gerekir. Her modeldeki her ağırlık ve ofset tensörünü tek başına değiştirince en az bir çıkış değişti.

|Ağ|Saklanan ve çıkarıma bağlı değer|Türevi en az bir kez sıfırdan farklı|
|---|---:|---:|
|F|41|41|
|S32|10.243|3.478|
|S16|2.819|1.593|
|S8|835|553|
|Pilot|835|522|

`python3 audit_activity.py` dışa aktarılan ağırlığı yükler. 2027 tohumlu 43×61 karanlık, orta, rastgele tam aralık, iki düzey, sabit rampa ve düz renk gruplarının her birinde dört sentetik girdi bulunur. Son kırpılmış RGB çıkışının rastgele izdüşümü için her ağırlıkta sıfır olmayan türev görüldü mü diye bakar. Daha sonra özgün dosyayı her tensör için yeniden yükler. Yalnız o tensöre standart sapması 0,01 olan küçük bir pertürbasyon ekleyip en yüksek çıktı farkını kaydeder. [Kayıt](../evidence/activity.json) tensör bazında sayıları ve model kimliklerini içerir. Bu tanı eğitim sonrası yapıldı. Sonuçla ağ değiştirilmedi.

Sayılar sonlu bir girdi kümesinde gözlenmiş alt sınırlardır. ReLU'nun kapalı olması, son kırpma ve bazı etkinliklerin aynı konumda buluşmaması türevi sıfırlayabilir. Hiç gözlenmeyen ağırlıkların bütün girdilerde etkisiz olduğu sonucu çıkarılamaz. Gözlenen değer sayısı da bağımsız matematiksel serbestlik derecesi veya kalite ölçütü değildir.
