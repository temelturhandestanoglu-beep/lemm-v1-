# R42 için ön kayıt

Açık geliştirme deneyi. Aynı oynanış anında, önceki dokuz çiftli GL_LIGHT1 protokolü değiştirilmeden R42 v14 canlı, R39 v13, R32 v13, S32 ve G32 ayrı CPU hesabı ve X karşılaştırılacak. R32 ile R39’un CPU kaynakları ve model başlıkları aynı olmalı. R42 ayrı derlenecek. Yeni eğitim, eleme veya kör kabul yok.

Özel Xvfb ve ortak ölçüm kilidi, 320×180, otomatik rota 2, easy, fence ve maze bölümlerinde 18, 34 ve 52. oyun kareleri. Her karede sabit fizik adımı, kamera ve çizim zamanı. X tek lamba. D ve E aynı ayarda tekrarlar, B arka tampona dönüş. N aynı çözünürlükte iki lamba. L tek, T ile U iki lambalı 640×360 çizimler. Her yüksek çözünürlük çizimi doğrusal RGB’de 2×2 ortalanır. X/D/E/B ve T/U için tam RGBA özetleri aynı olacak. Altı FBO’nun alfa depolama bitleri arka tamponla eşleşecek. R42 oyun ve CPU arasındaki fark en çok bir RGB8 kodu olacak. Herhangi bir geçersiz çift, toplu sonucu engeller.

Hipotez. R42’nin T ve N hedeflerinde R39 ve R32’ye göre olası kazanımı, aynı aydınlatmalı L örnekleme hedefi ve ışıktan etkilenmeyen alandaki kaybı ile birlikte değerlendirilecek. Tam kare, ışığa duyarlı iç bölge ve etkisiz alan için eşit kare ve bölüm ağırlıklı doğrusal RGB mutlak farkları. İç bölgede en büyük bileşende |T−L|≥0,01, |L−X| ve |T−N|≤0,01. Etkisiz alanda N=X ve T=L. Düzeltmenin T−L farkına göre hatası ayrıca kaydedilecek.
