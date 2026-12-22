# Komşu 2 · ön kayıt

22 Aralık 2026. Kuralın kod adı Dengeli. Çalışma dizileri 20–29 ve 40–47. Yeni sınav dizileri 60–67. İlk ikisinde ve sonraki sahnelerde Sade ve bağımsız referansların hesaplanması başladı. Bu kayıt hazırlanırken yeni dizilerde hiçbir birleştirme kuralı puanlanmadı. Yeni sahnelerin yapısı biliniyor. Sonuç açıldıktan sonra ayar değişikliği ve aday seçimi yapılmayacak.

## Sabit ekran kuralı

- Geri vektörlerin 5×5 bileşen medyanını al. İki yakın komşuyla aynı olan veya medyandan açıkça ayrılan vektörü koru. Aynı eski piksele giden iki pikselde daha iyi eşleşmenin kaynak rengi iki kod içinde tutmasını ve 3×3 çevresinde kendisiyle birlikte üç güvenilir piksel olmasını iste. Kaybeden en az 0,75 piksel farklı hareket ve sekiz koddan büyük ek hata göstermeli. [Hareket kodu](motion.py)
- Önceki Komşu ile aynı 32 konumdan yakın renk ve hareketteki düzeltme önerisini hesapla. İlk iki karede, zayıf sinyalde eski nesnenin rengini güçlendiren düzeltmeyi ve çok küçük değişimleri bastır. Güçlü bir düzeltme olan orta tonlarda daha çok komşu katkısı bırak. Doygun kaynakta eski renge doğru kayma varsa düzeltmenin bir kısmını geri çek. 52 kod ve üstünde geri çekme yok. Önceki kaynak rengi bir sonraki kare için saklanır. [Ekran kodu](balanced.py)
- Sade'nin ağ girdisi ve geçmişi değişmez. Yeni yönteme gelecek kare, Gerçek 2 referansı, etiket, nesne sınırı veya derinlik verilmez. İlk sıfırlama hariç kare başına tek ağ çağrısı. Sade, ilk Komşu, yalnız hareketi değiştirilmiş Komşu, Dengeli ve bağımsız Ekstrapolasyon raporlanır. Tek ana aday Dengeli. Yalnız hareketi değişen sürüm nedenleri ayırma amaçlıdır.

## Değerlendirme

Önceki [eşli deney](../KURAL.md) ile aynı t=0–2 hazırlık, t=3–9 ölçüm, iki sıra eşit ağırlıklı, sonra sahneler eşit ağırlıklı. Aynı RGB'ye gelen iki geçmişte görünür ve sabit noktaların Lab farkına bakılır. Eski renk ve ters renk karşılıklı ±2,3 eşikleriyle, yönsüz şiddet max(0, ΔE − 1) ile değerlendirilir. Ortalama alan, erken 1–2, geç 3–7 ve bütün 1–7 kareler için ayrı. Nesnesiz kontrol aynı uzaklıktaki hiç kapanmamış yerlerden gelir. İki bağımsız tam kare kalite referansının tohumları 1009 ve 2027, Ekstrapolasyon A tohum başlangıcı 0.

1. İlk iki karede eski renk alanı Sade'ye göre en az %10 düşmeli. En az 6/8 sahnede ve her iki sıranın ortalamasında ayrı ayrı düşüş gerekli.
2. İlk iki karede yönsüz şiddet, 3–7 eski renk alanı, açılan ve kontrol bölgesinin ham şiddetleri Sade'yi aşmamalı. Ters renk artışı ilk iki karede en çok 1 puan. Nesnesiz ışık olaylarında değişen piksel sayısı sıfır olmalı.
3. Gerçek 2'ye göre tam kare ve renk hatalarında artış ayrı ayrı en fazla %2, hareketle hizalanmış hata oynaması ve ilk iki karede sabit noktalardaki komşu piksel fark hatasında en fazla %5. Komşuluk için aynı yüzeyde yatay ve dikey çiftlerin toplamı kullanılır. Böylece bir piksel genişliğindeki dikey bölgeler de ölçülebilir.
4. İlk Komşu'ya göre ilk iki karenin hem yönsüz şiddeti hem eski renk alanı artmamalı.
5. Ekstrapolasyon'u geçti demek için bunlara ek olarak erken ve tüm karelerde eski renk alanı ve yönsüz şiddetin tamamı daha düşük olmalı. Erken şiddet en az 5/8 sahnede de daha düşük olmalı.

## Hatalı vektörler

- Yeni sekiz sahnede ilk ve yeni konum tespitini ideal akış, her bileşende bağımsız ±0,75 piksel ve yarım ızgaradan doğrusal büyütülmüş hareketle ayrı ölç. Kesinlik, yakalama, yanlış alarm, ışık hatası dahil. Gürültüde hedef kesinlik ve yakalama ayrı ayrı en az %90. Yarı çözünürlükte yanlış alarm artmasın ve yakalama kaybı 2 puanı geçmesin. Bu hedefler yeni küme toplamı için.
- Ayrıca 60 ve 61'de ±0,75 piksel, 64 ve 65'te yarım çözünürlük. Her üç eşte de bozuk hareket Sade shader'ına, ağın geçmiş hizalamasına, ekran kuralına ve Ekstrapolasyon'un geçmişine uygulanır. Ürüne eklenmiş bir düzeltme yok. Kaliteyi temiz hareketli Gerçek 2'ye göre, maskeleri doğru konumda ölç. Hatalı koşular ayrı tutulur. Bunlar her hata türü için iki sahnelik sınırlı yoklamalar.
