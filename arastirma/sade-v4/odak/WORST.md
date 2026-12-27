# Settle’ın V3’e göre en büyük yerel gerilemeleri

**Settle kamera deneyinin puanlanan 42.480 karesinin hepsinde RGB kare hatasını düşürdü. Buna rağmen ani duruşta V3’ün renginin sabit kaldığı bir pikselde 20 kodluk sıçrama üretti.** Yaprak geçişinde benzer bir olay 19 koda ulaştı. Daha düşük ortalama hata bu gerilemeleri gidermiyor. Settle geçiş koşullarını karşılamıyor.

Her satırda **aynı kare ve aynı konumda** Settle ölçüsünden V3 ölçüsünü çıkardık ve en büyük farkı seçtik. Eşitlikte taramada ilk karşılaşılan örnek gösteriliyor. Kare, x ve y sıfırdan başlıyor. Bölge konumu 5 × 5 pencerenin sol üst köşesi. Tüm değerler 8 bit kod biriminde. Piksel hatası her yöntem için üç mutlak kanal hatasının en büyüğü. Farkları yuvarlamadan önce hesapladık. Negatif artış, o ölçüde en kötü farkta bile Settle’ın daha düşük hata verdiğini gösteriyor.

## Kamera hareketi

[32 akışta](evidence/longrun_recovery.json) üretilen 43.200 kareyi yeniden oynattık. [İlk deneyin](LONG.md) kenar, ısınma ve sahne kesmesi kurallarıyla her yarıda RGB için 21.240 kare, zaman için 21.208 geçiş kaldı. Koşul sırası boyut, kare/sn, vekil ağ, başlangıç fazı ve olay. İlk 12 saniye doğru, ikinci 12 saniye kusurlu hareket vektörleriyle çalışıyor.

| Ölçü | Koşul | Kare | x, y | V3 | Settle | Artış |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| doğru · piksel | `48x27/90/fine/0/contrast` | 825 | 36, 10 | 4,4084 | 14,4205 | 10,0121 |
| doğru · RGB kare | `80x45/60/fine/0/shadow` | 331 | — | 1,5580 | 1,3126 | -0,2455 |
| doğru · RGB bölge | `48x27/60/fine/1/contrast` | 501 | 10, 10 | 0,8482 | 3,0175 | 2,1693 |
| doğru · zaman kare | `48x27/45/fine/0/stop` | 479 | — | 1,8773 | 4,9265 | 3,0492 |
| doğru · zaman bölge | `80x45/30/wide/1/flash` | 188 | 44, 23 | 2,3034 | 6,4273 | 4,1239 |
| doğru · yeni renk adımı | `80x45/90/fine/1/stop` | 956 | 50, 38 | 0,0000 | 14,0000 | 14,0000 |
| kusurlu · piksel | `80x45/90/fine/0/contrast` | 1894 | 48, 23 | 1,9849 | 16,4427 | 14,4578 |
| kusurlu · RGB kare | `80x45/60/fine/1/shadow` | 1052 | — | 1,5862 | 1,3313 | -0,2549 |
| kusurlu · RGB bölge | `80x45/30/fine/0/contrast` | 654 | 43, 14 | 1,1144 | 4,4634 | 3,3491 |
| kusurlu · zaman kare | `48x27/90/fine/1/cut` | 1748 | — | 2,4403 | 5,1389 | 2,6986 |
| kusurlu · zaman bölge | `80x45/30/fine/1/stop` | 679 | 65, 34 | 0,5847 | 4,8380 | 4,2533 |
| kusurlu · yeni renk adımı | `80x45/90/fine/1/stop` | 2036 | 8, 31 | 0,0000 | 20,0000 | 20,0000 |

RGB hatası, aynı kareye üç kez uygulanan vekil ağın çıktısına göre ölçülüyor. Zaman hatası, önceki karenin RGB hatasını gerçek hareketle taşıdıktan sonra güncel hatadan çıkarınca kalan fark. Kare ölçüsü bütün iç alanda RMS, bölge ölçüsü pencere içindeki üç işaretli kanal ortalamasının RMS değeridir. Bu ölçülerde ham çıktı kullanılıyor. Yalnız yeni renk adımında FP16 → RGB8 sonrası kamera ve giriş pikseli sabitken R−G ile B−G değişimlerinin mutlak büyüklüklerine bakıyoruz. V3’te ikisi de sıfır ve Settle’da en az biri bir koddan büyük olmalı.

Kusurlu vektörlerle en büyük bölgesel zaman farkı 30 kare/sn hızda 679. karede (22,633 s) ani duruşta görüldü. En büyük tam kare zaman farkı ise 90 kare/sn hızda 1748. karede (19,422 s), kesmeden **iki kare sonra** geldi. [Akış ortalamaları ve olay sayıları](RECOVERY-LONG.md) aynı kaydın tamamını kapsıyor.

## Aynı duvarın tekrar açılması

[192 açılmada](evidence/returning.json) nesneli ve boş akışın FP16 → RGB8 çıktıları arasındaki farkı kullandık. Koşul sırası kare/sn, örtülme sırası, duvar, vekil ağ, faz ve yön. S kısa, L uzun örtülme. Yaş 1, ölçülen pikselin ilk açık karesi. Kare sütunu akışın başından sayılıyor.

| Ölçü | Koşul | Kare | x, y | V3 | Settle | Artış |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| yaş 1 piksel | `30/SLS/low/wide/0/east` | 11 | 40, 17 | 1,0000 | 2,0000 | 1,0000 |
| yaş 2 piksel | `30/SLS/waves/wide/0/east` | 12 | 34, 15 | 0,0000 | 2,0000 | 2,0000 |
| yaş 3 piksel | `30/SLS/low/wide/0/east` | 13 | 34, 18 | 0,0000 | 1,0000 | 1,0000 |
| yeni adım | `30/SLS/waves/wide/0/east` | 13 | 34, 15 | 0,0000 | 2,0000 | 2,0000 |
| yeni alan | `30/SLS/waves/wide/1/south` | 35 | 41, 14 | 2,0000 | 3,0000 | 1,0000 |

İlk üç yaşta V3 en fazla iki kod verirken Settle’ın iki kodu aştığı dört yeni alan olayı var. Yeni adımda ardışık iki yaş arasında işaretli hata V3’ün üç kanalında sabitken Settle’da en az bir kanalda bir kodu aşıyor. Bu 210 olayın en büyüğü iki kod. [Açılma ortalamaları](RETURNING.md) ikinci ve üçüncü yaşta sırasıyla 84 ve 130 koşulda geriledi.

## Yaprak ve ince tel

[64 koşulda](evidence/foliage_recovery.json) nesneli ve boş akışın FP16 → RGB8 farkını kullandık. Koşul sırası nesne, kare/sn, zemin, vekil ağ ve faz. Yakın alan nesneye iki piksel mesafedeki açık merkezleri, duruş ise bu merkezlerin nesne durduktan sonraki bekleme süresini kapsıyor. Hiç örtülmeyenler akış boyunca açık kalan pikseller. Açılanlar önceki karede örtülüydü.

| Ölçü | Koşul | Kare | x, y | V3 | Settle | Artış |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| yakın | `leaves/45/bark/fine/1` | 9 | 16, 11 | 4,0000 | 19,0000 | 15,0000 |
| hiç örtülmeyen | `leaves/30/bark/fine/0` | 8 | 34, 5 | 8,0000 | 19,0000 | 11,0000 |
| açılan | `hair/90/bark/fine/1` | 15 | 18, 26 | 1,0000 | 14,0000 | 13,0000 |
| duruş | `leaves/30/bark/fine/1` | 10 | 52, 13 | 19,0000 | 28,0000 | 9,0000 |
| renk adımı | `leaves/45/bark/fine/1` | 9 | 15, 13 | 4,0000 | 29,0000 | 25,0000 |
| yeni renk adımı | `leaves/30/bark/fine/0` | 8 | 22, 16 | 0,0000 | 19,0000 | 19,0000 |

Renk adımı iki karede de açık kalan merkezlerde işaretli hatanın R−G ve B−G bileşenlerindeki en büyük mutlak değişim. En büyük artış 25 kod. V3’teki adımın sıfır ve Settle’daki adımın bir koddan büyük olduğu 6.020 olayı ayrıca taradık. Bu alt kümede en büyük artış 19 kod. İki olay farklı karelerde ve farklı piksellerde oluştu.

## Doğrulama

`odak` dizininde çalıştırın. Denenen ortam Python 3.12.14, NumPy 2.3.5 ve g++ 14.2.0. İki işçiyle tarama yaklaşık dört dakika sürdü.

```sh
python3 -B worst.py --jobs 2
```

[Betik](worst.py) üç kaydın ve bağımlılıklarının SHA-256 özetlerini denetler. Kamera ve açılma puanlarını kayıtlarla birebir karşılaştırır. Kamerada ayrıca her puanlanan karenin 5 × 5 tepesini iki yöntem için NumPy ile denetler. Yaprak ve telde V3 ile Settle’ın ham ve yuvarlanmış bölge ve adım sonuçlarını yeniden hesaplar. Kayan noktalı ortalamalarda ve RMS’de deneyin mevcut `1e-10` sayısal toleransı kullanılır. Sayılar, tepeler ve konumlar birebir eşleşmelidir. Son adımda üç tabloyu bu dosyayla karşılaştırır. `--show` yalnız son karşılaştırmayı atlar.

V3 yalnızca karşılaştırma için kullanıldı. Hiçbir deneyin puan eşiği değiştirilmedi. Bu tarama mevcut sentetik CPU deneylerini inceliyor. Gerçek oyun görüntüsü veya GPU süresi ölçülmedi.
