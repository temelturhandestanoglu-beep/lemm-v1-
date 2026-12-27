# Komşunun kendi ölçümü ve merkeze taşınabilirliği · 3,00

[Mast ve Davit](MAST35.md) soğuk saçakta en yüksek kaybı düşürdü, fakat diğer kenarda 1.337 kod² kaldı. [Heddle](HEDDLE32-PLAN.md) dört eksen yönünde aynı tonlu düz bir gözlem bulunca yalnız komşu kanalın tahmin edilebilirliğini sınıyor. Şu iki soru farklı. Önceki geçişte bu komşu gerçekten açık mıydı? Oradaki ölçü geçerliyse merkezdeki güncel ağ tepkisini açıklıyor mu? Yeni açılmış bir komşunun kendisi de yüksek hataya sahip olabilir.

## Ön kayıt

Merkez X, o anda ağın gördüğü merkez I, ölçülen taze artım F, aynı renkli ve eksenleri aynı tonlu komşunun ağ girdisi J ile taze artımı D olsun. v(z)=z(1−z)+1/255² ve G=D/v(J). Geçerli eğimin kanalları için |G| ≤ 1 şartı korunur. Kenar artımı F+(v(z)−v(I))G, yani sabit bir B=F−v(I)G ile v(z)G+B biçiminde. Komşu için kabul edilen aralık tek başına B'yi sınırlamaz. Örneğin F pozitif, G negatif olduğunda merkez aralığın ucuna yaklaştıkça yanlılığı v(z) ile birlikte sıfıra gitmeyebilir.

Aynı Davit gövdesinde yalnız bu dayanağın kabul kuralını değiştir. Eksen araması, eşik dışındaki kanalların ayrı kesilmemesi, güvenli merkezler ve eş bulunamayan durumda V4'ün kendi yerel hesapları aynı kalsın. Başka bir aday çağrısı, etki azaltma veya görüntüler arası karışım yok.

1. **Ballast**. Yalnız yeniden izdüşümü geçerli (güven en az 0,999) ve geçmiş yaşı kendi daha önce sınanmış eş koşulunda olan (yaş göstergesi en çok 2/3) komşuyu kullan. Bu, ilk veya eski görüntüye ait ölçümün geçerliliği hipotezini ayırır. İkinci yuvada J geçmişteki ilk artıma bağlı olduğundan bu özellikle önemlidir.
2. **Fender**. G için ek geçmiş şartı koymadan her kanalda |B| ≤ 0,5/255 iste. Eşik RGB8 yuvarlamasının yarım adımı. Merkezin doğrudan ölçülen F'sini komşunun aynı I üzerinde öngöremediği yerde kenar taşımasını reddet. Kısıt B'yi sınırlasa da aynı G'nin farklı bir girdideki hatasını sınırlamaz.
3. **Mooring**. İki testi birlikte iste. Uygun olan ilk eksen örneğini kullan. Başarılı iki sonucun birleştirilmesine dayanma. Üçünün de ayrı program olarak bütün denetimlerden geçmesi gerekir.

Tam taramayı iki örnek isteyen [Satin](HEDDLE32.md) ile karşılaştır. Düz renkli geniş desteklerin kazançları bozuluyor mu? Tek örnekli sınırdaki yanlış desteği önlemek daha önce düzelmiş gölgeyi, rengi veya parlaklığı geri bozuyor mu? İlk sekiz koruma, önceki 44 ve 52 geliştirme koşulları, Drift geliştirme tekrarı. İlk önce Davit'e göre, daha sonra Pinion ve V3'e göre aynı adreste enerji, renk, sıçrama, taşma ve ayrıntı. Düz zeminde aynı olması gereken çıktıyı kontrol et. Bütün kazançlar tek adayda kalmalı.

Bu deney Spar'ın tepe değişikliğini bilerek taşımıyor. Böylece 36. turun yararını varsaymadan kenar yolunun etkisi ölçülebilir. Güç, FPS, FG, gecikme, VSync ve ürün dosyaları korunur. Tekrarlanan testler bağımsız yeni sınav sayılmaz.
