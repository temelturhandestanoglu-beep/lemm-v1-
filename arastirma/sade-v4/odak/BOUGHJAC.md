# İki kanal birer kod oynarken renk nasıl iki kod değişiyor?

**P adımındaki tüm yeni renk olayları son yuvarlamada ortaya çıktı.** V3'ün iki renk farkını da sabit tuttuğu aynı 162.196 örnekte, Hazel ve Holly için 441, Aspen ve Rowan için 460 olay var. Hiçbirinde tek bir RGB kanalı bir koddan fazla oynamadı. Örneğin R bir kod artarken G bir kod azalırsa R−G iki kod artar. Olayları yalnız kanal tepesinden aramak bunları kaçırır.

[Deney](boughjac.py) · [Doğrulama](test_boughjac.py) · [Sayım ve en kötü örnekler](evidence/boughjac.json) · [Tam güven ve kısmi güven](evidence/boughprobe.json)

## Hatanın oluştuğu aşama

CPU 3,00, tam güven, sıfır değişim işareti, orta piksel. X sabit. P veya Q'nun tek bir kanalı bir kod arttı veya azaldı. Ters harekette aynı kanalda iki girişe ters yönde birer kod uygulandı. Her hareket türü 32.768 merkezde altı yönü kapsıyor. V3'ün saklama sonrasında R−G ve B−G değerlerinin ikisini de sabit tuttuğu yönler bir kez seçildi. Sonraki dört ölçüm bu aynı adreslerde bir kodu aşan en büyük renk farkını sayıyor. Son sütun RGB8 olaylarından hiçbir kanalın bir kodu aşmadığı altküme.

| Giriş | Model | Sabit | Ham | RGB sınırı | FP16 | RGB8 | İki zıt adım |
|---|---|---:|---:|---:|---:|---:|---:|
| P | Kısa | 162.196 | 0 | 0 | 0 | 441 | 441 |
| P | Geniş | 162.196 | 0 | 0 | 0 | 460 | 460 |
| Q | Kısa | 2.424 | 0 | 1 | 873 | 186 | 64 |
| Q | Geniş | 2.424 | 0 | 1 | 861 | 249 | 104 |
| Ters | Kısa | 2.695 | 0 | 0 | 17 | 228 | 113 |
| Ters | Geniş | 2.695 | 0 | 0 | 584 | 293 | 105 |

Aşamalar birbirinin altkümesi olmak zorunda değil. Örneğin Q'da FP16 bir kodun çok az üstünde bir fark oluşturabiliyor ve RGB8 bunu tekrar bir koda indirebiliyor. Kısa, Hazel ve Holly'nin ortak hesabı. Geniş, Aspen ve Rowan'ın ortak hesabı. Geçersiz geçmişteki işlem burada yok.

## Ortak tamsayı kayması için kesin koşul

Bu ikinci deney, RGB sınırı ve FP16 uygulanmadan önceki varsayımsal bir tamsayı çıkışını inceler. [Sprig](SPRIG.md) gibi her kanalda c = yuvarla(Q+f(P−X)) seçildi. Eşit uzaklıkta yüksek tamsayı alınır. Kodun çeyrek katı girişler ve 1/8192 eğimlerle c hesabının içi 1/32768 kodun tam katı. Y, ortak parlaklık eklenmiş sürekli çıkış olsun. h = ortalama(Y−c), t = yuvarla(h). Çıktı c+t, her kanalda aynı t değerini kullanır.

Bu üç harekette c vektörünün en çok bir bileşeni d ∈ {−1,0,1} değişebilir. Dolayısıyla ortak t ne olursa olsun iki renk farkındaki değişim bir kodu aşamaz. t değişimini k ile gösterelim. Her RGB kanalında bir kod sınırının tam karşılığı hem |k| ≤ 1 hem |k+d| ≤ 1 olmasıdır. h'deki değişim u olsun. **Her başlangıç kesri için** bu iki koşulun karşılığı |u| ≤ 1 ve |u+d| ≤ 1. Kanıt için yuvarlamanın tamsayı ötelemesiyle değişmediğini kullanmak yeterli. Sabit u için k, u'nun taban veya tavan değerlerindendir. u tamsayı değilse ikisi de farklı başlangıçlarda elde edilir. İzin verilen tamsayı aralığının iki ucuna bu değerleri koymak belirtilen iki sınırı verir. Örneğin d = 1 için −1 ≤ u ≤ 0. Belirli bir örnekte koşul bozulsa bile k o anda sıfır kalabilir.

## Renk olayını kaldırmanın bedeli

Bu kez V3'te üç kanalın da sabit kaldığı daha küçük küme kullanıldı. Bir kodu aşan RGB adımları sayıldı. Mevcut, gerçek FP16 → RGB8 sonucudur. Ortak, yukarıdaki sınırsız varsayımdır. Giden ve gelen sütunları yalnızca birinde görülen adımlardır.

| Giriş | Model | Sabit | Mevcut | Ortak | Giden | Gelen | Ortak tepe |
|---|---|---:|---:|---:|---:|---:|---:|
| P | Kısa | 162.170 | 0 | 36 | 0 | 36 | 2 |
| P | Geniş | 162.170 | 0 | 35 | 0 | 35 | 2 |
| Q | Kısa | 2.302 | 227 | 170 | 197 | 140 | 2 |
| Q | Geniş | 2.302 | 211 | 223 | 177 | 189 | 2 |
| Ters | Kısa | 2.424 | 220 | 213 | 179 | 172 | 2 |
| Ters | Geniş | 2.424 | 325 | 489 | 195 | 359 | 3 |

Geniş modelde P'nin 35 yeni olayının tamamında d ve u aynı işarette. Q'nun kısa modelinde 57 olaylık net düşüşe rağmen önceden temiz 140 yer bozuluyor. Ortak tamsayı hesabını doğrudan kullanma hipotezi elendi. Sonraki hesapta parlaklık eğimi ve renk adımı aynı anda sınanmalı. Kutu ve saklamanın korunması ayrıca zorunlu.
