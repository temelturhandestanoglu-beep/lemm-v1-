# Eski oyunlarda gecikme: neyi beklediği ve nasıl azalır

24 Aralık 2026. İstek: "Aynı XeMFG gibi OpenFG'de de eski oyunlarda gecikme düşürücü ne yapabilirsin." Model sonucudur; oyunda ve RX 9070 XT'de denenmedi.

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
