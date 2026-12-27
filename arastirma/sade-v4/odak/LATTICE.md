# Dönen kafes · 72 yeni CPU akışı

**Dört yeni adayın tüm akıştaki ortalama RGB hatası 72 koşulun hiçbirinde V3’ü aşmadı. Son üç kare ayrı ölçüldüğünde her aday 72 koşulun tamamında geriledi.** Son karelerde yalnız üç farklı hedef görüntü kaldığından bu tekrarlar bağımsız 72 görüntü sayılmaz.

[Yöntemler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8b1b1996a28a49fc369fa277d0fa9e44eb72375a) ve [sahne](lattice_scene.py) ilk toplu ölçümden önce ayrı kaydedildi. Girişler ile hedeflerin sıralı SHA-256 değeri `fe184895ab7928d5e941f1e172bc0cfaf3163d4afc210e4697b35616b61cf8fb`. Bu sahne artık bilinen bir karşı örnektir.

## Tasarım

48 × 30 alanda koyu ve dokulu bir zemin iki yönde kayar. Önünde kesirli örtüyle oluşturulan ince teller döner. Bir saniye içinde ani duruş, yeniden hareket, aydınlatma darbesi ve sahne değişimi vardır. İlk dört kare yalnız geçmişi hazırlar. 24, 48, 72 ve 120 kare/sn hızları, iki başlangıç fazı, baskın yüzeyin geometrik hareketi veya bir kare gecikmiş ya da sıfırlanmış vektörler, üç analitik renk dönüşümü kullanıldı. Örtünün yarıdan fazla olduğu piksellerde baskın yüzey teldir. Kısmen kapalı bir pikseli tek bir vektör tam açıklamaz. İki boyutlu yeniden örneklemede bilineer ağırlıklar kullanıldı. Geçmiş her yerde kullanılabilir işaretli, açık bir sahne kesmesi sinyali sağlanmıyor.

Hedef üç ardışık renk dönüşümünün sonucudur. Pozlamayı, kanallar arası bağı ve parlaklık eğrisini temsil eden bu fonksiyonlar sentetiktir. NVIDIA görüntüsü, eğitilmiş ağ veya fiziksel ekran kartı süresi değildir. Bu deney 5.112 kareyi, 3.473.280 ölçülen piksel ve zamanı içeriyor. Alanlar farklı amaçlarla kesişebilir.

## RGB8 sonuçları

Önce FP16 sonra RGB8. Ortalama mutlak RGB hatası ve işaretli hata değişiminin mutlak ortalaması 8 bit kod biriminde. Kayıp sayıları 72 akışta V3’ü aşanları gösterir. 2.279.603 geçişte giriş RGB’si ve V3’ün R−G, B−G değerleri sabitti. Yeni adım bir renk farkında bir koddan büyük değişimdir.

| Yöntem | RGB | Kayıp | Değişim | Kayıp | Yeni adım |
|---|---:|---:|---:|---:|---:|
| V3 | 2,44076 | 0 | 0,72207 | 0 | 0 |
| Shield | 2,53831 | 45 | 0,51305 | 9 | 478 |
| Settle | 1,69073 | 0 | 0,38878 | 0 | 5.108 |
| Ochre | 2,70121 | 55 | 0,42167 | 0 | 3.118 |
| Drift | 1,85791 | 0 | 0,44832 | 2 | 8.883 |
| Traverse | 1,84718 | 0 | 0,46934 | 14 | 11.344 |
| Axial | 1,79235 | 0 | 0,46744 | 12 | 8.502 |
| Margin | 1,93066 | 0 | 0,46747 | 11 | 7.872 |

Drift’in genel değişim hatası ham ölçümde 12, RGB8’de iki akışta arttı. İnce tellerde RGB8 hatası 44 akışta arttı. En büyük 5 × 5 hata artışı 120 kare/sn, sıfır vektör, parlaklık eğrisi, ilk faz 0 koşulunda 66. karede (26, 10) merkezinde +1,6667 kod. Margin aynı konum ve karede +1,9333 koda çıktı. Kare sayımı ısınma dahil sıfırdan başlar. [Ham ve yuvarlanmış tüm kayıtlar](evidence/lattice.json).

## Sahne değiştiğinde ne oldu?

[İlk karşı deney](lattice_end.py) son kareleri hareket geçmişi olmadan yeniden üretti. 72 akışta son üç kareyle aynı ortalama, tam sıfır zamansal hata değişimi ve bütün yöntemlerin aynı sabit yanıtı doğrulandı. Aynı geometrinin iki zemin ve iki tel rengiyle dört birleşimi kullanıldı. Üç dönüşümün eşit ağırlıklı RGB8 hata ortalaması aşağıda.

| Zemin | Tel | V3 | Drift | Traverse | Axial | Margin |
|---|---|---:|---:|---:|---:|---:|
| İlk | İlk | 1,7724 | 0,8019 | 0,7568 | 0,7639 | 0,8235 |
| İlk | Son | 2,0509 | 1,1699 | 1,1242 | 1,1350 | 1,1981 |
| Son | İlk | 2,6918 | 3,4039 | 3,4454 | 3,2539 | 3,5785 |
| Son | Son | 2,9988 | 3,6994 | 3,7401 | 3,5529 | 3,8795 |

[İkinci karşı deney](lattice_terms.py) yalnız bu sabit karelerde yerel kestirimi ve öğrenilmiş renk cevabını ayrı ölçtü. 720 pikselin 549’u açık zemin, 166’sı tel kenarı, beşi tam tel. Son zeminde yerel kestirimin ortalama ağırlığı açık zeminde 0,3865 ve kenarda 0,0630. İlk zeminde bunlar 0,9719 ve 0,4378’di. Son açık zeminde Traverse yönteminin yalnız yerel kestirimi 0,1998, yalnız öğrenilmiş cevabı 4,2659 ve birlikte sonucu 3,0162 kod hata verdi. Aynı alanda V3 2,4485 kod. Bu sonuç, sabit bir parlaklık kuralının sınırını gösteriyor. Analitik hedefe uyumun JPEG veya gerçek oyuna taşındığı doğrulanmadı. İki parçayı tek başına çalıştırmak yalnız tanı içindir. Hiçbiri yeni onaylı aday değil.

[İlk ölçüm](evidence/lattice_end.json) · [İkinci ölçüm](evidence/lattice_terms.json)
