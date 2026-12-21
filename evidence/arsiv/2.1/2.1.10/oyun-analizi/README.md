# Lemmylevni 2.1.10 · Oyun analizi

**RX 9070 XT · 2560 × 1440 · 16 Aralık 2026** · [Kaynak `637b9f0`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/637b9f0336e16de3ee396d0020b5d48096d554e8)

[Etkileşimli HTML raporunu indir](https://github.com/temelturhandestanoglu-beep/lemm-v1-/raw/refs/heads/ana/evidence/arsiv/2.1/2.1.10/oyun-analizi/Lemmylevni-2.1.10-Oyun-Analizi.html). Grafikleri incelemek için dosyayı kaydedip tarayıcıda açın. Oyun, ölçüm ve örnek seçerek verileri çevrimdışı inceleyebilirsiniz.

Cronos’ta uzun 4× bölümünde taban hız 36 FPS civarında kaldı. Black Flag’te üç kısa sapma ve yoğun günlük yazımı dikkat çekiyor. World at War’da en belirgin maliyet, ilk model hazırlığı.

| Oyun | Kayıt süresi | Öne çıkan ölçüm |
|---|---:|---|
| Cronos The New Dawn | 41 dk 45 sn | 87.922 NR karesi, ortalama ağ süresi 4,00 ms |
| Assassin’s Creed Black Flag Resynced | 4 dk 14 sn | 4× açık ve menü kapalıyken 2.880 aralığın üçü 50 ms üzerinde |
| Call of Duty World at War | En az 11 dk 17 sn | XeFG 2× açıkken 76 örnekte 76 başarılı sunum |

**Ölçüm kapsamı**  ·  XeFG, 2× üstünde ek zamanlayıcı çağrılarının aralığını raporluyor. Bu sayaç yalnızca ek çağrıları izler. Bir rapordaki en yüksek aralık, ekrandaki donma süresi veya giriş gecikmesi olarak yorumlanamaz. “Taban FPS” alanı yakın zamandaki gerçek kare sürelerinden hesaplanır. Tablolarda süre, her oyunun ilk OptiScaler kaydından itibaren saat, dakika ve saniye olarak gösterilir.

## Cronos The New Dawn · AMD 26.11.2

**4× boyunca taban hız tutarlı**

FSR 4.1.2 ★ otomatik seçildi. 1705×960 görüntü alanı için Mochizuki 1708×960 ağını kullandı. Çıkış 2560×1440. Silver Optimized ağının ilk hazırlığı 1,1 saniye sürdü.

483 adet 4× raporunda taban hız 35,8–36,2 FPS aralığında. İlk beş başlangıç ve geçiş raporunu ayırınca 478 pencere kalıyor. Bunların 477’sinde en uzun ek zamanlayıcı aralığı 50 ms’yi aşmadı.

Modelin son 120 örneğinde medyan 4,02 ms, 95. yüzdelik 5,66 ms. Bu süreler sadece ağın GPU maliyetini kapsıyor. Son XeFG sayacı 174.419 çağrıda sıfır ret gösteriyor.

36 × 4 ≈ 144 FPS. Çarpana dayalı teorik değer. Monitörün gösterdiği kareler ayrıca ölçülmedi.

| Geçen süre | Olay |
|---|---|
| 00:00:49 | Yükseltme öncesi parlak kenar filtresi 1705×960’da çıktı üretti. |
| 00:01:05 | Görüntü biçimi değiştikten kısa süre sonra XeFG kapandı ve yaklaşık 4,23 saniye sonra yeniden açıldı. Nedeni belirsiz. |
| 00:01:48 | NR kapalı görüldü. Kapanıştaki 87.922 karelik sayaç, NR’nin sonrasında yeniden çalıştığını destekliyor. |
| 00:02:18 | Rapor penceresinin en uzun zamanlayıcı aralığı 175,91 ms. |
| 00:41:12 | Menü açıkken 4× → 2× → 3×. Oturum normal şekilde sonlandı. |

> Bellek uyarısı hangi oturuma ait? Bellek yetersizliği kaydı daha eski bir oturuma ait. İncelenen 2.1.10 oturumunda aynı uyarı yok. Süreklilik koruması seçiliydi. Geçiş sırasında devreye girip girmediği bilinmiyor.

<details>
<summary>Ölçüm kapsamı ve günlük satırları</summary>

OptiScaler · 1, 698, 722, 749, 804, 819–875, 889, 895, 1375–1409, 1446–1468. Mochizuki · 239–275. AMD köprüsü · 141–193. Kurulum mevcut profili korudu. İlk saniyelerdeki FSR önayar uyarısını sürücü sağlayıcısının başarılı seçimi izledi.

</details>

## Assassin’s Creed Black Flag Resynced · AMD 26.12.1

**Kaynak etiketleri günlük boyutunun %97,49’unu oluşturuyor**

63.311 günlük satırının 60.912’si kaynak etiketlerine ait. 7.614 kare kimliğinin her birinde sekiz Streamline tanı satırı oluştu. 60.912 satır toplam 12.441.276 bayt tuttu. Zaman damgası, kare numarası ve bellek adresleri ayıklandığında yedi farklı metin kalıyor.

Tanı kodu aynı kaynakların her karede bağlanıp bırakılmasını yeni bir değişiklik sayıyor. Yalnızca tekrarlanan tanı satırları seyrekleştirilebilir. Kaynak teslimi aynı kalmalı. Bu yazma yükünün kare süresine etkisi ölçülmedi.

1.207 kare sayacı uyarısının 1.162’si ilk etkinleştirmeden önce, 45’i menü açıkken XeFG’nin geçici olarak kapalı olduğu aralıklarda. Son sayaçta 10.818 zamanlama çağrısı ve sıfır ret var.

| XeFG | Rapor | Taban medyanı |
|---|---:|---:|
| 3× | 5 | 34,4 FPS |
| 4× | 22 | 36,0 FPS |
| 5× | 5 | 28,8 FPS |

4× ve 5× için teorik çıkış yaklaşık 144 FPS. Bu kayıtlarda 4×, 5× ile karşılaştırıldığında daha yüksek taban hız sağladı. Tüm raporlar dahil. Menü kullanımı, çarpan ve sahne değiştiğinden karşılaştırma kontrollü bir performans testi sayılmaz.

| Geçen süre | Olay |
|---|---|
| 00:00:20 | Parlak kenar filtresi 2128×1200 çözünürlükte, FSR 4.1.2 ★ yükseltmesinden önce çalıştı. |
| 00:02:04 | NR kapalı olarak kaydedildi. Ne kadar sürdüğü bilinmiyor. |
| 00:02:22 | İki ardışık derinlik etiketi arasındaki süre 112,27 ms’ye çıktı. Aynı pencerede XeFG 102,68 ms raporladı. |
| 00:03:08 | Silver Optimized → Silver geçişi tamamlandı. Eski ağ bu sırada çalışmaya devam etti. NR sayacı 6.779 kareye ulaştı. |

> Tek olayı iki kez saymamak gerekiyor. Menü kapalı ve 4× etkinken ölçülen 2.880 ardışık etiket aralığında medyan 28,05 ms. 50 ms’yi aşan üç aralık 54,67, 71,14 ve 112,27 ms sürdü. 112,27 ile 102,68 ms aynı olayı yansıtabilir. Bu iki süre toplanmamalı. Etiketlerin zaman damgası, karelerin ekrana varış anını göstermez.

### Aynı ağın iki farklı hazırlık süresi

2128×1200 Silver Optimized ağı için aynı dosyadaki önceki hazırlık 20,3 saniye, seçilen oturumdaki hazırlık 0,9 saniye sürdü. Pipeline hazırlığı 17,24 saniyeden 0,06 saniyeye indi. İki kaydın koşulları eşitlenmedi. Hızlanmanın ne kadarının önbellekten geldiğini bu iki ölçümle ayıramıyoruz.

<details>
<summary>Ölçüm kapsamı ve günlük satırları</summary>

OptiScaler · 1, 495, 749, 759, 902, 1091, 1872–1879, 5404, 28204, 33231, 62538, 63296–63311. Mochizuki · 31–50 önceki hazırlık, 55–161 seçilen bölüm. AMD köprüsü · bekleme ve ısınma kayıtları. Kurulum yeni profil oluşturdu. Süreklilik koruması kapalıydı. Etiket aralığı hesabı, art arda iki kayıt arasında menü, etkinlik veya çarpan değişen çiftleri dışlar.

</details>

## Call of Duty World at War · AMD 26.12.1

**DX9 köprüsü 46.200 kareye ulaştı**

32 bit oyun, paylaşımlı bellek üzerinden 64 bit köprüye 2560×1440 görüntü gönderdi. XeFG 2× açıldıktan sonraki 76 örneğin tümünde kare üretimi açıktı ve Present başarılıydı. 1.200 ve 46.200 numaralı kareler arasındaki 648,68 saniyede 69,37 kaynak kare/sn ölçüldü.

İlk model kurulumu 17,4 saniye sürdü. Grafik işlem hatlarının hazırlanması 14,24 saniyeydi. Hazırlık tamamlanmadan köprü 600. kareyi sundu. İlk model GPU ölçümü 731,35 ms sürdü. Devamındaki ortalama GPU süresi bu kayıtta yok.

| Ölçüt | Ham NR | Koruma sonrası |
|---|---:|---:|
| Renk farkı | 0,02276 | 0,01589 |
| Kenar taşması | 2,221 | 2,060 |

22 SDR ölçümünde özgün kareye göre ortalama renk farkı %30,2 azaldı. Kenar örneği bulunan 21 ölçümde ortalama taşma %7,2 azaldı.

Renk için 811.008, kenar için 51.386 örnek ağırlık olarak kullanıldı. İlk siyah örnek çıkarıldığında renk farkındaki azalma %28,4. Sonuçlar etkin filtrelerin toplam etkisini gösterir. Cronos’taki kaskın nasıl göründüğü bu veriden çıkarılamaz.

<details>
<summary>Ölçüm kapsamı ve günlük satırları</summary>

OptiScaler · 1, 218–226, 253–256, 264–279 ve 22 LemmySDR kaydı. DX9 x86 · 10–18. DX9 host · 37–118. Mochizuki · 112–143. Önceki 26.11.2 sürücülü bölüm hariç tutuldu. Son kayıt 11 dakika 17 saniye sonra sona eriyor. Normal kapanış veya çökme sonucu çıkarılamaz.

</details>

## Sonuç ve öneriler

Cronos ve Black Flag’te yükseltme öncesi parlak kenar filtresinin çalıştığı doğrulandı. Bu filtre, eski oyunlardaki SDR renk ve HUD korumasından ayrı çalışıyor. Görsel etkisini değerlendirmek için aynı sahnenin karşılaştırmalı görüntüsü gerekir.

- Black Flag’te yalnızca tekrarlanan tanı satırlarını seyrekleştirmek ve etkisini aynı sahnede ölçmek.
- NR’yi kapatan yolu, ilk geri dönüşü ve atlanan kare sayısını kaydetmek. Mevcut kod her atlama nedenini yalnızca ilk kez görüldüğünde kaydediyor. Bu yüzden NR’nin kendiliğinden kapanıp kapanmadığı, kaç kez durduğu ve ne kadar süreyle kapalı kaldığı bilinmiyor.
- Mochizuki ağının ilk hazırlığını oyunun shader derlemesinden ayrı ölçmek.

Bu kayıtlar gecikme, VSync veya kuyruk ayarlarını değiştirmek için yeterli gerekçe sunmuyor. Giriş gecikmesi, ekranda gösterilen kare hızı ve nesnelerin çevresindeki parlak çizgiler doğrudan ölçülmedi.

## Kaynaklar

10 günlük dosyası ve 2 kurulum kaydı · Üç OptiScaler günlüğünde 2.1.10 ve 637b9f0 kimliği doğrulandı. Grafiklerde süreler ilgili oyunun ilk OptiScaler kaydından başlar. Ham günlükler ve yerel saatler rapora dahil edilmedi.

[NR atlama kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/637b9f0336e16de3ee396d0020b5d48096d554e8/OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp#L1859-L1865) · [Kenar filtresi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/637b9f0336e16de3ee396d0020b5d48096d554e8/OptiScaler/dlssnr/amd/AmdBridge.cpp#L1142-L1155) · [Etiket kayıtları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/637b9f0336e16de3ee396d0020b5d48096d554e8/OptiScaler/hooks/Streamline_Hooks.cpp#L504-L555) · [Zamanlayıcı sayaçları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/637b9f0336e16de3ee396d0020b5d48096d554e8/OptiScaler/proxies/XeFGPacing.h#L399-L459) · [Ağ süresi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/637b9f0336e16de3ee396d0020b5d48096d554e8/OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp#L3212-L3246)
