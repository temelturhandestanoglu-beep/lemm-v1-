# İki katkıdan üçüncüye · 3,00

[Önceki kontrolde](SYNCED.md) Tonal serisinin daha düşük geçmiş etkisine rağmen iki katkının da güncel olduğu durumlarda hata artmıştı. Bu seride geçici kararlar korunuyor. Değişiklik, geçici düzeltmeden önceki renk yanıtında.

## Yerel kestirim

a = P − X ve b = Q − P. Aynı dönüşüm bir kez daha uygulanırsa yeni artışın b’ye yakın olacağı varsayımını dört biçimde sınadık. Birinci kestirim b’nin kendisi. İkincisi, dönüşüm artışının a doğrultusundaki değişimini J = (b − a) aᵀ / (aᵀa + ε) ile kestiriyor. b’ye eklenen J b terimi ikinci artışın normunun yarısını aşamıyor. Üçüncü yöntem yönü sabit tutup yalnız a doğrultusundaki bağıl değişimi taşıyor. Dördüncü, ortak yön terimi ile iki artışın farkının üçte birini çarpıyor. ε = (2/255)².

[İlk hesap](transportfit.py) yalnız parlaklık üzerinden zorunlu koyu bölge yanıtı koydu. 96 eğitim bölgesinin 8 aramasında da eşzamanlı çözüm bulunamadı. Bu kez ayrı bir üst sınır da var. Kısıtlı doğrusal uzayda N1 küresinin izdüşüm yarıçapıyla X ve N1’in izdüşümlerinin uzaklıklarını toplayıp X’in sabit dik bileşenini kareler toplamına ekledik. En yüksek olası X RMS değeri 13,945931. Kısıt 14,03. Bu sınır yalnız tanımlı uzayın ham çıktısı için geçerlidir.

[İkinci hesap](agreementfit.py) iki artışın yön ve büyüklük uyumunu değişken yaptı. Uyumsuzluk arttıkça yerel kestirimin desteği azalır. Kalan renk cevabı 32 terimle aynı kuvvet kısıtları altında öğrenilir. Tutarlılık 1 − min(1, ‖b−a‖² / (‖a‖² + ‖b‖² + (1/255)²)). Bu değer hem parlaklık hem artış büyüklüğü için yumuşak bir destekle çarpılır. Her iki yanıt da aynı pikselde bağımsız olarak hesaplanır. Komşu RGB değerleri veya V3 çıktısı kullanılmaz.

32 eğitim aramasının 28’i üç tasarım sınırını çıkış sınırları öncesinde ve sonrasında karşıladı. En düşük N3 RMS 3,885683. V3 aynı bölgelerde 3,885202. Eğitimde üstünlük yok. İki katkı da güncelken kalan hatayı, kare değişimini, renk ve ışık kayıplarını ayrı ölçmek için dört aday seçildi.

| Aday | Yerel yanıt | N1 tasarım üst sınırı | Eğitim N1 | Eğitim X | Eğitim Q | Eğitim N3 |
|---|---|---:|---:|---:|---:|---:|
| Drift | b | 7,46 | 7,45491 | 14,03183 | 1,94112 | 3,88568 |
| Traverse | b ve sınırlı J b | 7,46 | 7,45420 | 14,03070 | 1,94003 | 3,93674 |
| Axial | b yönünde artış | 7,46 | 7,45726 | 14,03381 | 1,94274 | 3,89582 |
| Margin | b ve ek N1 payı | 7,36 | 7,35862 | 14,03111 | 1,94012 | 4,05532 |

Bu dört adayın doğrudan son çıkışları 96 bölgede çözücüyle 10⁻¹⁰ kod içinde eşleşti. İlk ayrımda bir stili dışarıda bırakınca parlaklık temelli ilk modelin uygun katsayı bulamaması, dağılıma bağımlı bir uyum riskidir. 288 ayrılmış bölge ve 120 kısmi örtü akışı bu döngüde tekrar kullanılacak bilinen karşı örneklerdir. Bunlardan yeni bağımsız sınav olarak söz edilemez.
