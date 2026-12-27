# Yerel ışık değişiminde ikinci cevabın yapısı

Witness'ın [bilinen en kötü renk penceresi](REACH.md) ikinci ağ ışık değişimi, merkez (373,199), kare 6. Olaylı ve olaysız Variance ölçümünde 25 pikselin tamamında X, N, I ve R aynı. O 25 pikselde de farklı. Yeni yol o ana kadar hiç müdahale etmediği, karşı ölçümü eksik ilk yuvada çalışacak. Sahne, konum, çözünürlük, yaş numarası veya vekil ağın gerçek formülü yönteme girmeyecek.

## Ayrı bir giriş sınıfı

Güç 3,00, gruplu, ilk yuva, g_new pozitif, v4_valid yanlış, v4_gap pozitif. Witness erken desteğinin dışında. X kaynak, F gözlenen artım, Y gösterim için ilk post ile ölçülen ilk renk. Dört birim komşuda L(X)=merkez eksi komşu ortalaması yalnız değişimi modellemek için. Renkleri yumuşatan bir filtre, gösterim renkleri ortalaması ya da güç azaltma yok. Yerel tepkinin ayrışması

    F = a · V(X) + h · L(X)
    V(z) = z(1−z) + (1/255)²
    ikinci artım = (F − h · L(X)) · V(Y) / V(X) + h · L(Y)

Vektör çarpımları kanal başına. İlk artım her koşulda merkezin kendi gerçek gözlemi. İlk post stil ve yoğunlukları korunacak. L(Y) için komşu girişleri X+N ile yaklaştırılır. Yalnız komşularda bu tahmin kullanılır. V4'ün renk ve gösterim yolu, dolayısıyla gap kaynaklı düzeltmesi aynen korunacak.

1. Radial. h=0. Hata ikinci katkıdan mı yoksa sonraki renk işleminden mi geliyor?
2. Diffuse. Dört komşuya göre F/V ve L/V değişimlerinden ortak eğimi hesapla. Komşu k için u=L(Xk)−L(X) V(Xk)/V(X), v=Fk−F V(Xk)/V(X). h, Σ(u·v)/(Σ(u·u)+12/255²). Kanal başına farklı renk kazancı a, ortak uzamsal h. Gözlem bir kod belirsizliğine karşı düzenlenir.
3. Tensor. Aynı çözümü kanal başına ayrı uygula, kanal başına 4/255². İki modelde de |h|≤1. Bu sınır girdinin yerel değişimine uzamsal katsayının tek başına birden büyük tepki vermesini önler. Son katkı ayrı kırpılmayacak. İlk iki düzeydeki renk etkisi ve güç yolu korunacak.

## Karar

Önceki sabit kontrol ve ham renklerle tüm koşullar. Destek dışında Witness’a tam eşitlik ve tüm olaysız eşler kontrol edilecek. Dört sahne, iki ağ, altı yaş, beş geçiş, ortalama ve yerel kayıp, en kötü 5×5, yeni renk sıçramaları ve keskinlik. Deney doğrudan beklenmeyen bir sonuç verirse olumsuz sonuç da saklanacak. Phaseveil çıktısı bu tasarımdan önce incelenmedi ve bu deneyde kullanılmayacak. 3,00 dışında etkinleştirme yok.
