# Stil denetimini saklama hatasıyla birlikte yürütme

**İki CPU denemesi, üç hareket türünde de saklanan renk farkı sınavındaki yeni olay sayısını sıfıra indirdi. Ham renk ve RGB ölçütleri kaldı.** Bunlar eğitim ve geliştirme deneyleri. [Latticewall](LATTICEWALL-SCENE.md) veya ayrılmış görüntü sonuçları bu seçime girmedi. Tam bir V4 adayı veya yayın kararı yok.

## Sabit katsayılarda kayıp

[Üç stilde bulunan tek katsayı vektörü](STYLEPAIR.md) 16 parlaklık terimi ve 6 renk eğimi içeriyor. Önce [bu katsayılar korunarak](sprigcarry.py) üç saklama biçimi denendi.

- Minimum, [Sprig’in](SPRIG.md) erişilebilir renk kodunu elde etmek için gerekli kanalları kod hücresinin güvenli iç kısmına taşır.
- Common, hedef kodları koruyan üç aralıkta mümkünse aynı kesirli konumu seçer. Her kanal için saklanacak tam kod k, kullanılan gerçek değer k+c. Kesir c en fazla 7/16 kod, ayrıca girişin izin verdiği kutunun içinde kalır. Eş kayma mümkünse sürekli renk farkı iki tam kodun farkına eşit olur. Kesişim boşken aynı kodları taşıyan ayrı kesirler gerekir. Her merkezde kutu ve saklanan kodlar denetlenir.
- Local, Minimum taşımasının başlangıç sonucuna göre kanal başına farkını yarım kodla sınırlar. Bu işlem kod hedefinden uzaklaşabilir.

[İlk ölçümde](evidence/sprigcarry.json) Common, üç hareketin saklanan renk olaylarını 313 / 307 / 267’den 0 / 1 / 0’a indirdi. P hareketinde kararlı RGB alt kümesinde bir kodu aşan olaylar 126’dan 449’a çıktı. Üç saklama biçiminin tamamında eğitimde Standard stilinin saklanan N3 hatası V3’ü geçti.

## Taşımayı yeniden eğitme

[İkinci ölçüm](sprigjoint.py) her stil ve her kısıt için en kötü aşamanın karesel hata fazlasını hesaplar. Bir sonraki turda sürekli kısıta bu farkı ekler. Referansın değerleri, üç birleşik sınır ve yedi ölçüm aşaması aynı kalır. Her turda katsayıları 1/8192 ızgarasına getirir. Tüm aşamalarda her stilde N1 ve N3 V3’ten düşük, X ve Q V3’ten yüksek olmalı. Ek olarak birleşik N1 en çok 7,46, X en az 14,03, Q en az 1,94. [Her turun katsayıları ve ihlalleri](evidence/sprigjoint.json) kayıtlıdır.

| Biçim | Tur | Saklanan N1 | X | Q | N3 | Yedi aşama |
|---|---:|---:|---:|---:|---:|---|
| Common | 2 | 7,45637 | 14,03625 | 1,96141 | 3,88294 | Geçti |
| Minimum | 3 | 7,45537 | 14,03400 | 1,96331 | 3,88403 | Geçti |
| Local | 5 | 7,45475 | 14,03182 | 1,96431 | 3,88373 | Geçti |
| 14 terim, taşımasız | 6 | 7,45528 | 14,03167 | 1,95444 | 3,88679 | Kaldı |
| 12 terim, taşımasız | 6 | 7,45856 | 14,03147 | 1,95442 | 3,88692 | Kaldı |

Son iki satır matematik maliyeti için daha az parlaklık terimi kullanıyor. Bu iki alt kümede altı turda çözüm çıkmaması matematiksel olanaksızlık kanıtı değildir. Common’da Q zaten N3’e eşitken renk normu 13.842 merkezde azaldı. Eğitim ortalamasında avantaj küçük ve yalnızca aynı sahnede doğrulandı.

## Aynı adreslerde kalan hatalar

[Ölçücü](sprigscreen.py) · [Her adım ve en kötü adresler](evidence/sprigscreen.json). Her hücre P, Q ve aynı kanalda ters hareket sırasındadır. Ham renk ve son renk sütunlarında V3’ün iki renk farkı sabit. Son RGB sütununda V3’ün üç kanalı da ayrı ayrı sabit. Son RGB olayı yalnız parlaklık olayına eşit değildir. Eşik her seferinde bir kodu aşmak.

| Yöntem | Ham renk | Saklanan renk | Saklanan RGB |
|---|---:|---:|---:|
| İlk tanık | 0 / 1 / 0 | 313 / 307 / 267 | 126 / 181 / 294 |
| Common | 9 / 17 / 18 | 0 / 0 / 0 | 388 / 179 / 258 |
| Minimum | 65 / 491 / 416 | 0 / 0 / 0 | 424 / 179 / 257 |
| Local | 0 / 515 / 430 | 1 / 11 / 8 | 412 / 178 / 251 |
| 14 terim | 0 / 1 / 0 | 248 / 254 / 193 | 27 / 188 / 262 |
| 12 terim | 0 / 1 / 0 | 234 / 280 / 223 | 1 / 188 / 212 |

İlk geçiş hatası ve mutlak parlaklık adımı ayrı kontrol edilmeli. [Bağımsız aralık deneyi](INTEGERLOCK.md) en yakın ortak kaymanın bile kesintili olabildiğini gösteriyor. Sonraki deneyde kod karşılığını seçen ortak parlaklığın eğimini de denetlemek gerekiyor. Oyun karelerinde yeni renk sıçraması bulunmadığı sonucu çıkarılamaz.
