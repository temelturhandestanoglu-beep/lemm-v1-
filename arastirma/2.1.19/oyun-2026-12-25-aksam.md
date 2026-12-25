# 2.1.19 oyun raporu: 25 Aralık 2026 akşamı

**Paket:** `b6de8325`, koşu `51786668369`. **Makine:** RX 9070 XT, 2560×1440, 144 Hz, sürücü 26.12.1. **Kaynak:** Mustafa'nın gönderdiği 17 günlük ve ayar dosyası. Ham günlükler depoya konmadı. Görüntü ya da video gelmedi, bu yüzden görüntü hakkında hüküm yok.

2.1.19'un gerçek kartta ve oyunda ilk çalışması.

## Özet

| | World at War | Call of Duty 2 | Cronos |
|---|---|---|---|
| Saat | 21.07–21.13, üç oturum | 21.14–21.17, iki oturum | 21.19–21.22, bir oturum |
| Çökme, NR hatası, düşen kare | yok | yok | yok |
| NR | Sade 3,00; CC_SILVER_AARDWOLD_OPTIMIZED, Quality | aynı | aynı |
| NR'ye giren kare | 2560×1440 | 2560×1440 | 1705×960 |
| NR, ekran kartı | 11,0–12,3 ms | 2×'te 13,4 ms, 3×'te 12,4 ms | 5,3–5,5 ms; hayalet izi seçeneğiyle **6,6 ms** |
| XeFG 2×, gerçek FPS | 56–67 | 57–64 | denenmedi |
| XeFG 3×, gerçek FPS | 47–48 (sınır 144/3) | 48 (sınır 144/3) | 41,2; hayalet izi seçeneğiyle **39,5** |
| Eski oyunlarda gecikmeyi azalt | **açılmadı** | **açılmadı** | 64 bit oyunda yok |
| OpenFG | denenmedi | denenmedi | denenmedi |

## Hayalet izi seçeneği: karttaki bedeli

Mustafa seçeneği Cronos'ta oyun sırasında açtı (21.21.30) ve 40 saniye oynadı. Aynı oturumun iki yarısı, sahne sabit tutulmadı:

| | Kapalı | Açık |
|---|---|---|
| NR, ekran kartı, yaklaşık 600 karelik ortalamalar | 5,37 / 5,46 / 5,51 ms | 6,56 / 6,56 ms |
| İki gerçek kare arası | 24,3 ms (1.856 kare) | 25,3 ms (1.188 kare) |
| Gerçek FPS | 41,2 | 39,5 |

- **Bedel: +1,1 ms, NR süresinin %20'si.** Artış tam seçeneğin açıldığı anda. Açılışın içinde kaldığı blok da aynı sonucu veriyor: önceki kareler 5,51 ms sayılınca kalan 125 kareye 6,58 ms düşüyor.
- Seçenek kapalıyken süre 24 Aralık'ın test sürümüyle aynı: `5dba0cd`, Cronos, 22 blokta 5,42–5,82 ms. 6,56 bu aralığın dışında.
- **"FPS'i düşürmeyecek" şartı tutmuyor.** Seçenek görüntü sınavında da iki sınırda kalmıştı ([SONUC.md](hayalet/SONUC.md)).
- Masadaki yük hesabı (piksel başına ortalama 3-4,5 ek doku okuması) bu süreyi açıklamıyor. O kadar okuma 1705×960'ta kartın doku hızıyla 0,1 ms'nin altında (hesap). İlk şüpheli dal ayrışması: tek piksel 480 okumaya kadar çıkıyor, aynı gruptaki pikseller onu bekliyor. Kanıtlanmadı.
- **Açıldığı an oyun 1,66 saniye dondu.** `Stage::prepare_fast` hayalet programını yalnız açılışta seçenek açıksa hazırlıyor. Oyun sırasında açılınca sürücü programı ilk karede derliyor. Seçenek ayar dosyasına açık yazıldı; sonraki açılışta programın yükleme sırasında hazırlanması gerekir, günlüğü henüz yok.
- Hayalet izinin gözle azalıp azalmadığı günlükten okunmaz. Mustafa'dan haber bekleniyor.

## World at War ve Call of Duty 2

- 24 Aralık'ın test sürümüyle (`5dba0cd`) karşılaştırma, 2×: World at War o gün de 56–67 FPS; Call of Duty 2 o gün 60–70, bu akşam 57–64. NR'nin kart süresi World at War'da 13,1 → 11,5 ms, Call of Duty 2'de 12,0 → 13,4 ms. Yönler ters ve sahneler farklı, bu yüzden sürümden gelen kazanç ya da kayıp okunmaz.
- **Gecikme seçeneği iki oyunda da kapalı kaldı** (`Game32LateStart = auto`, günlükte "late start" satırı yok). Azaltmak için yazıldığı bekleme ise orada: World at War'da oyun her karede 2×'te 12–14 ms, 3×'te 16–18 ms bitmiş kareyle bekliyor. Call of Duty 2'de 2×'te oyunda 5–6 ms, ayrıca NR kuyruğunda 4,2 ms. Kazanç oyunda ölçülmedi.
- Oturum başındaki 1–1,3 saniyelik boşluklar yükleme ve NR'nin elle kapatılıp açılması.
- Hareket motoru oyun sırasında FidelityFX'ten F5'e alınınca bir kez "no motion vectors, Fast 2 spatial estimate" yazıyor. Kısa ısınma, kalıcı değil.
- SDR siyah geri alma iki oyunda da Otomatik. Koyu lekelerin gidip gitmediğini yalnız Mustafa söyleyebilir.

## Kullandığı ağ

Üç oyunda da `MochizukiOriginalModel=true`, `MochizukiInt4=true`, `MochizukiOptimizedLayers=0`: eski CC_SILVER_AARDWOLD_OPTIMIZED, Quality. Standart ağı kullanmıyor. 1440p girdide kendi günlüklerindeki ağ süresi 9,4–10,5 ms, CC_SMALL_FP8 ise 6,2 ms.

ChatGPT'nin hazırladığı paket eski ayarı Mochizuki'nin tek hızlı ağına eşliyor. O paket kurulunca bir şey seçilmeden ağ değişir, görüntü de değişebilir. İş emrine eklendi.

## Denenmeyenler

Eski oyunlarda gecikmeyi azalt, OpenFG 3×, Black Flag Resynced, Space Marine, BO2.

## Mustafa'nın gözlemi: gecikme seçeneği (26 Aralık 01.28)

"Gecikme seçeneği çok iyi ama XeMFG'de çalışıyor, OpenFG'de o kadar da bir şey fark etmedi." Günlüğü yok; oyun, çarpan ve sürüm yazılmadı. Yukarıdaki "denenmedi" sözü yalnız bu rapordaki oturumlar içindir.
