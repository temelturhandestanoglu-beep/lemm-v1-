# Açık oyun sonuçları

Her satırda karşı modeller o satırın kendi X girdisinde ölçülür. Farklı oturumlarda kamera ve fizik zamanı değişir. Aşağıdaki sütunlar arasında aynı kare karşılaştırması yapılabilir. Farklı satırlardaki ortalamaların çıkarılması eşli değerlendirme sağlamaz. T ve L tek lambalı 9 karenin, Taa iki lambalı ayrı 9 karenin tam görüntü doğrusal RGB MAE ortalamasıdır. Ana eşik T−X, L−X, Taa−X ve Taa−F farklarının her biri için en çok +0,001. Eşiği aşmamak tek başına olumlu karar vermez.

| Canlı ağ | T için X | T için R42 | T için Y | T için sabit ortalama | L−X | Taa−X | Taa−F | Durum |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| P01 | 0,02170121 | 0,02065044 | 0,02044952 | 0,02223010 | +0,00277883 | +0,00166712 | +0,00184090 | Kaldı |
| P06 | 0,02170849 | 0,02074678 | 0,02195964 | 0,02179052 | +0,00526490 | +0,00569282 | +0,00576869 | Kaldı |
| P07m | 0,02378283 | 0,02263463 | 0,02291748 | 0,02299747 | +0,00524202 | +0,00459500 | +0,00470911 | Kaldı |

## Gerileme kontrolleri

P00, R52 tanısını güncel bir yalıtılmış çalışma alanında dokuz eşleşmiş kareyle yeniden kurdu. T hatası X 0,02044589, R42 0,01930965 ve R52 0,01942714. L hatası X 0,00486639, R52 0,00700521. Önceki tamamen kapalı doğrudan kol gözlemi 8 karede tekrarlandı. Fence 52. oynanış karesinde ortak R49, R51, R52 kapısı 0,101285 oldu. Eski sonuçta R42 ile T hatası %4,52 azalırken L hatası %39,10 artmıştı. Bu tarihsel sonuç yeni T ve L hesaplarına katılmaz.

P01 ve P06 ayrı denemelerinde canlı çıktı CPU'dan en çok 1 RGB8 kodu farklıydı. HUD sonrasında orta bölgede korunan değişen piksel sayısının alt sınırı sırasıyla 4323 ve 9241 oldu. İlk farklı tensör yerel karar kapısıdır. Sabit ortalamaya alınca bağımsız CPU yoluyla karşılaştırılan son RGB8 değişim oranları %60,87 ve %37,58 idi. P06 için T hedefinde merkez dışı bağlamın tamamını kesmek 0,02083324, serbest kolu kesmek 0,02158109 verdi. Bu iki müdahale ayrı uygulanır. Yerel karar değişiminin fayda getirmesi zorunlu değildir.

P07m ilk 18 karede aynı koşulları sağladı. CPU en çok 1 kod, görünür merkez en az 7740 piksel. Sabit karara geçince %22,52 piksel değişti. Eksik lamba deneyinde X'e göre T hatası %3,64 azaldı. R42 yine daha az hata verdi. İç ışık bölgesinde X 0,02992902 ve Y 0,02725331, etkilenmeyen bölgede X 0,00331832 ve Y 0,00516591 oldu. Işık etkisi iç bölgede doğru yönde, nötr bölgede ve normal oyunda hatalı yöndedir. P07m ve P06 bağımsız oturum sonuçlarından model farkı çıkarılamaz.

## Geçersiz denemeler

İlk P06 derleme denemesi C++ başlık tamponu ile yerel dizinin aynı adı kullanması nedeniyle durdu. Hiçbir oyun karesi puanlanmadı. Dışa aktarıcıdaki ad düzeltmesi sonrasında aynı ağırlıkla yeni derleme kullanıldı. İki ayrı P06 Atrium ön denemesi de geçersiz. Ret nedenleri, aynı eşikler ve sonraki denemeden önce yapılan ölçüm hazırlığı `MASK.md` içinde. Bunlar esas 9+9 kayıtlarından ayrıdır. `red.txt` temel modül henüz yazılmadan yapılan ilk testin kısaltılmış çıktısıdır.

## P07m için ek ölçümler

Tüm 30 karede merkezde korunan değişiklik en az 7311 piksel. Aynı malzeme için ≥64 örnek veren kareler kendi içinde eşit ağırlıkla değerlendirilmiştir.

| Bölge | Koşul | Kare | X | Y | Sabit karar | R42 |
|---|---|---:|---:|---:|---:|---:|
| Top gölgesi | Tek lamba | 9 | 0,012435 | 0,012224 | 0,012220 | 0,010800 |
| Metal | Tek lamba | 6 | 0,150624 | 0,142733 | 0,142889 | 0,149748 |
| Top gölgesi | Normal | 9 | 0,002041 | 0,011198 | 0,010941 | 0,004434 |
| Metal | Normal | 6 | 0,041754 | 0,043927 | 0,043830 | 0,043619 |

Krom ve gölgenin eksik lamba altında iyileşmesi normal oyuna taşınmadı. Atrium haritasında mermer malzeme adı var fakat seçilen bakışlarda mermer çıkarılınca değişen piksel bulunmadı. Taş için yön bilinmiyor, ten yok. Normal oyunda komşu parlaklık farkı hatası ham X 0,007731 ve Y 0,008359, ton eşlenince X 0,007701 ve Y 0,008372. Ton farkı bu gerilemeyi açıklamıyor.

Atrium ve Climb ek dizilerinde beşer ardışık aralıkta ekran konumundaki hedef hatası değişimi X 0,001591, Y 0,002195, R42 0,003781. Ek iki rotada kayıpsız aynı X için P06'yı özel hesapla yeniden ölçtük. P07m raporuyla bütün X, T, N, L, yeniden çizim, maske, alfa, kare ve fizik kimlikleri uyuştu. Aşağıdaki P06 sütunu çevrimdışı RGB8, P07m ise canlı çıktı.

| Ek rota | Tam kare X | P06 | P07m | Gölge X | Gölge P06 | Gölge P07m |
|---|---:|---:|---:|---:|---:|---:|
| Atrium | 0,004030 | 0,008678 | 0,008778 | 0,001856 | 0,007681 | 0,010578 |
| Climb | 0,002754 | 0,005172 | 0,007129 | 0,001883 | 0,006032 | 0,004171 |

İki ek rotada da tam kare kaybı artıyor. Gölge hatası P06'ya göre Atrium'da arttı, Climb'da azaldı ve her ikisinde X'ten kötü kaldı. Bu sonuçlar aynı kamera anına dayanan açık tanıdır. Yeni kilitli aile başarısı veya malzeme genellemesi kararı çıkmaz.
