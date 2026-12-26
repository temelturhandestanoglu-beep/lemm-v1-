# Tek geçiş 1,00 · Yerel renk sınaması

**Sekiz adayın tamamı elendi.** Her aday yalnız bir pikselin verilerini kullanıyor. En iyi bütün kare sonucuna göre tek başına seçim yapılsaydı bazı yüz ve kenar hataları gözden kaçacaktı.

| Standart model | Karşılaştırma | Tüm karede gerileme | Yüz bölgesinde gerileme | Kenarda gerileme | Renk farkında gerileme |
|---|---:|---:|---:|---:|---:|
| Small 1080p | 8 | 3 | 4 | 6 | 6 |
| Silver 1080p | 8 | 4 | 2 | 3 | 6 |
| Small 1440p | 8 | 7 | 3 | 7 | 6 |
| Silver 1440p | 8 | 5 | 5 | 6 | 6 |

Her sayı, RGB8’e yuvarlama sonrasında aynı modelin standart Mochi çıktısına göre NVIDIA’ya daha uzak kalan aday sayısı. Bunlar yüzde veya görünür kusur sayısı değil. Bazı gerilemeler bir kodun milyonda birinden küçük. Karar için büyük ve yönü değişen örneklere de bakıldı.

- Kanalı belirgin ölçüde karartan değişikliğin bir kodunu geri almak (`channel-`) Silver 1440p’de RGB RMS hatasını 1,01594’ten 1,01467’ye indirdi. Yüz alanındaki hatayı 2,11239’dan 2,12145’e çıkardı. 3.600 karodan 111’i kötüleşti. Silver 1080p’de toplam hata bu kez arttı.
- Altı renk kuralının 24 karşılaştırmasının tamamında yeşile göre kanal farkı büyüdü. Ardından RGB kanallarına eşit miktarda müdahale eden iki keşif deneyi yapıldı. `shared+` Silver 1080p’de RGB RMS’yi 1,34448’den 1,31210’a indirdi. Kenar hatası 0,85080’den 0,86613’e çıktı. Silver 1440p’de hem toplam hem yüz hem kenar hatası arttı.
- `shared-` 1440p’de iki ailenin yüz alanını iyileştirdi, ancak ikisinde de kare geneli ve kenarlar kötüleşti.

## Kural ve kapsam

A standart tek geçişli Mochi çıktısı, X ortak kaynak, D = A − X. Her satırın artı ve eksi yönleri ayrı adaydır. Seçilen yöndeki değişim eşiğe yaklaştıkça düzeltme doğrusal olarak sıfırdan bir koda çıkar. Değerler 0–255 aralığında kalır.

| Ad | Ölçü | RGB8 eşiği | Geçiş genişliği |
|---|---|---:|---:|
| channel | D, her kanal ayrı | 32 | 16 |
| relative | Kırmızı ve mavide D’nin yeşile göre farkı | 12 | 8 |
| extreme | Kırmızı ve mavide A’nın yeşile göre farkı | 64 | 32 |
| shared | D’nin yeşil kanalı, düzeltme üç kanalda aynı | 16 | 8 |

Yön işareti s için düzeltme −s × clamp(0,5 + (s × ölçü − eşik + 0,5) / genişlik, 0, 1). Son kural, en dar kanal payını ortak sınır olarak kullanır. Yüz algılama, doku ekleme, komşu okuma veya geçmiş kullanımı yok. X ve A zaten aynı kod uzayında eldeyse çıkarma, sabit katsayıyla çarpıp toplama ve son toplama işlemleri yeterli olabilir. Gerçek komut sayısı, özgün girdi ve çıktının aynı anda kayıtçıda oluşu ve GPU maliyeti ölçülmedi.

Öğrenilen parametre yok. İlk altı eşik ölçüm öncesinde sabitlendi. İki ortak kural ilk sonuçlar görüldükten sonra eklendi. 1080p geliştirme, 1440p aktarım incelemesi. İki boyut aynı sahneye ait ve önceki deneylerde kullanıldı. Bağımsız sahne sınavı sayılmaz.

## Yeniden ölçüm

```sh
python -B local.py "$REF"
```

[Önceki sınama](../projection/README.md) ile aynı on PNG ve aynı `REF` dizini. Betik yan dizindeki `projection.py` ile dosya kimliklerini doğrular, kanal sınırlarını ve bütün eşik geçişlerini denetler. [Sonuçlar](results.json) içinde `float` 8 bit kaynak üstünde ondalıklı düzeltme, `rgb8` tam koda yuvarlanan düzeltmedir. `face` yüz dikdörtgeninin RGB RMS hatası, `edge` parlaklık hatasının komşu geçişlerindeki RMS, `chroma` kırmızı−yeşil ve mavi−yeşil hatalarının ortalama mutlak değeridir. `changed` değişen piksel sayısı. Yüz dikdörtgeni ölçüm içindir ve kurallara girdi olmaz. Bu deneyde gerçek çalışma yüzeyleri, OPTIMIZED, hareket, FPS ve gecikme ölçülmedi.
