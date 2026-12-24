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
| **Oyunu geç başlat** (`Latency219.h`) | **49,4 ms / 59,34** | **39,1 ms / 71,41** | yazıldı, kapalı gelir |

Model: oyun, köprü, host, NR, kare üretimi; kart oyunun çizimiyle NR'yi paylaşır (yan yana, NR bitince ya da NR'nin dörtte birleri arasında). Tablo "arasında" satırıdır. "NR bitince" durumunda geç başlatmanın kazancı 1–3 ms'ye iner, FPS en çok %0,1 oynar.

**Düzeltme:** İlk model (`sim3.py`) kartın paylaşıldığını saymıyordu ve cevabı hemen toplamak bedava görünüyordu. Mustafa'ya da öyle yazmıştım, 21.54'te düzelttim. 22 Aralık'ta gelen günlüğün örtüşmesiz (2.1.16) bölümünde geri okuma NR çalışırken 3–6 ms (en çok 13,6) bekliyor, yani kart en azından kısmen sıraya koyuyor.

## Kural

- Boş süre = cevap için beklenen + tutulan. Son 64 karede, en kısa üçü dışında hepsinde bulunan boş sürenin 2 ms eksiği kadar tutulur.
- 8 ms'den az boş süre varsa hiç başlamaz. Kare başına en çok 0,05 ms uzar.
- Geç kalan karede (0,3 ms'den az beklediyse) hemen dörtte bir kısalır.
- Kart yetişemezse (kopya 1–3,5 ms'den fazla gecikirse) kısalır, o uzunluğu 1.200 kare denemez.
- Yüksek çözünürlüklü zamanlayıcı yoksa (Windows 10 1803 öncesi) hiç tutmaz.

## Sınama

- `tests/latency219.cpp`: dokuz yük × üç kart durumu. FPS %0,4'ten, p99 0,15 ms'den, en uzun kare 1 ms'den fazla kötüleşirse kırmızı. Cevabı hemen toplama aynı sınavda kırmızı.
- `tests/lemmylevni2/dx9_overlap217.py`: gerçek `Present` kodu, sahte saat ve sürücü. 4.000 karenin her biri seçenek açıkken de aynı anda veriliyor, girdi en az 10 ms daha genç okunuyor.
- Üç vekil (`d3d9`, `dxgi`, `opengl32`) mingw başlıklarıyla derlendi. MSVC derlemesi ve gerçek pencere yapılmadı.

## Oyunda bakılacak

`dx9-x86.log` 3.600 karede bir yazar: `late start: held … ms a frame, then waited … ms for the host, handing over … ms, … of … late`. Beklenen: tutma 7–10 ms, geç kalan kare %1'in altı, FPS aynı.
