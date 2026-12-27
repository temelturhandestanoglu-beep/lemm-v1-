# Işık ve açılan yüzey için giriş değişiminin yönü

[İki katkı deneyi](PAIRSUPPORT.md) düz duvar kaybını geri alırken ışıkta yararlı değişimlerin çoğunu da sildi. Bu iki yeni tanıda aynı Rowan gölgelendiricisinde yalnız ek k düzeltmesinin kullanılacağı anı sınırlayacağız. Plan, yeni Vulkan çıktıları üretilmeden sabitlenmiştir.

## Girdi ve koşul

Yerel `joined` yolunda geçmiş geçersiz ve hareket 0,25 pikselden az iken `before[0..4]` zaten okunuyor. Merkez ve (−4,−4), (4,−4), (−4,4), (4,4) konumlarındaki güncel giriş RGB'si aynı dokuz konumluk döngüde hazır. Her konum için Δᵢ = güncel giriş − aynı ekran konumundaki önceki BasePrev girişi. İki örnek arasında hareketle taşıma yapılmaz. Bu, geçmişin kullanılabilirliğiyle birlikte koşullanan fotometrik bir karşılaştırma.

Ek çarpan yalnız geçersiz geçmişte ve yukarıdaki hız koşulunda hesaplanır. Hız yüksek, karşılaştırma yok veya gereken değerler sonlu değilse yeni k sıfırdır. Geçerli geçmişte k zaten sıfırdır. Önceki ağ artışları, doldurulmuş katkılar ve depolanmış çıktı renkleri yeni işarete katılmaz. BasePrev rengi çıkışa taşınmaz. Yeni koşul yalnız tek bir skaler çarpan üretir.

## A · Merkez

    C = 255 maks(|Δ₀.r|, |Δ₀.g|, |Δ₀.b|)
    a = smoothstep(0,75, 2,5, C)
    kA = k a

İki eşik mevcut `still` hesabında kullanılan kod ölçeğinden gelir. Bir koddan küçük oynama için alt pay bırakılır. Merkezin değiştiği yüzey ile ışığı bu tek ölçümün ayırabildiği varsayılmaz.

## B · Beş konum

Önce A'daki a hesaplanır. Merkez yönüyle dört köşenin her birinin RGB iç çarpımı kesinlikle pozitif olmalıdır. Tek köşe değişmemişse, ters yöndeyse veya dikse B çarpanı sıfır alınır. Diğer durumda

    T = Σ Δᵢ
    E = Σ ‖Δᵢ‖²
    σ = 0,75 / 255
    h = kırp((‖T‖² − E) / (4 (E + 15 σ²)), 0, 1)
    kB = k a h

Pay farklı konumların ikili iç çarpımlarının iki kat toplamıdır. Cauchy eşitsizliğiyle ‖T‖² ≤ 5 E. Aynı değişimi veren beş konumda h = E/(E + 15 σ²). Farklı büyüklükler veya yönler uyumu azaltır. Paydadaki 15 kanal için gürültü payı bir tasarım varsayımıdır. Fiziksel sensör kalibrasyonu yapılmadı. Böylece küçük değişimler ve farklı renkli bölgeler sınırlanır. Aynı yönde birlikte açılan beş piksel yine ışık gibi görünebilir.

## Ölçüm

A ve B aynı k değerini hem eksik katkı düzeltmesinde hem renk ağırlığında çarpar. Boşluğun temel onarımı, güç 3,00, geçerli geçmiş, duvar işlemi, var olan renk ve hareket korumaları aynıdır. Yeni görüntü okuması, bariyer veya geçmiş yazımı olmayacak. Mevcut beş rengin işaretleri ve katsayıları ayrı bir gözlem kopyasından ölçülecek. Bu yol kalite hesabına girmeyecek.

[Önceki yüzey kaydındaki](BOUGHSURFACE.md) iki ağ, düz 30, düz 60, dokulu 30 ve koyu aydınlanma, olay ve olaysız eşi, 12 kare ve altı açık yaş korunacak. V3 tekrar edilecek. Beech, Aspen ve Rowan önceki ham sonuçlarıyla eşleştirilecek. Aynı koşullarda k etkinlik sayısı, merkez değişimi, aynı yöndeki beşli, uyum, mutlak iz, zamansal RMS, sıfırdan uzaklaşma, kötü piksel ve 5 × 5 pencere kaydedilecek. Rowan'ın Aspen'e göre kayıplarının ne kadarının geri alındığı ve ışık kazancının ne kadarının korunduğu ayrı denetlenecek. Özgün k kapalıyken Rowan'la ve yeni k sıfırken Aspen'le RGB8 farkları ayrıca sayılacak. Bu yerel yazılımsal Vulkan tanısı aday seçimi, eğitim, oyun veya zaman ölçümü değildir.
