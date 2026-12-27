# 2,00 · Renk yönünü taşıma ön deneyi

Aralık'ın Small 2,00 sahne sınavında toplam etki büyüklüğü korunurken yerel etki kayıpları görüldü. Bunun üzerine eski artımın renk yönünü değiştirirken uzunluğunu korumayı denedik. Bütün sayılar [önceden tanımlanan sentetik bankanın](../two/PLAN.md) sonuçlarıdır. Bunlar V3 veya gerçek ağ karşılaştırması değildir.

## Kural

Önceki aynı yuvanın işaretli RGB artımı O, yeni ölçüm N, diğer yuvanın son artımı G olsun. Son iki karenin yön değişimi için O×N vektörü kullanılır. Paydada iki vektörün ortalama kare uzunluğu, iç çarpımlarının mutlak değeri ve kanal başına bir kodun karesi bulunur. Bu oran u ise t = u / (1 + √(1 + u·u)). [Hesap](arc.glsl) G yerine şu vektörü önerir.

    G' = G + 2 t × (G + t × G) / (1 + t·t)

Bu bir dönmedir. Birim güvende G' ile G aynı uzunluktadır. Güncel ağın ölçümü aynen kendi geçişine girer. Kısmi güvende yön ve uzunluk ayrı hesaplanır. Zıt yönlerde sıfıra yaklaşan toplam için tek bir vektör seçilir. Güven yoksa diğer yuvaya güncel ölçüm önerilir. Ek komşu okuması yoktur. Bu formül son stil hesabından veya RGB8 nicemlemesinden sonraki etkiyi garanti etmez.

## Sonuç

Aynı sekiz giriş özetini doğrulayan [hesap](arc.py) ve [ham ölçümler](results.json) ortalama mutlak hata ile ardışık hatanın RMS değerini verir. Her ölçü RGB8 kodu cinsindendir.

| Koşul | Aralık | Dönme |
|---|---:|---:|
| Güvenilir sabit alan | 0 / 0 | 0 / 0 |
| Doğrusal değişim | 0,207 / 0,818 | 0,276 / 0,577 |
| Parlama | 0,632 / 2,289 | 1,375 / 3,540 |
| Açılan alan | 0,298 / 1,383 | 1,623 / 4,315 |
| Bozuk hareket | 1,330 / 3,849 | 1,330 / 3,849 |
| Yanlış güven | 0,250 / 1,207 | 2,585 / 3,027 |
| Gözlenemeyen değişim | 3,266 / 3,337 | 3,266 / 3,337 |
| Kirlenen girdi | 1,811 / 5,561 | 3,614 / 5,119 |

Doğrusal değişimde hata daha az oynadı. Açılmada 6.053 yeni sıçrama oluştu, Aralık'ta 3.312. Güvenilir olmayan büyüklüğü korumak da hatayı taşıyor. Geçmişin hangi yüzeye ait olduğu ayrı bir sorundur. Gerçek ağ kararı beklemededir.

Derlemenin ilk denemesi GLSL'de ayrılmış bir sözcük değişken adı olarak kullanıldığından başarısız oldu. Kaynak özeti `8d444c12a9823a3a9b5101cfa4c80d3b0cf416632360965419e07d1e487e99d9`. Düzeltmenin ardından iki SPIR-V dosyası doğrulandı. Beş birim testi ve yeniden hesap geçti.

```bash
python3 -B -m unittest discover
python3 -B arc.py --verify
```
