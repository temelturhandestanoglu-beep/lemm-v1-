# Lemmylevni 2.1.15 · Oyun analizi

**18 Aralık 2026 · World at War, Cronos, Call of Duty 2 ve Space Marine · RX 9070 XT, sürücü 26.12.1, 2560×1440, 144 Hz**

Depo sahibinin normal oynayışından gelen günlükler. Kontrollü bir A/B testi değildir: sahneler, süreler ve oyun içi anlar farklıdır. Sayılar ölçülmüş değerlerdir; nedenler yalnız günlüğün gösterdiği kadarıyla yazıldı.

| Oyun | Süre | Ayarlar |
|---|---|---|
| Call of Duty: World at War | 20:52–20:58, ~5 dk 20 sn, 22.200 kaynak kare | DX9 köprüsü, XeFG 2×. NR: CC_SILVER (quality), 2560×1440, 1 geçiş, ACO + Int4. Koruma: zamansal, sahneye göre siyah, parlak renk, hale, dither açık; ton ve renk sadakati ile HUD kapalı. |
| Cronos: The New Dawn | 20:59–21:09, ~9 dk 50 sn, 21.668 NR karesi | DX12, NR süper çözünürlükten önce 1708×960, FSR 4.1.2. XeFG 4×, 21:01'de 3×'e indirildi. |
| Call of Duty 2 | 21:36–21:43, ~6 dk 55 sn, 29.400 kaynak kare | DX9 köprüsü, XeFG 2×, dikey eşitleme kapalı (interval 0). NR: CC_SILVER (quality), 2560×1440, 1 geçiş. NR sürekliliği kapalı. Koruma World at War ile aynı. |

Karşılaştırma için aynı köprü günlüğünde iki eski World at War ve üç eski Call of Duty 2 oturumu var. World at War'da: 2.1.10 (16 Aralık, [2.1.10 raporu](../../arsiv/2.1/2.1.10/oyun-analizi/README.md)) ve sürücü 26.11.2 ile daha eski bir oturum. Kurulum kayıtlarına göre iki oyun da 2.1.10'dan doğrudan 2.1.15'e yükseltildi; 2.1.11–2.1.14 bu oyunlarda çalışmadı. Black Ops II günlüğü yok.

## Call of Duty: World at War

**Kaynak kare hızı 72 sınırının biraz altında; sınırlayan NR'nin GPU süresi**

| Oturum | 600 karelik aralık (oyun, XeFG açık, menü kapalı) | Medyan | En düşük / en yüksek | 71,5 fps ve üstü |
|---|---:|---:|---:|---:|
| 2.1.15 | 34 | 70,55 kare/sn | 52,20 / 72,03 | 6 |
| 2.1.10 | 67 | 69,97 kare/sn | 64,59 / 72,51 | 9 |
| Daha eski (26.11.2) | 12 | 68,96 kare/sn | 68,57 / 69,52 | 0 |

2.1.15'teki 52,20 kare/sn'lik aralık, oyunun başında OptiScaler menüsünün açık kaldığı aralıktır. Farklı sahneler olduğundan sürümler arası fark sürüm etkisi olarak okunmamalıdır.

- NR'nin kare başına GPU süresi (D3D12 sayacı; ağ, kopyalar ve koruma birlikte) ilk dakikada 10,1 ms'den 11,7 ms'ye çıktı ve orada kaldı. Nedeni günlükte yok. Kaynak kare ~14,2 ms olduğundan GPU süresinin ~%82'si NR'ye gidiyor.
- Eski oturumda ağın kendi süresi 1440p quality modelde 10,0–10,1 ms ölçülmüştü. 2.1.15 oturumunda bu satır yok (aşağıda, açık sorular).
- Present yolunda karelerin ~%95'inde işlemci yaklaşık 3,8 ms GPU'yu bekliyor: kare hızını GPU sınırlıyor.
- NR'nin kare başına işlemci kayıt süresi 16–22 µs. 2.1.15'teki koruma görünümü azaltmasının (P1-C) oyunda ölçülebilir bir etkisi yok.

**Kare teslimi temiz**

Başlangıçtan sonraki dokuz 30 saniyelik pencerenin hiçbirinde 50 ms'yi aşan kare yok. XeFG'ye giden karelerde p99 üst sınırı 15,5–16,0 ms, p999 üst sınırı en fazla 17,25 ms.

**Başlangıç takılması sürüyor**

İlk NR karesi işlemcide 119 ms sürdü; ikinci karede 632 ms'lik boşluk oluştu (2.1.10'da ilk model GPU ölçümü 731 ms). Oyunun başında, menüde oluyor. Model önbellekten 1,2 sn'de kuruldu (ACO kayıtları 33/33 isabet); sürücü güncellemesinden sonraki ilk açılışlarda bu süre 15–20 sn.

**Renk ve siyah seviyesi (LemmySDR)**

Her 30 sn'de bir ölçüm: 11 satır, biri yükleme ekranı (tamamen siyah). Değerler 0–255 ölçeğinde, oyun karesine göre farktır.

| Ölçü | Ham NR | Koruma sonrası (ekrana giden) |
|---|---:|---:|
| Siyah taban (en karanlık %0,1), kaynağın siyahı 23–25 olan sahneler | −7 … −11 | −3 … −7 |
| Gölge ortalaması (kaynak ≤ 32, ağırlıklı) | −1,48 | −0,62 |
| Orta tonlar | +0,45 | +0,55 |
| Parlak bölgeler (kaynak ≥ 192, az örnek: 2.204) | −10,6 | −6,4 |
| OKLab renk farkı (ortalama) | 0,0163 | 0,0125 (−%23) |
| Kenar taşması (ortalama) | 1,25 | 1,17 (−%6) |
| Ton açısı (medyan) | 5,0° | 4,6° |

- NR oyun içinde siyahları ezip koyulaştırıyor ve parlakları kısıyor; koruma siyah farkının yaklaşık yarısını geri alıyor.
- Oyunun başındaki parlak menü sahnesinde (tek örnek) tersi oldu: NR en koyu pikselleri 24 kod kaldırdı (13 → 37), çıkışta fark +20.
- 2.1.10'da koruma renk farkını %30,2, kenar taşmasını %7,2 azaltmıştı. Bu oturumda %23 ve %6: renk sadakati 2.1.11–2.1.15 arasında değişmedi (bu sürümlerin hedefi değildi).

## Cronos: The New Dawn

- NR ağı 3,99 ms (p95 4,07); D3D12 sayacıyla kopyalar dahil 4,6–4,8 ms. NR'nin işlemci kaydı ortalama ~0,4 ms.
- 4×'te kaynak kare 27,8 ms (36,0 kare/sn): 144 Hz'de 144/4 sınırı. 3×'te 20,6–35,7 ms (28–48,6 kare/sn), çoğunlukla 41–48. Düşüşlerde oyunun kendi çizim tahmini ~10 ms ve NR GPU süresi 4,7 ms'de kaldı; NR sınırlayan değil.
- Oyun renk biçimini (DXGI 10 ↔ 26) oturum boyunca 29 kez değiştirdi. Her değişimde NR kare tamponlarını yeniden ayırdı (6,0–8,5 ms) ve yaklaşık iki NR kayıt çağrısı 7–12 ms sürdü: başlangıç dışında 61 yavaş çağrı. Oyunun çizim iş parçacığında küçük takılmalar olarak görünebilir.
- Model önbellekten 1,1 sn'de kuruldu (ACO 32/32 isabet). Bellek kullanımı oturum sonunda ~11,7 GB; bellek yetersizliği uyarısı yok.

## Call of Duty 2

**Kaynak kare hızı 72 sınırında**

| Oturum | 600 karelik aralık (oyun, XeFG açık, menü kapalı) | Medyan | En düşük / en yüksek | 71,5 kare/sn ve üstü |
|---|---:|---:|---:|---:|
| 2.1.15 | 40 | 71,99 kare/sn | 49,42 / 72,49 | 38 |
| 2.1.10 | 60 | 71,99 kare/sn | 49,44 / 72,43 | 44 |
| Daha eski (26.11.2) | 158 | 72,00 kare/sn | 49,42 / 72,87 | 136 |

En düşük aralıklar seviye yüklemelerine denk geliyor. Eski oturumda XeFG kapalıyken (21 aralık) kaynak kare hızı 131 kare/sn (medyan).

- NR'nin kare başına GPU süresi (D3D12 sayacı): oyuncunun durduğu, aynı sahnenin beş ölçümde değişmeden kaldığı bölümde 9,95 ms; hareketli oyunda 10,4–11,2 ms. Fark ~1 ms; nedeni günlükte yok.
- GPU süresi 10,5 ms'yi geçtiğinde işlemci GPU'yu beklemeye başlıyor: 15 saniyelik pencerelerde 0'dan 539 bekleyen kareye; durağan bölümde hiç beklemiyor. Kare hızı yine de 72'de kalıyor.
- NR'nin işlemci kayıt süresi 15–17 µs/kare.
- Kare teslimi: seviye yüklemesi (1,19 sn), oyun başı (399 ms, ikinci kare) ve menü kapanışındaki 181 ms dışında 50 ms'yi aşan kare yok. XeFG'ye giden karelerde p99 üst sınırı 14,5–15,75 ms.
- Model önbellekten 1,2 sn'de kuruldu (ACO 33/33).

**Renk ve siyah seviyesi (LemmySDR, 13 oyun içi ölçüm + 1 siyah ekran)**

| Ölçü | Ham NR | Koruma sonrası (ekrana giden) |
|---|---:|---:|
| Gölge ortalaması (kaynak ≤ 32, ağırlıklı) | +1,98 | +1,09 |
| Orta tonlar (ağırlıklı) | −4,82 | −4,88 |
| Parlak bölgeler (az örnek: 4.099) | −15,5 | −10,3 |
| Doygunluk (OKLab C, ortalama) | 0,01019 → 0,00873 (−%14) | 0,00897 (−%12) |
| OKLab renk farkı (ortalama) | 0,0304 | 0,0261 (−%14) |
| Ton açısı (medyan) | 12,1° | 7,0° |
| Kenar taşması | 1,86 | 1,75 |

- World at War'dan farklı bir tablo: NR gölgeleri biraz açıyor, orta tonları koyulaştırıyor, parlakları kısıyor ve rengi soldurup kaydırıyor. Beş ölçümde (aynı sahne) orta tonlar 103 → 92 (−11 kod), doygunluk −%18.
- Renk farkı World at War'ın (0,0163) yaklaşık iki katı.
- Mevcut koruma orta tonlara hiç dokunmuyor (tasarımı gereği yalnız koyu ve parlak bölgelerde çalışıyor); renk farkının yalnız %14'ünü geri alıyor.

## Warhammer 40,000: Space Marine – Master Crafted Edition (18 Aralık 23:16–23:21)

DX12, 2560×1440, SDR (DXGI 28). NR upscaler'sız son görüntüde (`PresentWithoutUpscaler`). Kare üretimi kapalı (`FrameGen.Enabled = false`). Model CC_SILVER_AARDWOLD_OPTIMIZED Quality. Sürücü 26.12.1.

**Neden FPS düşüyor**

DX12'de NR oyunun kendi kuyruğunda, Present'ten hemen önce çalışıyor. Oyunun bir sonraki karesi o bitene kadar GPU'da başlayamıyor, bu yüzden NR'nin süresi kare süresine doğrudan ekleniyor. Present içindeki 8–11 ms'lik işlemci beklemesi GPU'nun dolu olduğunu gösteriyor; darboğaz işlemci değil.

| 15 sn'lik pencere | Kare/sn | Kare süresi | NR GPU (D3D12) | Geri kalan (oyun vb.) |
|---|---:|---:|---:|---:|
| 23:17:44 | 75,8 | 13,2 ms | 6,47 ms | 6,7 ms |
| 23:19:45 (en hızlı) | 93,9 | 10,7 ms | 6,12 ms | 4,5 ms |
| 23:20:45 | 64,9 | 15,4 ms | 6,33 ms | 9,1 ms |
| 23:21:30 | 60,3 | 16,6 ms | 7,17 ms | 9,4 ms |

- Ağın kendisi: 2560×1440'ta 8,97 ms (Vulkan sayacı). Aynı oyunda 22:35'te CC_SMALL_FP8 5,98 ms.
- Frame Reuse açıkken (Bidirectional, split, 2 kare) ağ iki kareye bölünüyor. NR kare başına ~6,0–6,8 ms.
- Oturum içindeki 60–94 kare/sn farkı NR'den değil, sahnenin yükünden geliyor: geri kalan iş 4,5–9,4 ms.
- **Son pencere:** ~23:21:25'te Frame Reuse kapatıldı (açılışta `true`, kaydedilen INI'de `auto` = kapalı). O andan sonraki ~278 karenin her birinde NR ≥ 8 ms. Hesapla kare başına ~9 ms. Bu ayarla aynı sahnede beklenen ~55–65 kare/sn.
- Uzun kareler: Frame Reuse modu değişimi (17:44–17:56, 785 MiB'lık sahne yeniden), foveated ızgara değişimleri (17:59, 18:04, 18:09), F5 hareket motorunun açılışı (21:06, tek kare 1,06 s). Hepsi menü değişikliği sırasında. NR'nin tuşla kapalı tutulduğu iki aralık 1,50 ve 1,39 sn.
- Açılış: sürücü güncellemesi (26.11.2 → 26.12.1) yüzünden 33 pipeline yeniden kuruldu (16,5 s), ilk NR karesi 743 ms.

**Renk (LemmySDR)**

| | Gölge (≤32) | Orta | Doygunluk | Renk farkı (dE) |
|---|---:|---:|---:|---:|
| Frame Reuse açık, 7 ölçüm: NR → ekran | +1,45 → +1,42 | −2,43 → −2,49 | −%21 → −%22 | 0,0330 → 0,0331 |
| Korumalar etkin, 2 ölçüm: NR → ekran | +2,14 → +0,99 | −4,88 → −4,81 | −%27 → −%27 | 0,0312 → 0,0246 |

- Frame Reuse çıktıyı geciktirebildiği için hale ve adaptif siyah korumaları atlanıyor (menü: "Skipped when Frame Reuse can delay the output"). Frame Reuse açıkken ekrana giden görüntü ham NR ile aynı.
- NR burada da gölgeleri açıyor, orta tonları koyulaştırıyor ve rengi soldurıyor (Call of Duty 2'ye benzer).

## 2.1.15 ölçüm düzeltmeleri gerçek kartta

- **Vulkan zaman sorguları (Cronos):** 21.668 iş, 21.668 zamanlanan kayıt, 21.664 çift bir kez sayıldı; geç, geçersiz, çalışmamış ve eşleşmeyen 0. Kalan 4, oturum bitmeden okunmamış son kayıtlar. 2.1.14'ün yeniden sayma hatası bu oturumda oluşmazdı; düzeltme sayıyı değiştirmedi, doğruluğunu güvenceye aldı.
- **D3D12 örnekleri:** World at War ve Cronos'ta başlangıç dışındaki her pencerede GPU örneği sayısı kare sayısına eşit. GPU hiçbir zaman iki kare geride kalmadı; 2.1.15 raporundaki "günlükte GPU örneği kalmaz" riski oluşmadı.

## Açık sorular

1. World at War'da ve Call of Duty 2'de DX9 köprüsü oyun kapanınca temiz kapanmıyor (günlüklerde çıkış satırı yok). Bu yüzden Mochizuki oturum sonu ve 2.1.15'in yeni GPU sayaç satırı bu oyunlarda hiç yazılmıyor. Sayaç özetinin belirli aralıklarla yazılması gerekir.
2. World at War'daki 11,7 ms'nin ağ, kopyalar ve koruma arasında nasıl bölündüğü bilinmiyor.
3. World at War'daki 10,1 → 11,7 ms artışının ve Call of Duty 2'deki durağan/hareketli ~1 ms farkın nedeni (sahne, saat hızı, koruma) bilinmiyor.
4. Black Ops II 2.x serisinde gerçek oyunda hiç denenmedi.

<details>
<summary>Ölçüm kapsamı</summary>

World at War · OptiScaler.log 1–345 (LemmySDR 287–345, LemmyFrame213 291–343, Perf212 282–344). DX9 köprüsü · 37–160 (üç oturum). DX9 x86 · 1–27. Mochizuki · 112–176. Kurulum kaydı · 18 Aralık 20:52 yükseltmesi.
Cronos · OptiScaler.log 1–1168. Mochizuki · 341–442 (GPU sayaçları 441). AMD köprüsü · 252–254.
Call of Duty 2 · OptiScaler.log 1–366 (LemmySDR 278–356). DX9 köprüsü · 1–372 (dört oturum). Mochizuki · 124–156. Kurulum kaydı · 18 Aralık 21:35 yükseltmesi.
Space Marine · OptiScaler.log 1–329 (Perf212 229–325, LemmySDR 250–326). Mochizuki · 116–246 (ağ süreleri 175–176, 206–207, 236–237). INI · [DlssNr] ve [FrameGen].
Kare hızı, köprü günlüğündeki 600 karelik ardışık satırlardan; renk, `arastirma/renk/pasif/review.py` ve aynı satırların ağırlıklı toplamından hesaplandı. Ham günlükler kullanıcı yolları içerdiği için depoya konmadı.

</details>
