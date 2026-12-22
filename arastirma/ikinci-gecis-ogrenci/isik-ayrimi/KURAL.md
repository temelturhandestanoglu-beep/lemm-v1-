# Işık değişimi ve yeni açılan yüzey · ön kayıt

22 Aralık 2026. Ana kaynağın 470134b9 sürümü ve Claude’un 2432a554 araştırma yamaları. Önceki yerel 20–29 geliştirme dizileridir. Karar yalnız yeni 40–47 dizilerinden çıkar. Bu kayıt sırasında ana ağın ortak çıktıları üretiliyor. Yeni dizilerde adayların çıktıları ve puanları henüz hesaplanmadı. Sonuçlara göre ayar veya aday seçimi yapılmayacak.

## Hipotez

Düz hareket eden bir yüzeydeki parlama renk güvenini düşürebilir. Fakat o yüzeyde yan yana iki farklı piksel önceki karede aynı yere gitmez. Önceki piksel için yarışan iki güncel pikselden eski renge daha uzak olan, arkadan açılan yüzey olabilir. Kamera yakınlaşması, hatalı vektörler, saydamlık ve yansıma bu varsayımı bozabilir.

## Sabit hesap

- Her güncel pikseli geri hareketiyle önceki kareye en yakın piksele taşı. Dışarıyı at. Aynı konumu isteyenler arasında önceki RGB'ye en küçük mutlak en büyük kanal farkını bul. Bu minimumu 8/255'ten fazla aşanları açılmış say. Yeni tespit yaşı 1 başlatır. Sonraki yaşlar hareketle taşınır, 8'den sonra silinir. Derinlik ve nesne etiketi kullanılmaz.
- **Komşu** tek ana adaydır. Sade'nin o karede yaptığı renk değişimini benzer kaynak rengi ve hareketi olan, yakın zamanda açılmamış komşulardan kestir. Yarıçap 4, 12, 24, 40 piksel, sekiz yön, hareket farkı en büyük kanalda 1 pikselden küçük. Renk ağırlığı max(0, 1 − en büyük kanal farkı × 255/48)². Merkez ağırlığı 1. Sade düzeltmesi ile ağırlıklı ortalama arasında ilk kare %75, ikinci kare %37,5 karıştır. Daha sonra Sade. Komşunun dokusu kopyalanmaz.
- **Kapılı** ve **Kısa** tanı amaçlı. Birincisinde Bölgesel yalnız hareketle doğrulanan 1–8 yaşlarında, ikincisinde yalnız ilk karede serbest. Kalan her piksel Sade. Bu iki kontrolün sonuçları ana adayın yerine geçirilemez.
- Yöntemler yalnız ekrana giden pikselleri değiştirir. Ağa, geçmişine veya çağrı sırasına geri besleme yok. Girdi olarak o anki ve önceki kaynak RGB, hareket ve ekran cevapları kullanılır. Ürün uygulaması için ek tampon ve işlem maliyeti ölçülmelidir.

## Sınav ve karar

Sekiz ayrı 256×256 sahne, 10'ar kare. İlk üçü hazırlık, son yedisi ölçüm. Nesneli, nesnesiz ve 3. kareden itibaren aynı görüntüye gelen farklı geçmişli ikiz. İlk açılma t=3, ışık t=4,7,9. Her iki A/B sırası eşit ağırlıklı. Önce sahne içinde, sonra sahneler arasında eşit ortalama. A ve B sıraları iki bağımsız sahne sayılmaz. Referans tam karede Gerçek 2'nin 1009 ve 2027 başlangıçlı cevaplarına karşı hata çarpımının ortalamasının karekökü. Renk ve hareketle hizalanmış ikinci fark için aynı yöntem. Kod birimi 0–255. Negatif çapraz değer varsa karekök yerine ham değeri bildir.

Ana ölçü, ilk açılıştan sonra yedi kare boyunca görünür ve kaynak rengi sabit kalan ikizlerde 3×3 yumuşatma sonrası Lab farkının eski nesne rengine izdüşümünün en az 2,3 olduğu alan. Önce 1–2. kareleri eşit ortala. Birlikte geçilmesi gereken koşullar aşağıda.

1. İlk iki karenin eski renk alanı Sade'ye göre en az %10 azalsın, en az 6/8 sahnede düşsün ve iki A/B sırasında da düşsün.
2. İkizlerde ilk iki karenin yönsüz şiddeti ve 3–7. karelerin eski renk alanı Sade'yi aşmasın. Şiddet max(0, ΔE − 1).
3. Nesneli tam kare ve renk hatalarındaki artış ayrı ayrı en fazla %2, hata oynamasındaki artış en fazla %5 olsun.
4. Nesneli ve nesnesiz karşılaştırmasında yeni açılan yer ile eş uzaklıktaki hiç kapanmamış kontrolün ham şiddetleri ayrı ayrı Sade'yi aşmasın. Alan farkı ayrıca verilsin. Negatif taban için yüzde hesaplanmasın.
5. Nesnesiz sahnelerde ışık değişimi anlarında değiştirilen piksel sayısı sıfır olsun.

Birincil karar için Sade karşılaştırılır. Ekstrapolasyon'u izde geçme iddiası için ayrıca ilk iki ve yedi karenin geneli yönlü alanında, ilk iki karenin yönsüz şiddetinde ondan iyi sonuç gerekir. Işık testi ideal tam çözünürlüklü tamsayı hareket ile sınırlı. Gerçek oyunda gecikme, FPS, renk, iz ve titreşim konusunda hüküm verilmez.
