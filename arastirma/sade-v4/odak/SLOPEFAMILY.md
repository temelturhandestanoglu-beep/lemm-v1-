# İkinci geçişte parlaklığın yönü

[İki noktadaki alt sınır](SLOPEBOUND.md) üzerine, 16 parlaklık teriminin yerini 130 terimle değiştirdik. **Bu genişlemede bile ikinci geçiş büyürken ortak parlaklığın büyümesini her terimde ayrı engellemek eğitim hedefleriyle çelişiyor.** Bulgular bütün monoton işlevlere genellenemez.

[Özellikler ve çözüm](slopefamily.py) · [Gram matrisleri ve çarpanlar](evidence/slopefamily.json) · [Testler](test_slopefamily.py)

## Tek yönlü katkılar

Her merkezde a = P − X, b = Q − P, s = Q − X, t = b − a. X ve P sabitse Q arttığında b, s ve t aynı miktarda artar. Yalnız a ve X kullanan 40 parlaklık katsayısı işaret ve büyüklük bakımından serbest. Renk için önceki altı parçalı Signed modeli kullanıldı. İmkânı genişletmek için onun katsayı sınırlarını da bu alt sınır hesabında kaldırdık.

Her b, s ve t kanalında on artan veya sabit eğri kullanıldı. Bunlar özdeşlik, X ve doygunluğa bağlı ağırlıklar, sıfır yakınında eğimi değişen rasyonel eğriler, kareköklü eğri ve kırpmayı içerir. 90 katsayının her birinin sıfır ya da negatif olması istendi. Böylece Q’nun bir kanalı artarken ortak parlaklık artmaz. Çok büyük negatif eğim de istenmeyen bir sıçrama doğurabilir. Bu deneyde o tarafı serbest bıraktık.

## Alt sınır

Aynı 96 eğitim bölgesinde, üç stildeki 15 ham eşitsizliğin ağırlıklı toplamı kuruldu. Pozitif çarpan alan ölçüler yalnız N1 ve N3 karesel uzaklıklarının kendi üst sınırlarından farkları. Her ağırlık negatif olmayıp toplamları bir. Bu nedenle en büyük ihlal ağırlıklı toplamın en az kendisi kadar büyük.

90 katsayı sıfır alınırken serbest 46 katsayı için ağırlıklı toplamın en küçüğü 0,27110380 kod². Serbest kısımda kalan yarım gradyanın mutlak değeri 10⁻⁹ altında. Sınırdaki 90 terimin yarım gradyanları −3,42289 ile −0,06100 arasında. Bu noktadan izin verilen bir yöne gidince doğrusal katkı negatif olamaz. İkinci derece değişim de negatif olmayan bir ağırlıklı kareler toplamı. Dolayısıyla pozitif alt sınır 90 terim birlikte açıldığında da sürüyor. İlgili serbest çözümün en büyük karesel ihlali 0,27110743 kod².

[İlk örnekteki](SLOPEBOUND.md) kesir denetiminden ayrı olarak bu hesap kayan noktalıdır. Program veri matrislerinin simetrik özdeğerlerini, ağırlıkların işaretini ve normal yönlerini denetler. Saklama, hareketli sahneler, farklı bir renk temsili ve donanım hesaba girmedi.

Odak dizininde `python3 -B test_slopefamily.py` ve `python3 -B slopefamily.py` kaydı doğrular. `python3 -B slopefamily.py "$DATA"` dokuz özgün görüntünün eğitim alanlarından matrisleri yeniden çıkarır.
