# 3,00 · Zıt yönlerdeki temasların ayrılması

Sonraki eleme yalnız işlemcide yapılır. Doğrudan komşuların her birinde kendi fazındaki katkı değişimine bakılır. Bir komşunun rengini merkezle ortalamak yerine merkezle aynı yönde ve benzer ölçekte değişip değişmediği hesaplanır. İki yatay veya iki dikey komşunun birden destek vermesi, tek tarafta bir çizginin dokunmasına göre daha güçlü kanıt sayılır.

Aynı durağan Bridge hesabı üzerinde dört karşılaştırma. Settle ve Bridge kontrollerini yeniden hesapla. Tek bir eksen yeterliyse AxisPair, ikisi de gerekliyse CrossPair. Tek taraflı çok güçlü değişimlerin merkezden büyük olmasıyla yerel bir çizginin etkisini ayırmayı ayrıca dene. Bu kez ölçülen dört artışın yayılımı merkezle kıyaslanır. Bu kuralda geniş değişimde merkezde yerel doku farklıysa katkı kaybı yaşanabilir. Son varsayımda yerleşik Arc hesabı ile bir eksen doğrulaması birlikte sınanır. Sabit ya da değişen V3 çıktısı hiçbir hesaba giremez.

İlk eleme için bilinen 192 renk ve 48 çapraz açılma koşulu kullanılacak. Bu ek CPU taramasında derlenmiş çekirdek ve fiziksel hız kanıtı yok. Tam görüntünün etkisini koruyup aynı anda yeni renk adımını ve iz hatasını engelleyemeyen önermeler elenir.

## Sonuç

**Dört aday da elendi.** İki eksende birden destek arayan CrossPair, çizgide en az yeni renk adımını üretti. Yine de 24 renk ve 52 boş yüzey adımı kaldı. Aynı adayda açılma sonrası tepe hatası 48 koşulun 15'inde V3'ü aştı. LocalPair açılmada dört adayın en düşük ortalama iz hatasını verdi, ancak çizgide 254 ve 286 yeni adım üretti.

[Uygulamada](pairmodel.py) AxisPair ve CrossPair, Settle'ın geçmiş düzeltmesini komşu desteğiyle ağırlıklandırıyor. LocalPair dört komşudaki değişimin en büyük karesel uzunluğunu merkezdekiyle kıyaslıyor. ArcPair aynı eksen desteğini Arc tabanına ekliyor. Komşu renkleri doğrudan çıktıya eklenmiyor.

### Çizgi

[Normal akışta](evidence/lines_pairs.json) sayılar **renk / boş** sırasındadır. Eş parlaklıkta iki çizginin farkı için 18.432 geçiş, her birinin çizgisiz yüzeyden farkı için toplam 36.864 geçiş ölçüldü. V3'te R−G ve B−G sabitken adayın bu iki eksenden birinde bir kodu aşması yeni adım sayıldı. RMS sütunu adımların kareli ortalama kökünün V3'ü aştığı koşul sayısını veriyor.

| FP16 → RGB8 | Yeni adım | Yeni adımın tepesi | RMS gerilemesi / 192 |
| --- | ---: | ---: | ---: |
| V3 | 0 / 0 | — | 0 / 0 |
| Shield | 196 / 260 | 7 / 5 | 0 / 0 |
| Bridge | 24 / 52 | 2 / 2 | 82 / 84 |
| Settle | 394 / 502 | 11 / 8 | 164 / 172 |
| AxisPair | 218 / 286 | 11 / 8 | 130 / 128 |
| CrossPair | 24 / 52 | 2 / 2 | 82 / 84 |
| LocalPair | 254 / 286 | 9 / 8 | 140 / 160 |
| ArcPair | 214 / 254 | 12 / 8 | 18 / 28 |

CrossPair'ın ham hesapta yeni adımı yoktu. RGB8'deki 24 / 52 adımın tümünde ham V3 hareket ediyordu. ArcPair, Shield'a göre 110 / 164 adımı giderirken başka yerlerde 128 / 158 adım ekledi. Yalıtılmış 192 koşulda bütün yöntemlerde renk adımları sıfırdı. Dokuz çevre düzeninde dört adayın da merkez RGB değeri korundu. Bu iki bulgu hem ham hem yuvarlanmış ölçümde geçerli.

### Açılma

[48 koşulun](evidence/blind_pairs.json) her biri eşit ağırlık taşıyor. İz, açılma sonrası ilk üç karede çevresi de açılmış piksellerin mutlak RGB hatasıdır. Değişim, bu hatanın işaretli değerleri arasındaki mutlak kare farkıdır. İkisi de kanal başına ortalama kodla verildi. Tepe sütunu en büyük kanal hatasının V3'ü geçtiği koşulları sayıyor. Yeni alan, V3'te en fazla iki kodluk hatanın adayda iki kodu geçtiği piksel ve kare çiftlerinin sayısıdır.

| FP16 → RGB8 | İz | Değişim | Tepe gerilemesi / 48 | Yeni alan / 87.744 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 0,90058 | 2,48075 | 0 | 0 |
| Shield | 0,42038 | 1,09282 | 1 | 217 |
| Bridge | 0,94947 | 2,62556 | 21 | 1.979 |
| Settle | 0,40740 | 1,09604 | 0 | 39 |
| AxisPair | 0,53683 | 1,48789 | 12 | 516 |
| CrossPair | 0,62591 | 1,83039 | 15 | 860 |
| LocalPair | 0,44352 | 1,23412 | 6 | 149 |
| ArcPair | 0,61281 | 1,63836 | 6 | 609 |

Dört adayın da iz ve değişim ortalamaları her koşulda V3'ün altında kaldı. En büyük tepe gerilemesi dört adayda da `stripes/wide/1/30` koşulunda görüldü. V3 ve Settle 10 kodda kalırken AxisPair, CrossPair ve LocalPair 16, ArcPair 14 koda çıktı. Ham ölçümde de sırasıyla 18, 20, 7 ve 7 koşulda tepe geriledi. Açılmada dört adayın da `new_step` toplamı sıfırdır. Bu ölçü açılan yüzeydeki RGB hata değişimini sınar. Çizgideki renk adımını ayrı değerlendirdik.

## Çapraz denetim

Odak dizininde Python 3 ve NumPy ile [salt okunur denetimi](paircheck.py) çalıştırın.

```sh
python3 -B paircheck.py
```

Kaynakların kayıtlı SHA-256 değerleri doğrulandı. V3 ve Shield iki önceki aileyle, Bridge [Echo çizgi](evidence/lines_echo.json) ve [açılma](evidence/blind_echo.json) kayıtlarıyla, Settle [Recovery çizgi](evidence/lines_recovery.json) ve [açılma](evidence/blind_recovery.json) kayıtlarıyla karşılaştırıldı. Her önceki aile için 5.058 çizgi ve çevre değeri ile 7.852 açılma değeri birebir eşleşti. Bu sayılar ortak sayaçları ve özetleri de içeriyor.

- Açılmanın 48 koşulunda ham ve yuvarlanmış ölçülerin her biri karşılaştırıldı. V3 ve Shield ayrıca [sabit kontrol kaydıyla](evidence/blind-controls.json) sınandı. Üç duvarın ve tüm deneyin özetleri yeniden hesaplandı.
- Çizgi kayıtları yalnız özet içerdiği için çizgiler işlemcide yeniden üretildi. 192 normal ve 192 yalıtılmış koşulda ve 9 çevre düzeninde V3 ile Shield için Eksen denetimleri geçti. Bridge ve Settle çıktıları her hesapta özgün uygulamalarla birebir eşleşti. İki akış, 12 bölge ve 9 çevre özeti sekiz yöntemin tamamında tekrarlandı.

Yalnız dosyaları ve açılma özetlerini denetlemek için `--records-only` kullanılabilir. Sonuçlar bilinen CPU koşullarıyla sınırlı. Bu tarama yeni bir bağımsız veri kümesi veya donanım hız ölçümü sunmuyor.
