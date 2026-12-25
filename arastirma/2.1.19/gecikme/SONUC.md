# Eski oyunlarda gecikme: neyi beklediği ve nasıl azalır

24 Aralık 2026. İstek: "Aynı XeMFG gibi OpenFG'de de eski oyunlarda gecikme düşürücü ne yapabilirsin." Model sonucudur; oyunda ve RX 9070 XT'de denenmedi.

**Kural 25 Aralık'ta değişti (`798feb7f`).** Aşağıdaki "Kural" ve "Model sonucu" bölümleri ilk hâli anlatır; bugünküsü en alttaki "Canlı kural".

## Sebep

32 bit oyun kareyi köprüye verip hemen devam ediyor, yenisini 1–3 ms'de bitiriyor, sonra bir sonraki Present'te bir önceki karenin cevabını bekliyor. Bekleme fareyi okuduktan **sonra** olduğu için elindeki bitmiş kare o kadar yaşlanıyor.

| 24 Aralık günlükleri | World at War, XeFG 3× | Call of Duty 2, OpenFG 2× |
|---|---:|---:|
| Kare süresi | 16,5 ms | 14,3 ms |
| Oyunun kendi işi | ~2,5 ms | ~1 ms |
| Oyunun beklediği | 13,2–13,4 ms | 13,6 ms |
| Host'un NR'yi beklediği | 10,6–10,8 ms | 9,5–10,4 ms |

Kare üretiminin türüyle ilgisi yok, köprüden geliyor.

## Yollar

| Yol | World at War, gecikme / FPS | Call of Duty 2, gecikme / FPS | Karar |
|---|---|---|---|
| Bugün | 59,5 ms / 59,34 | 48,3 ms / 71,41 | |
| Cevabı hemen topla (`Pipelined=false`) | 43,3 ms / 59,34; kart sıraya koyarsa 56,26 | 34,9 ms / 71,40; kart sıraya koyarsa 64,83 | FPS düşürebilir, elendi |
| Oyunu geç başlat, ilk kural (`8328c6e1`) | 49,4 ms / 59,34 | 39,1 ms / 71,41 | yerine alttaki geçti |
| **Oyunu kartın boşalacağı ana göre başlat** (`27774563`) | **32–37 ms / aynı** | **27–30 ms / aynı** | yazıldı, kapalı gelir |

Model: oyun, köprü, host, NR, kare üretimi; kart oyunun çizimiyle NR'yi paylaşır (yan yana, NR bitince ya da NR'nin dörtte birleri arasında). Tablo "arasında" satırıdır. "NR bitince" durumunda geç başlatmanın kazancı 1–3 ms'ye iner, FPS en çok %0,1 oynar.

**Düzeltme:** İlk model (`sim3.py`) kartın paylaşıldığını saymıyordu ve cevabı hemen toplamak bedava görünüyordu. Mustafa'ya da öyle yazmıştım, 21.54'te düzelttim. 22 Aralık'ta gelen günlüğün örtüşmesiz (2.1.16) bölümünde geri okuma NR çalışırken 3–6 ms (en çok 13,6) bekliyor, yani kart en azından kısmen sıraya koyuyor.

## İlk kural neden değişti

Bir kare **iki kez** bekliyor: bitmiş hâlde oyunda önceki karenin cevabını, sonra host'ta kartın boşalmasını. İlk kural yalnız birinciyi kullanıyordu. Kart oyunun çizimini NR ile paylaşınca boş süre 8 ms'nin altında görünüyor ve hiç başlamıyordu: aynı yüklerde kazanç kart durumuna göre 0–24 ms.

## Kural (`Latency219.h`, `FrameBeat219.h`)

- Host her cevapla kartın o kare için ne zaman boşaldığını ve karenin ne kadar hazır beklediğini söyler (`OptiScalerFrameBeat`; `Ack`'in boş alanı, boyu değişmedi).
- Oyunun sıradaki karesi kartın boşaldığı andan sabit bir süre sonra başlar. Süre ölçümden: son 64 karede en kısa biri dışında hepsinin yettiği en geç başlangıç, eksi pay.
- Pay karenin beşte biri, en az 3, en çok 7 ms. Süre karede en çok 0,1 ms ileri, 0,5 ms geri gider. Kart üç kare boş kalırsa hemen bırakır, sonra 300 kareden başlayıp ikiye katlanan aralarla yeniden dener.
- 12 ms'den kısa karede (83 gerçek FPS üstü) çalışmaz. Yüksek çözünürlüklü zamanlayıcı yoksa hiç tutmaz.

## Model sonucu

| Yük | Bugün | Yeni |
|---|---:|---:|
| World at War, 1440p | 47–56 ms | 32–37 ms |
| Call of Duty 2, 1440p | 40–45 ms | 27–30 ms |
| 4K, 30 FPS, hafif oyun | 102–118 ms | 64–75 ms |
| 4K, 30 FPS, ağır oyun | 92–125 ms | 70–94 ms |
| 4K, 30 FPS, dengesiz kare | 99–118 ms | 67–79 ms |

Aralık, kartın oyunla NR'yi nasıl paylaştığına göredir (altı durum). Sekiz tohumun ortalama kazancı 1440p'de 16,1 ms (en az 11,4), 4K'da 35,6 ms (en az 21,2). FPS en çok %0,12 düşer, p99 en çok 0,24 ms uzar.

**Bedeli:** iki beklemenin gizlediği, paydan (3–7 ms) uzun oyun takılmaları görünür olur; 1440p'de 1.000 karede 1,4 geç kare fazla.

**Kaybettiği durum:** kart, NR bitmeden oyunun hiçbir işini yapmazsa FPS %1,9'a kadar düşer. Mustafa'nın Call of Duty 2 günlüğü bunu dışlıyor: NR çalışırken kare dağıtıcının kendi kopyaları çağrıdan 0,4–0,55 ms sonra bitiyor (en çok 4–7,6 ms).

**Elenenler:** `behind` ile derinleşen tutma, iki aşamalı başlangıç, teslim anına göre koruma, NR'nin bitişi çevresinde yasak bölge (kötü bölgede duruyor), kovalama algısı (hiç tetiklenmedi), 128 ve 256 karelik pencere.

## Sınama

- `tests/latency219.cpp`: dokuz yük × altı kart durumu × üç oturum; FPS, p99 ve en uzun kare sınırlı. Kuralın "cevabı hemen topla" hâli aynı sınavda 36 kez kırmızı.
- `tests/lemmylevni2/dx9_overlap217.py`: gerçek `Present` kodu, sahte saat ve kart. Hiçbir kare karta geç ulaşmıyor; eski host ile de çalışıyor.
- MSVC derlemesi CI'da. Gerçek pencere ve oyun yapılmadı.

## Oyunda bakılacak

`dx9-x86.log` 3.600 karede bir yazar: `late start: held … ms a frame, then waited … ms for the host, ready … ms before the card was free, … of … too late`. Beklenen: FPS aynı, geç kalan kare %1'in altı.

## Canlı kural (`798feb7f`, 25 Aralık)

ChatGPT'nin 2.1.19 incelemesi (11.22) şunu söyledi: tutma, önceki karelerin ölçümünden **tahmin** edilen bir ana göre yapılıyor. Yük birden değişirse ya da bir ölçüm kaybolursa sıradaki kareler geç kalır. Doğru. Köprünün gerçek kodu sahte saatle koşturulup (`dx9_overlap217.py`) eski kuralda üretildi:

| Geçiş | Eski kural: geç kare / en uzunu | Yeni kural |
|---|---:|---:|
| Yükleme biter, kare 33 → 16 ms | 2 / 28 ms | 0 |
| Bir ölçüm kaybolur | 2 / 21 ms | 0 |
| 60 ölçüm kaybolur | 2 / 28 ms | 0 |
| Yük birden ağırlaşır | 3 / 17 ms | 2 / 11 ms |

**Nasıl çalışıyor.** Host, kart bir kareye **başladığı anda** bunu paylaşılan belleğe yazıyor (`dx9wire::Beat`). Oyunun sıradaki karesi o canlı işaretten sabit bir süre sonra başlıyor. Böylece her NR'nin yanına tam bir oyun çizimi düşüyor ve kare üretimi oyunun çiziminin arkasında beklemiyor. İşaret 3 kare gelmezse tutma bırakılıyor.

- **Yer denemesi (`Early`):** ilk tutmadan önce oyun her karede 0,2 ms daha geç bırakılıyor. Cevaptan sonraki okuma dört kez üst üste 1 ms'den fazla uzarsa yer yok demek; 3.600 kare dinleniyor, sonra aralık 20.000'e kadar katlanıyor.
- 11 ms'den kısa karede bırakıyor, 12 ms'nin üstünde yeniden başlıyor. CoD2 83 FPS dolayında açılıp kapanmıyor.

| Yük | Kapalı | Açık |
|---|---:|---:|
| World at War, 1440p | 48,0–57,1 ms | 31,9–42,1 ms |
| Call of Duty 2, 1440p | 41,0–46,4 ms | 27,1–35,9 ms |
| 4K, 30 FPS, hafif oyun | 102,6–120,1 ms | 63,9–76,7 ms |

FPS en kötü −%0,076; ağır oyunlarda 24 oturumun ortalaması −%0,04. Oyunun kendi çizimi 8 ms olduğunda kare aralığının dalgası (art arda erken ve geç) eski kuralda 17 ve 14,8 ms'ydi, şimdi seçenek kapalıyken neyse o.

**Vazgeçilen kazanç:** oyunun kendi işi neredeyse NR kadar uzunsa (14 ms'ye 15 ms) artık tutulmuyor. Orada kazanç vardı ama kareler düzensizleşiyordu.

**Sınama:** `tests/latency219.cpp` yeniden yazıldı: beş ağır çizim yükü, sekiz değişen oturum, dalga sınırı. İki bilerek bozuk hâl kırmızı: cevabı hemen toplamak (48 ihlal), başlangıcı son cevaptan saymak (88). Oyunda ve ekran kartında denenmedi.

**Düzeltmeler.** 11.30'daki mesajda World at War'ın ve CoD2'nin kendi çizimi "1 ms'nin altında" diye kesin yazılmıştı; 0,9 ve 0,6 ms modelin varsayımı. 4K ağır oyundaki takılma "3–4 dakikada bir" değil, 2–4 dakikada bir.

Betikler: `canli/` (`model.h` + `Canli.h` yeni kural, `Eski.h` önceki kural).

## Oyunda ilk söz (26 Aralık 01.28)

Mustafa: XeMFG'de çok iyi, OpenFG'de belirgin fark yok. **Model bunu öngörmüyordu** (Call of Duty 2, OpenFG 2×: 41–46 → 27–36 ms). 24 Aralık'ta OpenFG ile oyun kare başına 13,6 ms bekliyordu, yani azaltılacak pay vardı.

Kod okuması (`08e6440e`): işaret (`Beat219::Tell`) kare üretiminden önce, ikisinde ortak yolda veriliyor; OpenFG'ye özel bir kapı yok. Kare üretiminden sonrası ayrı: OpenFG gerçek kareyi kendi zamanlayıcısıyla gösteriyor ve `ThrottleToGpu` host'u önceki üretim bitene kadar bekletiyor. Sebep bulunmadı. İki olasılık:

1. Tutma OpenFG'de başlamıyor ya da sık bırakılıyor.
2. Tutma çalışıyor, kazanç OpenFG'nin gösterme sırasında geri gidiyor.

Ayıran satırlar `dx9-x86.log`'da: `late start: held/let go` ve 3.600 karede bir `late start: … frames held, … ms a frame`.

## Takılı kalan deneme beklemesi (ChatGPT buldu, 26 Aralık'ta üretildi)

`Latency219.h`, 2.1.19'da duruyor. Yer denemesi (`Early`) sürerken ortalama kare 12 ms'nin altına inerse `Frame` erken dönüyor ve `early` sıfırlanmıyor. Oyun her karede o kadar geç bırakılmaya devam ediyor; kare 12 ms'nin üstüne çıkana, duraklama olana ya da NR kapanana kadar.

Gerçek başlıkla ve basit bir döngüyle (`canli/erken-takilir.cpp`; `Latency219.h` yanına konur):

| Oyunun işi | Kart, önce → sonra | Takılan bekleme | FPS | Olması gereken |
|---|---|---:|---:|---:|
| 2 ms | 14 → 9 ms | 4,5 ms | 111 | 111 |
| 5 ms | 12,5 → 9 ms | 4,5 ms | 105 | 111 |
| 4 ms | 12,5 → 8 ms | 4,5 ms | 118 | 125 |
| 7 ms | 12,5 → 9 ms | yok | 111 | 111 |

Yalnız 83 gerçek FPS'in üstüne, tam yarım saniyelik deneme sırasında çıkılırsa olur. Mustafa'nın günlüklerindeki oyunlar 48–77 gerçek FPS'te. Düzeltme tek satır: tutma yokken de ortalama eşiğin altındaysa denemeyi sıfırla (`Gap()`); aynı döngüde bekleme 0'a iniyor. Ürün koduna konmadı.

