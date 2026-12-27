# 19. seri ön deneyi · İki renk farkıyla birlikte yuvarlama

**Yeni sıçramaları önleyemedi.** [İnce çizgilerde](CELLLINES.md) Jasper’ın sıcak ve soğuk çizgi karşılaştırmasında 74 olaydan 8’i kaldı. Önceden temiz 8 konum da bozuldu. Sayının 16’ya inmesi kayıpsızlık anlamına gelmiyor. Bu işlemci tanısı [18. serinin](LOCK.md) adaylarını veya ölçümlerini değiştirmiyor.

## Hedef ve çözüm

[Önceki yöntem](QUANTGUARD.md) her kanala ayrı güven payı verdi. Aynı miktarda aydınlanan iki kanal farklı anlarda bir sonraki koda geçebiliyor. Şimdi [renk izdüşümünün](PROJECTION.md) sürekli sonucu y için iki tamsayı hedefi d = yuvarla(255 × (R−G, B−G)) olarak alıyoruz. Tam yarım durumunda üst kod seçilir. Her kanalın yasal uçlarını Q ile aynı kutuda tutup FP16 ardından RGB8’e yuvarlıyoruz. Tüm ara kodlar erişilebilir. Uzunluğu bir koddaki FP16 aralığı 255/2048’den büyük değil.

1. [Çözücü](cell.py) önce iki kod farkının d’den toplam kare sapmasını, eşitlikte 255y’ye RGB kare uzaklığını, tekrar eşitlikte yeşil kodunu en aza indirir. Tam özdeşlikte y = Q önceliklidir ve değer olduğu gibi korunur.
2. Yeşil g için kırmızı ve mavi en iyi g+d değerini kendi aralıklarına kırparak bulunur. Birinci amaç, g’nin iki ötelenmiş aralığa kare uzaklıkları toplamıdır. Aralıklar kesişirse kesişimde ortak kaymanın en iyi olduğu yer (255Σy−Σd)/3. Ayrı iseler aradaki boşluğun ortası. İki durumda da yeşil sınırına kırpılır. Alt ve üst tamsayıları karşılaştırmak yeterlidir.
3. Hedef kod k zaten elde ediliyorsa y tutulur. Diğer durumda 255y, k ± 7/16 arasına ve ardından asıl kutuya kırpılır. En yakına yuvarlamada [0,1] aralığında FP16 hatası en çok 255/4096 kod. Toplam 2047/4096 < 1/2. Son kırpma sınırı aşıyorsa monotonluk ve k’nın erişilebilirliği sınırda aynı kodu garanti eder.
4. Bu güvence yalnız belirtilen yuvarlama içindir. Sıfıra doğru FP16 dönüşümünde 128,5625 kodun çıktısı 128,49609375 olur ve 129 yerine 128 saklanır. Gerçek sürücüde dönüşüm ve FP32 adayın süreksizliklerdeki davranışı doğrulanmadı. [Testler](test_cell.py) 600 küçük kutuda tam arama ve 0 ile 1 arasındaki tüm negatif olmayan binary16 değerleri çevresinde taşıma içerir.

## Etki ve hata

[Yeniden hesaplama](cellcheck.py) yalnız 96 eğitim bölgesinde, faz 0’da tam güvenle çalıştı. Başlangıç sürekli ve depolanmış skorlar [katsayı kaydının](evidence/lockfit.json) üç stilindeki değerlerle 10⁻¹⁰ kod içinde eşleşti. [Tam kayıtta](evidence/cellcheck.json) FP16 öncesi ve sonrası da ayrıdır. Aşağıdaki RMS’ler üç stilin birleşik FP16 → RGB8 sonuçlarıdır.

| Merkez | Yuvarlama | N1 | X | Q | N3 |
|---|---|---:|---:|---:|---:|
| Flint | Ayrı | 7,37874 | 14,04223 | 1,96285 | 4,03390 |
| Flint | Birlikte | 7,38144 | 14,04467 | 1,96347 | 4,03233 |
| Jasper | Ayrı | 7,37805 | 14,06320 | 1,99324 | 4,14964 |
| Jasper | Birlikte | 7,37627 | 14,05989 | 1,99468 | 4,14988 |

İki yöntemde de ilk 7,46 bütçesi korundu. Seçilmiş daha sıkı 7,38 bütçesi Flint’te birleşik, Jasper’da orantılı stil denetiminde sırasıyla 0,001441 ve 0,001473 kod kaçtı. Eğitim değiştirilmedi. Kanalların birlikte taşınması 1.119.744 merkezden Flint’te 357.394 ve Jasper’da 367.250 merkezde en az bir kodu değiştirdi. İstenen iki renk farkına tam ulaşılmayan merkez sayıları 10 ve 57. Sürekli değer en fazla 0,94929 ve 0,89914 kod oynadı.

## Bir kodluk bozulma

Sabit bankanın 32.768 merkezinde altı farklı yön, %50 güven. Her hücre iki fazı sırayla verir. V3’te iki renk farkı sabitken bir kodu aşan olaylar adrese göre karşılaştırıldı. P’de 162.196, Q’da 2.424, ters yönde 2.695 sabit örnek vardır. X değişmiyor. Birleşik saklama sonrasında her iki merkezde de P için sıfır korundu. Aşağıdaki sayılar oynanış sıklığı değildir.

| Merkez | Değişim | Önce | Giden | Kalan | Yeni | Sonra |
|---|---|---:|---:|---:|---:|---:|
| Flint | Q | 376 / 424 | 311 / 364 | 65 / 60 | 190 / 195 | 255 / 255 |
| Flint | Ters | 381 / 456 | 321 / 402 | 60 / 54 | 203 / 209 | 263 / 263 |
| Jasper | Q | 233 / 282 | 203 / 253 | 30 / 29 | 56 / 57 | 86 / 86 |
| Jasper | Ters | 221 / 301 | 189 / 275 | 32 / 26 | 64 / 70 | 96 / 96 |

P sabit renk yönüne sahip. Q hareket ettiğinde renk hedefi de değişiyor. Birlikte yuvarlama tek girişteki en iyi kodu seçiyor, ardışık iki giriş arasındaki değişime üst sınır koymuyor. Sonraki modelde [Q’ya göre tepkiyi](COLOURFLOOR.md) sürekli düzeyde sınamak gerekiyor. Bu aşamada shader, hız ölçümü veya yeni bir ürün adayı yok.
