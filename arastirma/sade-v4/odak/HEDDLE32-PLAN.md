# Ölçülemeyen kenar tepkisini sabit kabul etmeme · 3,00

[Weft](WEFT30.md) eksik artımı F+(v(Z)−v(I))·G ile hesapladı. F o anda ölçülen artım, I girdisi, Z eksik geçişin girdisi ve v(x)=x(1−x)+1/255². G aynı renkli düz komşudan elde edilen yerel eğim. Uygun komşu yoksa G sıfır kabul edildi. Bu durumda yeni bir gözlem olmadan iki farklı girdi için aynı artım kullanılmış oldu. [Reddedilen üç yöntemin](PLAIT29.md) aksine esas alınan alan, ilk sekiz koşulun eski sınırının içinde kalır.

Yeni deney Pinion'un uç kanal kuralını korur. Düz ton ile renk sınırı ayrımını yalnız bir veya daha fazla gözlem destekliyorsa uygula. Aksi durumda merkez Pinion'un mevcut bağımsız hesabını izler. Geçmiş güveni ve yaş yeterliyse merkezden gelen bilinen çifti koru. Dört doğrudan komşudan merkezle aynı renkte olan ve kendi dört komşusu da o renkte olan noktaları ara. Komşunun artımı D ve girdisi J olsun. Kanalların hepsinde J kesinlikle 0 ile 1 arasında ve |D|≤v(J) ise G=D/v(J) tanımlanır. Aynı merkez ölçümü F ile uyumlu kalmak için Z=I olduğunda sonuç F olmalı. Komşunun gösterim rengini alma.

- **Heddle** bir geçerli gözlem ister. Eksen sırasındaki ilk ölçüm kullanılır.
- **Flax** aynı işlemi yalnızca merkez ve dört komşu içinde toplam iki farklı RGB varsa yapar. Böylece farklı malzemelerin aynı konuma yığıldığı bağlantı noktaları başka bir yüzeyin eğimine dayanmaz.
- **Satin** en az iki farklı geçerli komşu ister. Bütün ölçümlerde kanal başına en büyük ile en küçük G farkı en çok 2/255 olmalıdır. v'nin değişimi en çok 1/4 olduğundan bu eğimlerin herhangi birinden çıkan tahminler kanal başına en fazla yarım kod ayrılabilir. İlk ölçümü kullan, ortalama alma.

Yalnız 3,00. Yeni doku okuması veya eşzamanlama yok. İlk yüzey grubunun iki koruma sınamasını, tüm gruplarda Pinion'a göre temiz eş değişimini, yeni ve giden sıçramaları, en ağır pikseli, yamayı, kareyi ve statik komutları doğrula. Önce 44 koşul, sonra açılmış Harbor. Drift çalışıyor ve hiçbir çıktısı bu planın parçası değil. Yeni üç yöntem, Drift'teki tek adaylı bağımsız karşılaştırmaya eklenmeyecek.
