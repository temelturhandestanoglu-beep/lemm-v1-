# 20. seri · Parlaklık ve renk yönünü ayırma

[Sabit formüller](SECTORPROBE.md) arasındaki N3 farkının büyük bölümü parlaklıktan geldi. Bir yöntemin parlaklığını, diğerinin kanal farklarıyla gerçekten aynı pikselde birleştirirsek hem N1 hem N3 iyileşir mi? Bu deney yalnız 96 eğitim bölgesindeki sürekli ve FP16 → RGB8 çıktıları kapsıyor.

## Ölçüm

Her pikselde beş bağımsız V4 formülünü hesapladık. Q ikinci geçiş. Her yöntem i için gᵢ = ort(Yᵢ−Q), hᵢ = Yᵢ−Q−gᵢ·1. Her (i,j) için yeni bir görüntü ürettik. Önce hⱼ sabitlendi. Sonra gᵢ değerini üç kanalın izin verdiği ortak aralığa taşıdık. Elde edilen her Yᵢⱼ doğrudan X, Q, N1 ve N3 ile karşılaştırıldı. Renk için Q seçeneği h = 0 anlamına geliyor. Aynı yöntemin iki parçasından başlamak özgün çıktıyı yeniden veriyor. Farklı yöntemlerin bağımsız puanları toplanmadı.

## Sonuç

Beş ortak parlaklık × altı renk yönü = 30 çıktı. En düşük sürekli N3 hatasını üreten birleşim N1 ve Q koşullarını kaçırdı. Yeni eşleşmelerin hiçbirinde N3, N1 ve etki koşulları birlikte Sector’ı geçmiyor. Aşağıdaki tablo her 1.119.744 merkezde doğrudan ölçüldü. Son sütun, özgün Sector’a göre N3 hatası artan eğitim bölgesi sayısı.

| Parlaklık / renk | N1 | X | Q | N3 | RGB8 N3 | Kayıp / 96 |
|---|---:|---:|---:|---:|---:|---:|
| Sector / Sector | 7,45396 | 14,03285 | 1,94156 | 3,79461 | 3,80418 | 0 |
| Sector / Ellipse | 7,45617 | 14,03378 | 1,94067 | 3,79679 | 3,80632 | 60 |
| Sector / Larch | 7,57792 | 14,15584 | 1,92053 | 3,73928 | 3,74904 | 15 |
| Larch / Jasper | 7,43947 | 14,12124 | 2,06401 | 4,04971 | 4,05818 | 73 |
| Larch / Larch | 7,37506 | 14,04693 | 1,94265 | 4,01237 | 4,02151 | 68 |

Sector / Larch’ta 101.910 pikselde ortak parlaklık sınıra takıldı. Sürekli kanal farkları aynı tutulduğu halde saklanan R−G veya B−G, 459.050 merkezde özgün Larch kodlamasından farklı. Bu sayı V3’ün sabit kaldığı hareketli örnek sayısını ölçmez. Sector / Ellipse’te sürekli N1 7,46’nın altında kaldı. Saklamadan sonra 7,461328’e yükseldiği için elendi. Larch / Jasper ikilisinde sürekli N3 eğitim V3 değerinden kötü. [Bütün hesaplar](evidence/component.json) stil ve bölge bazında saklandı.

## İzleyen deney için çıkarım

Güç sınırları arasında yeterli pay kalmadığı için bir bileşeni değiştirirken diğer katsayıları sabit tutmak uygun sonuç vermedi. Bir sonraki modelde ortak parlaklık ve renk doğrultusunun katsayıları aynı optimizasyonda seçilmeli. Parlaklık hedefe yaklaşırken renk yönü bozulan ve Q zaten doğruyken yanlış düzeltme alan kümeler ayrı ölçülmeli. Gizli sınav görüntüleri ve Canopy henüz kullanılmadı.

Kaydı denetlemek için bu dizinde `python3 -B component.py`. Yeniden hesaplamak için önce `python3 -B sectorprobe.py --check "$DATA"`, ardından `python3 -B component.py "$DATA"`. [Birim testleri](test_component.py) aynı yöntemden yeniden kurmayı ve kanal farkı korunumunu kontrol eder.
