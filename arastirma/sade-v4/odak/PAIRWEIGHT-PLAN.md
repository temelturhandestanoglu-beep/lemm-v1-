# Eksik katkıda gözlemin güvenilirliği

[İki katkı denklemlerinde](CENTERSTATS.md) ilk katkının etkisi güçlüydü. Balance'ın ikinci ağda doku ayrıntısı hatası erken durumda artıp geç durumda düştü. Bu gözlem tek başına farklı evreleri seçmeye yetmez. Aynı denklemin eksik katkıya verdiği ağırlığı, o pikseldeki iki düzeltmenin birbiriyle ne kadar tutarlı olduğundan kestireceğiz.

## Denklem

[Önceki simgeler](CENTERLINE-PLAN.md) korunuyor. U yenilenen katkıdaki, V diğer katkıdaki duvar öncesi eksi sonrası değişim. p ve q aynı sırada aradığımız iki düzeltme. ρ iki artımın kendi aralarındaki işaretli bağını belirtir.

    ρ = 2 a·b / (‖a‖² + ‖b‖² + τ),  τ = 3/255²
    J = ‖p − U‖² + w ‖q − V‖²
        + (1 − w) (‖q‖² + ‖q − ρp‖²) + w ρ² ‖q − p‖²

Katsayı sabitken normal denklemin köşegenleri 1 + ρ² ve 2 − w, çapraz terimi −k ve sağ tarafı (U, wV). k = (1 − w)ρ + wρ². |ρ| ≤ 1 ve 0 ≤ w ≤ 1 için |k| ≤ |ρ|. Determinant en az 1. Ters matris doğrudan iki vektör için birlikte kullanılabilir. U, V yerine girdi renkleri üzerinde yumuşatma yok. w sıfırsa Coupled, bir ise Balance'ın matematik çözümünü verir. Son görüntüler karıştırılmaz.

## Üç güven kestirimi

- **Constant** w = 1/2. Ek gözlemin ağırlığını değiştirmeyen denetim.
- **Residual** w = τ / (τ + ‖V − ρU‖²). İki düzeltme arasındaki çelişki böleni büyütür.
- **Variance** ölçeği sabit tutmaz. z = τ + (1 − ρ²)‖U‖² ve w = z / (z + ‖V − ρU‖²). İki artım zayıf ilişkiliyken güncel düzeltme büyüklüğüne göre daha fazla belirsizlik tanır.

Bu üç ifade için güven bir olasılık veya kalibre edilmiş bir gürültü dağılımı değildir. Ölçülebilir üç hipotezdir. Geçmiş işareti, ağ, sahne adı, kare numarası veya komşu piksel güven formülüne girmez.

## Sınama

Aynı iki ağ ve 384 × 216 boyutlu dört eşli girdi. İlk geliş ve geç duvar koşulları [önceki deneydeki](centerline.py) gibi tek alan. Plum tekrarı, üç yeni denklem. Kırpma P ve Q için ayrı. Kesikli seçim veya V3 çağrısı yok. Önce bağımsız normal sistem, uç değerler, kanal ve yuva değişimi, büyük ve zıt düzeltmeler, sıfır enerji ve determinant sınırları denetlenecek. Sonra derlenmiş RGB8, açılış geçişleri, en kötü 5 × 5 alan ve dokuda yatay ve dikey komşu farkları incelenecek. Aynı alandaki en kötü karşı örnekler korunacak. Ortalama ve yerel koşullar ayrılacak. Her denklem tek başına değerlendirilecek. Daha önce tutulmuş Returnlight sınavı bu aşamada kullanılmayacak.
