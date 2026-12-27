# Parlak çıkıntıda artım yönü · 3,00

[Drift çizgi tanısı](DRIFTLOSS35.md) · [İlk iki ara görüntü](WIRETRACE35.md) · [Mast](MAST35-PLAN.md). 52 koşul ve Drift artık geliştirme verisidir. Bağımsız Cut ilk ölçümü yalnız Pawl'a ait. Bu değişiklikler Mast üzerinden üç ayrı programda, aynı yöntemle derlenip yeniden ölçülecek. Mast'ın genel başarıya ulaştığı varsayılmıyor.

## Hangi örnekler?

İlk gözlem X, ikinci ağın girdisi I, taze artım F ve E = I−X. Hepsi 0…1 ölçeğinde. İkinci yuvada, yeni açılmış yerel parlak tepede, geçerli geçmiş, kenar veya düz zemin kestirimi, aynı renkte güvenilir çift ve merkez güveni yokken düşün. Her kanalda E ve F aynı işaretle orta değere yöneliyor. X−E birim aralığın dışına gidiyor. Yani hareket başlangıcın terk ettiği sınıra olan uzaklığından büyük. I tam uçta bulunmuyor. Bütün kanallarda |F| ≤ I(1−I)+1/255² ve seçilen kanalda |F|, artım yönünde I'nın kullanılabilir aralığını aşmıyor. Koşulun sağlanmadığı kanalda Mast'ın hesapları korunur.

Mast iki adımda v(z) = z(1−z)+1/255² ile F·v(z)/v(I) kullanıyor. X uç renge yaklaşırken model, F sınıra doğru da gitse sınırdan uzaklaşsa da artımı sıfıra yaklaştırıyor. İkinci durumda kanalın kısıtlı olduğu yön öteki yön. F < 0 için h(z)=z, F > 0 için h(z)=1−z dersek yalnız artımın yönündeki mesafenin aynı kesrini kullanmak mümkün. r = F/h(I), |r| ≤ 1. Yeni konum z+r·h(z), z ile gidilen sınırın dışına çıkamaz. Etkinlik stil adımı öncesindeki ara görüntü içindir. Çıkış renk kayması olmayacağını kanıtlamaz.

## Üç karşılaştırma

1. **Spar** ilk artımı doğrudan F alır. İkincisini ilk ara görüntüden özgün iki yönlü v ile hesaplar. Ölçü iki uygulama arasında yaklaşık sabitse ilk tahmin iyi olabilir.
2. **Yard** ilk artımı r·h(X) alır. İkinci adımı ilk ara görüntüden yine v ile hesaplar. Tek yönlü modelin ilk adımda fazladan ne yaptığını Spar'a göre gösterir.
3. **Jib** ilk tahmini Yard gibi yapar. İkinci artımı gerçek ilk ara görüntü P'den r·h(P) olarak hesaplar. Stil kapalıyken kalan aralığın iki adım sonundaki oranı (1−|r|)² olur. Ölçüm gerçekte v ile değişiyorsa üç öneri de ters etki yapabilir.

Kanal ve yönden bağımsız davran. Çizgi rengi, sahne, saat, adres, ağ veya sınav kimliğini kullanma. Gözlemlerden sonra geçerli çift ve güven yollarının, stilin ve gösterim gücünün değişmediğini denetle. Eşiği, diğer güçleri, ürün veya kare üretim ayarlarını değiştirme. İlk sekiz koşulda özgün alan koruması, örtücüsüz eş, önceki örnekler ve derleme sayısı. Sonra 44, 52, Drift üzerinde ayrı hareket, renk, iz, sıçrama, taşma, en kötü kare ve yerel değişimler. Yeni bir kaybı ortalamaya saklama.
