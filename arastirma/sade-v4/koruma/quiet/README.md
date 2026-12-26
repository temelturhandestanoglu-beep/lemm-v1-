# Durağan desen, geçiş sırası ve çizgi sınaması

CPU üzerinde bağımsız formül deneyi. Hedef, seçilen yapay görüntü işlemini üç kez ardışık uygulamak. Gerçek ağ, GPU, tam V3 güven ve boşluk doldurma mantığı, Look geçmişi, NVIDIA, FPS ve gecikme ölçülmedi. Eski veri kasten ekran hesabına verildi. Bu güven sınaması, kullanıcıdaki hata sıklığını veya fiziksel görünürlüğü göstermez.

## Tekrar

Python 3 ve NumPy. Aday dosyası verilmezse sadece ilk geçiş güncelken dört komşuya geçen olumsuz kontrol çalışır. Ekli negative.json bu deneye ait.

```sh
python -B quiet.py --out tekrar.json
python -B check.py
python -B quiet.py --candidate /yol/aday.py --name run_candidate --out aday.json
```

check.py için isteğe bağlı ilk parametre önceki ucuncu klasörüdür. core hesabı ve dört komşu eklemesi bu klasörün motion/stress.py ile cross.py dosyalarıyla doğrulandı. Deney, sonuç üretmek için bu dosyalara ihtiyaç duymaz. CPU’da her kayıt tek iş parçacıklıdır. Çıktı dosyası değişir, ürün değişmez.

## Zaman hesabı

- 12 sahne × 2 yerel, doğrusal olmayan vekil × 2 başlangıç sırası × 32 adım = 1.536 kare durumu. Tüm sürümler aynı girişleri görür. İlk iki adım ısınma. Kalan 1.440 kare durumu, 1.392 ardışık fark. Her kare 88 × 46, ölçümde 76 × 36 merkez.
- X kaynak görüntü, F seçilen işlemdir. İlk çift F(X) ve F(F(X)) ile başlatılır. Hedef F(F(F(X))). İlk geçiş tazeyse A=F(X), B=kırp(A+diğer ham katkı). İkinci geçiş tazeyse A=kırp(X+diğer ham katkı), B=F(A). Yalnız güncel ham katkı yenilenir. Ekran düzeltmesi iki geçişin geçmişine yazılmaz. Bu yüzden eski A hatası, aynı anda taze olan B'nin ölçümünü de bozabilir.
- Kamera hareketinde önceki iki ham katkı, tam pikselde doğrudan ve kesirli pikselde doğrusal örnekleme ile güncel konumlara taşınır. Hata değişimi aynı konum eşlemesiyle hesaplanır. Kaynak X analitik örneklenir. Oyun hareket vektörü, gerçek ağ veya optik akış kullanılmadı.
- Tek işlev imzası fn(x,a,b,u,slot,other,own,trust,age,mv). Girdi dizileri salt okunur float64. x, a, b, u, other, own → H × W × 3. u yerleşmiş V3 ek katkısı. slot 0 taze A, 1 taze B. other diğer geçişin son ham katkısı, own taze geçişin yenilenmeden önceki ham katkısı. trust, age → H × W. Güven 1 ve yaş göstergesi 0 yerleşmiş alanı ifade eder. mv → H × W × 2, önceki kareye doğru piksel cinsinden kaymadır. Dönüş değeri [0,1] aralığında H × W × 3 RGB. Her işlev ayrı geçmiş tutmadan hesaplanmalı.
- v3 tabanı B+u. cross koşulsuz dört komşu denetimi. candidate dışarıdan verilen yöntem veya sırayla değişen olumsuz kontrol. summary içindeki değerler iki vekilin eşit ağırlıklı sonucudur. results altında her biri ayrıca saklanır.

## Deneyler ve ölçüler

fixed sabit ince çizgi, fixed_grain aynı çizgi üzerinde sabit gürültü, noise kareden kareye değişen ±1 kod gürültü. chroma, parlaklık ağırlıklarının toplamını sabit tutan dönüşümlü renk. seam homojen düz renkte 16 piksel genişliğinde güven şeritleri. confidence aynı şeritlerde periyodik olarak değişen güven ve yaş işareti. Bu iki güven testinde hiçbir mekânsal değişim beklenmez. pan_1 ve pan_sub duraklayıp ters yöne giden tam 1 ve kesirli 0,375 piksel/adım taramalarıdır. old_A ve old_B, 9–16. adımlarda x=32…63 şeridinin ilgili geçmişini okumada 7 piksel kaydırır. Aldatıcı güveni ölçmek için bu kaymalarda güven işareti 1 kalır. reset, 10. adımda bir şeride yeni yüzey getirir. İki ham katkıyı doğru olarak yenileyip yeni yüzey göstergesini altı adımda söndürür. flash 9 ve 10. adımlarda bir alana parlak renk katar.

- rgb üç tam vekil geçişe karşı RGB RMS hatası. temporal, güncel hata ile taşınmış eski hata arasındaki RMS. color_temporal aynı ölçünün R−G ve B−G bileşenleri. Değerler 8 bit kanal kodunda. start_stop, kamera yönünün ve duraklamanın değiştiği anların seçili adımları. jump en büyük mutlak hareketle hizalı değişim.
- phase aynı anın iki farklı başlangıç sırasındaki RGB farkının RMS’si. alternating, kareler arası hatanın dönüşümlü işaretli ortalamasının yarısı üzerinden RMS. Sabit görüntüde tam iki adım döngüsünün genliğini ölçer. Hareketli durumda değişim işareti olarak okunmalıdır.
- edge_X tüm yatay komşuların parlaklık gradyan hata RMS'si. boundary16 ve worst16 yalnız 16’nın katı x konumuna geçişleri ölçer. recovery 11,12,17,18. adımlardaki hedef hatası. u8_changes_pct sabit testlerde 8 bit yuvarlamadan sonra herhangi bir kanalı değişen piksellerin yüzdesi.

## Kontrol sonuçları

V3 eşitlik kontrolü bütün ölçülerde aynı sonucu verdi. Tam piksel taramasında iki geçişin güncel çıktıya doğrudan eşitliği her merkezde ayrıca sınandı. Hatalı bir uygulama olarak güven 0,85'in üzerine çıkınca dört komşuyu açan eşik düz yüzey sınırında 1,103 kod gradyan farkı oluşturdu. V3 ve sürekli dört komşu sıfırdı.

Sabit çizgilerde ilk geçiş tazeyken dört komşu, diğerinde V3 kullanan olumsuz kontrol iki vekil ortalamasında 1,484 kod zamansal hata verdi. Her iki sürekli yöntem de aynı deneyde sıfırdı. Kesirli pan için V3 0,644 ve koşulsuz dört komşu 0,679. Eski B kayması için 3,725 ve 4,087. Bu değerleri gerçek cihazda görülen titreme veya iz oranı saymayın.
