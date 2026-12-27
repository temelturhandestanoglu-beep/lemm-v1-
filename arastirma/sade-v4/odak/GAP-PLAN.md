# 15. seri · Tek katkı ve zaman düzeltmesi

[14. seride](NULLSPACE.md) iki ayrı hata bulundu. Işık değişiminden sonra ilk kare, önceki katkı kullanılamadığında sorun çıkarıyor. Çizginin rengi ise tam güvende bile geçmiş düzeltmesine bağlı değişiyor. [96 eğitim bölgesinden gelen sekiz katsayılı hesap](GAPFIT.md) ve [yeni sınav](GLINT-SCENE.md) bu denemeden önce sabitlendi.

| Yöntem | Sabit yanıt | Geçmiş düzeltmesi | Tek katkı |
|---|---|---|---|
| Zircon | Helium | RGB | 8 katsayı |
| Opal | Horizon | RGB | 8 katsayı |
| Galena | Helium | Ortak seviye | 8 katsayı |
| Umber | Horizon | Ortak seviye | 8 katsayı |

Eksik katkı olasılığına karşılık kullanılan ağırlık özgün modeldekiyle aynı. Sıfır ağırlıkta ilk iki modelin hareketli çıktısı önceki karşılığıyla özdeş kalmalı. Tam ağırlıkta X ve ölçülen katkıya göre ayrı öğrenilen artış mevcut Q üzerine uygulanmalı. İki ara çözümün de güncel olduğu kararlı durumdaki çıkışlar aynı kalmalı.

Son iki modelde yalnız hareket düzeltmesini kanal ortalamasına izdüşürüyoruz. Ortak artışın kanal toplamı değişmez. Ana efekt, statik renk ve geçmiş hesabının güven testi korunur. Bu işlem sınır öncesinde geçmiş düzeltmesinin R−G ve B−G yönüne katkısını sıfırlar. Kaybolan rengin doğru bir hareket düzeltmesi olma olasılığı var. Parlaklık sapması, son sınırlama, renkli hareket, koyu duvar ve ayrıntı ölçümleri mutlaka karşılaştırılacak. Farklı adayların başarıları birleştirilmeyecek.

[Başlangıç testleri](test_gap.py) iki fazda çıkışı, eksik katkıyı, toplamı ve bağımsızlığı sınar. Katsayılar yeniden öğrenilmeden önceki bütün sınavlar korunacak. Yeni saç ve parlama sınavı sonuçları tasarım sabitlenince açılacak.
