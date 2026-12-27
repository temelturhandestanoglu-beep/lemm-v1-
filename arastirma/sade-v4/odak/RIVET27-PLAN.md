# Aynı merkezde önceki karşı artımı tekrar kullanma · güç 3,00

Bu hipotez hazırlanırken Lantern sonucu açılmadı. Yalnız açılmış geliştirme görüntüleri ve V4 iç akışı kullanılıyor. Filament'in iki saçak grubunda 3847 yeni renk adımının 2840'ı tek piksellik parlak çizgilerde. İlk açık yaştan ikinciye 1218, sonraki dört aralıkta 874, 427, 321 ve 0. Bu sayılar [ham baytlardan](wirejump27.py) ayrı hesaplandı. Bütün yüzeylerde tek sayılı karede açılan merkezlerde toplam 2777 ve çift sayılı karede açılanlarda 1070 olay var. Örtücü geometrisinin de kareyle değişmesi nedeniyle bu tek başına yuva etkisini kanıtlamaz.

**Hipotez.** Birinci yuva yeniden ölçüldüğünde merkezde önceki ikinci artım güvenilir hale gelmiş olabilir. İlk ağ çıktısı kararlıysa başka bir kaynaktan ikinci artım tahmin etmek gereksiz dalgalanma üretebilir. Eski ikinci artımı güvenilir olmadan almak ise önceki yüzeyin rengini taşır. Sadece güncel birinci artım kullanılacak. Önceki ikinci artım geri izdüşümden sonra aynı pikseldeki veriden alınacak. V3, önceki bitmiş görüntü ve başka bir adayın gösterimi yok.

Sadece 3,00 gruplu, boşluk yok, yeni açılmış, çevre geçersiz, ilk yuva ve merkez güveni ≥0,999. Filament'in diğer yolları aynı. Testte zaman veya sahne adına göre dallanma yok.

- **Rivet**. Sadece Filament'in tanıdığı parlak sırtlarda merkez güveni ve taze artımın aynı yuvanın eski değeriyle her kanalda en fazla yarım kod farklı olması.
- **Latch**. Aynı yarım kod doğrulamasını bütün yüzeylere genişlet.
- **Tenon**. İlk geçişin önceki ölçümü doğru olmayabilir. Alternatif olarak açılma bilgisi en az iki adet 1/6 eskime geçirmişse ikinci artımın yeni yüzeye ait olduğunu varsay. Sınır tam 2/3, altı adımlık mevcut gecikme tanımından. Komşudan gelen eskilik ve yarım duyarlık nedeniyle bu yalnız dolaylı bir işaret.

İlk ölçüm sekiz koşul ve 16 saçak. Durdurma ve kamera grubu aynı denetimlerle ayrıca yapılacak. Filament'in ilk geliştirilen 36 koşulunu koruyup her yeni adımı ve 5×5 alanların kaybını ayrı değerlendir. Filament bağımsız sınava tek başına girdi. Yeni adaylar onun puanını alamaz.
