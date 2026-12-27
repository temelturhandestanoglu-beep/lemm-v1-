# 17. seri · Hedeflerin birlikte dayattığı hata

**N1 üst sınırı 7,46 iken, hedef görüntülerin kendisine erişilse bile en düşük N3 hatası birleşik ölçümde 2,62537 koddur.** Sınır 7,34’e inince bu değer 2,89435 koda çıkıyor. Her stile ayrı orantılı sınırlar koymak iki değeri de biraz yükseltiyor. Asıl maliyet N1’e yaklaşırken giriş X’ten yeterince uzakta kalma zorunluluğundan geliyor.

Yalnız faz sıfırdaki 96 eğitim bölgesi kullanıldı. Birim, bütün RGB kanal örnekleri üzerinden 8 bit kod cinsinden RMS. X giriş, Q ikinci geçiş, N1 ve N3 karşılaştırma görüntüleri, Y varsayımsal çıkıştır. **Bu bir matematiksel alt sınırdır.** N1 ve N3 doğrudan hesaba giriyor. Bu nedenle çözüm çalışan bir görüntü yöntemi olamaz. RGB kutusu, son sınırlama, yuvarlama ve gerçek zamanda erişilebilen bilgi ayrıca kısıtlanmadı. Başka görüntülerdeki hata için bir sonuç çıkarılamaz.

## N1’e yaklaşmanın maliyeti

Birleşik ölçüm 96 bölgeyi tek vektör sayar. Ayrı ölçümde her stilin 32 bölgesine bağımsız bir çıkış tanınır. N1 üst sınırı stile ait RMS(N1−Q) ile, X ve Q alt sınırları RMS(X−Q) ile orantılıdır. Her sınır grubunun üç stil üzerindeki kareli ortalamasının kökü birleşik sınırı verir. Bağımsız çözümlerin N3 hataları da kareleri üzerinden birleştirilir.

| N1 üst sınırı | Birleşik N3 | Standard | Natural | Cinematic | Orantılı ayrı N3 |
|---|---:|---:|---:|---:|---:|
| 7,46 | 2,62537 | 2,69592 | 2,93578 | 2,25019 | 2,64261 |
| 7,34 | 2,89435 | 2,97778 | 3,14890 | 2,55714 | 2,90527 |

N3’ün kendisi X ve Q alt sınırlarını sağlar. N1’e uzaklığı 9,99687’dir. Yalnız N1 şartıyla en yakın nokta N3’ten N1’e giden doğru üzerindedir. Bu nokta X’ten en az 14,03 kod uzakta olma şartını kaçırır. N1 sınırı sıkılaşınca eksik mesafe 0,18056’dan 0,29389’a çıkar.

| Birleşik N1 sınırı | Yalnız N1 ile N3 | X eklenince N3 artışı | Son Q uzaklığı | 1,94 üzerindeki pay |
|---|---:|---:|---:|---:|
| 7,46 | 2,53687 | 0,08850 | 2,70453 | 0,76453 |
| 7,34 | 2,65687 | 0,23747 | 2,62133 | 0,68133 |

N1, X, Q sırasıyla eklendiğinde zorunlu hata karesi katkıları ilk satırda **6,43572 + 0,45684 + 0**, ikinci satırda **7,05897 + 1,31827 + 0** kod². Bu sıralı maliyetler ile yön izdüşümleri farklı büyüklüklerdir. Örneğin ilk çözümde Y−N3’ün N3’ten N1, X ve Q’ya doğru birim yönlerdeki izdüşümleri sırasıyla 2,55972, 2,29565 ve 2,40968 koddur. Yönler birbirine dik olmadığı için bu üç sayının kareleri toplanamaz. [Kayıt](evidence/oraclebound.json), ilk ekseni N3’ten N1’e yönelten dik ayrıştırmayı da içerir.

**Q şartı en iyi noktada ek maliyet getirmiyor, ancak diğer iki koşuldan çıkmıyor.** N1 ve X’i sağlayıp Q’ya yalnız 1,63669 ve 1,63995 kod uzakta kalan karşı örnekler kayıtta yer alıyor. İki birleşik sınır ve altı stil çözümünün hepsinde N1 ile X etkin, Q serbesttir.

## Çelişkinin başladığı nokta

Üçgen eşitsizliğinden RMS(Y−N1) ≥ 14,03 − RMS(X−N1). N1’den X’in ters yönünde ilerleyince bu sınıra ulaşılır ve Q koşulu da sağlanır. Böylece birleşikte **6,80409** altındaki bir N1 bütçesi olanaksızdır. Her stilde ayrı sınır konulduğunda aynı hesabın birleşik N1 ölçeğindeki eşikleri Standard için 6,67308, Natural için 6,87038, Cinematic için 6,90072’dir. Üçüne birlikte yeten en düşük bütçe **6,90072** olur.

## Alt ve üst sınırın doğrulanması

[Hesap](oraclebound.py) yalnız [stylebound](evidence/stylebound.json) ve [spectrumfit](evidence/spectrumfit.json) içindeki Gram matrislerinin sıfırdan sayılan 44, 45, 46 numaralı satır ve sütunlarını kullanır. Fark vektörleri sırasıyla a = N1−Q, b = N3−Q, c = X−Q. İki bağımsız kaydın bu alt matrisleri arasındaki en büyük fark 2,4 × 10⁻¹³ kod².

Y−Q = y olsun. Aranan uzaklık ‖y−b‖, sınırlar ‖y−a‖ ≤ R, ‖y−c‖ ≥ S ve ‖y‖ ≥ T. İki etkin kürenin kesişiminde u = c−a için iç çarpım ⟨y−a,u⟩ = (R² + ‖u‖² − S²)/2 olur. u’ya dik kalan bileşen, b−a’nın aynı düzleme izdüşümü doğrultusunda alınır. Karşılaşılan bütün örneklerde kesişim vardır.

Küresel doğrulamayı ayrıca yaptık. Pozitif λ ve μ için amaç karesine λ(‖y−a‖²−R²) + μ(S²−‖y−c‖²) eklenir. Uygun her noktada bu ek terim sıfır veya negatiftir. 1 + λ − μ pozitif olduğundan toplamın tüm uzaydaki en küçüğü (b + λa − μc)/(1 + λ − μ) noktasındadır. Bu alt sınır, üç vektörün oluşturduğu düzlemin dışındaki çıkışlar için de geçerlidir. Üst sınır için üç koşulu doğrudan sağlayan kesirli bir nokta kullanıldı. Bu noktayı üretirken N1 bütçesinin karesi 10⁻¹³ azaltılıp X eşiğinin karesi 10⁻¹³ artırıldı. Doğrulamada özgün sınırlar kullanıldı.

[Bağımsız test](test_oraclebound.py) her iki kayıttaki ondalıkları tam kesirler olarak okuyup alt ve üst sınırları yeniden denetler. Sonuç aralıkları 2 × 10⁻¹¹ koddan geniş değildir. Bu kesinlik kayıtlı Gram matrislerine aittir. İşlem üç kontrolle tekrarlanır.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B oraclebound.py
python3 -B oraclebound.py --check
python3 -B test_oraclebound.py
```
