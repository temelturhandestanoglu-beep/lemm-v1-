# Lemmylevni 2.1.9 · Dört oyunda NR ve kare üretimi

**Radeon RX 9070 XT · Sürücü 26.11.2 · 2560 × 1440** · [Kaynak `9c35e67`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.1.9)

[Etkileşimli HTML raporunu indir](https://github.com/temelturhandestanoglu-beep/lemm-v1-/raw/refs/heads/ana/evidence/2.1.9/oyun-analizi/Lemmylevni-2.1.9-Oyun-Analizi.html). Grafikleri ve 83 renk örneğini incelemek için dosyayı kaydedip tarayıcıda açın.

Mochizuki dört oyunda da görüntü işledi. Kısa süreli NR kayıpları en açık biçimde Black Flag’teki ayar geçişlerinde görüldü. Cronos’ta bellek bütçesi yetersiz kalınca mevcut model çalışmayı sürdürdü.

## Hangi katman ne zaman durdu?

NR oyunun çizdiği görüntüyü bir modelle işler. FG gerçek karelerin arasına yeni kareler ekler. SR oyunun çizdiği görüntüyü çıkış çözünürlüğüne yükseltir. Birinin durması diğerlerinin de durduğunu göstermez.

- **4 oyun** · NR çalıştı. Üçünde XeFG etkinleşti.
- **333 / 333** · 32 bit köprüde kaydedilen başarılı sunum örneği
- **77 / 83** · 8 bit ölçümlerde özgün görüntüye yaklaşan örnek

| Oyun | Kayıt | Sonuç |
|---|---|---|
| Call of Duty 2 | 32 bit · D3D9 · Ana kayıt 29 dk 59 sn | XeFG 2× tekrar açıldıktan sonra 84.600 kaynak kare boyunca ortalama 72,00 kare/sn. FG kapalıyken NR örnekleri sürüyor. |
| Assassin’s Creed IV Black Flag | 32 bit · DXGI köprüsü · Ana kayıt 17 dk 15 sn | Üç Foveation değişiminde NR en az birer kareyi atladı. Yeniden çalışır duruma dönüş 0,915–1,005 sn. Pencere geçişleri ayrıca kaydedilmiş. |
| Cronos The New Dawn | 64 bit · D3D12 · Ana kayıt 19 dk 39 sn | 27 renk biçimi geçişi tek ağla karşılandı. Yeni ağ kullanılabilir bellek bütçesini aştı. XeFG’de dört hareket vektörü hatası var. |
| EXODUS Demo | 64 bit · D3D12 · Ana kayıt 42 dk 49 sn | FSR 4.1.2 ve NR çalıştı. Giriş yüksekliği değişince ilk başarılı NR kaydı 2,38 sn sonra geldi. XeFG etkinleşmesi görünmüyor. |

Zaman çizelgesinin başlangıcı her oyunda ana OptiScaler kaydının ilk saniyesidir. İlk satırın saniye altındaki kısmı hesaba katılmadı. Köprü kaydı ana günlükten biraz daha uzun sürebilir. Süreler ilk ve son OptiScaler satırları arasındaki zaman farkıdır. Toplam 1 saat 49 dakika 43 saniyeye menüler, pencere geçişleri ve sessiz aralıklar dahildir. Ekrana ulaşan kare hızı, tek tek kare süreleri ve girişten ekrana gecikme ölçülmedi.

## Call of Duty 2

32 bit oyun karesini 64 bit köprüye aktardı. 2560 × 1440 görüntü üstünde NR ve optik akıştan üretilen hareket verisiyle XeFG çalıştı. Düşük gecikme yolu olarak XeLL seçildi. İlk açılışta Silver kalite ağı 11,9 saniyede hazırlanırken eski ağ kare işledi. İkinci açılışta aynı ağ 0,9 saniyede hazırdı.

### XeFG 2× açıkken son 19 dakika 35 saniye

- **72,00** · Ortalama kaynak kare/sn
- **70,03–72,87** · 600 karelik aralıklarda hız
- **142 / 142** · FG açık kaydedilen örnekler

**Etkileşimli rapordaki grafik** · İkinci açılışın köprü sayacı. Her nokta iki örnek arasındaki 600 kaynak karenin ortalaması. Durumu farklı iki uç arasındaki aralık çizilmedi. İlk bölümde 00:02:54–00:03:06 aralığı 49,42 kare/sn’ye indi. Bu aralığın iki ucunda da FG açıktı. Kısa takılmalar bu ölçekte gizlenebilir.

00:05:01,939 anında XeFG kapandı. 45 ms sonra Frame Reuse mod 0 kaydı geldi. Bu modun etkinleşmesi için köprüde FG’nin kapalı olması gerekiyor. Sıralama bu koşulla uyumlu. Hangi işlemin FG’yi kapattığı kayıtlı değil.

00:05:03–00:10:17 arasında 53 köprü örneğinde FG kapalıydı. 31.200 kaynak kare üzerinden hız 99,30 kare/sn oldu. Aynı dönemde 11 ayrı NR renk ölçümü var. Menü, kare yeniden kullanımı ve sahne koşulları değiştiği için bu sayıdan FG maliyeti çıkarılamaz.

> 00:10:21,347 anında XeFG geri döndü. 00:10:25,077 ile 00:30:00,009 arasında sayaç 52.800’den 137.400’e çıktı. 84.600 ÷ 1.174,932 = 72,004 kaynak kare/sn. Her gerçek kareye bir ara kare eklenip tamamı gösterilebilirse sonuç yaklaşık 144 kare/sn olur. Ekran teslimi kaydedilmedi.

<details>
<summary>XeFG’nin kapanıp açıldığı 3 aralık</summary>

Başlangıç ve ayar geçişleri dahil. Geçiş anları saniyeye kırpıldı. Süreler tam zaman damgalarından hesaplandı. Son sütun yeniden açılış satırıdır.

| Kapanış | Açılış | Süre | Satır |
|---|---|---|---|
| 00:00:01 | 00:00:01 | 0,066 sn | 267 |
| 00:02:00 | 00:02:00 | 0,071 sn | 313 |
| 00:05:01 | 00:10:21 | 319,408 sn | 525 |

</details>

<details>
<summary>Kaynak ve kapsam</summary>

OptiScaler satır 225–270, 308–313, 379–525 · dx9-host satır 41–42, 56–108 ve 109–250 · mochizuki_nr satır 52, 64–92 · dx9-x86.

</details>

## Assassin’s Creed IV Black Flag

Burada incelenen oyun, Assassin’s Creed IV Black Flag’in 32 bit sürümüdür. İkinci açılışta XeFG sırasıyla 4× → 3× → 2× → 4× → 2× kullanıldı. Oyun çıkışı 2560 × 1440 kaldı. Foveation, ekran merkezine daha fazla işlem payı bırakmak için NR ağının çalıştığı iç görüntüyü değiştirdi.

### NR’nin kısa süreyle atlandığı üç geçiş

| Başlangıç | Yeni NR çalışma boyutu | Yeniden kurulumdan çalışmaya |
|---|---|---|
| 00:01:39,447 | 2240 × 1344 | 0,915 sn |
| 00:01:44,463 | 1984 × 1216 | 1,005 sn |
| 00:02:54,970 | 2560 × 1440 | 0,942 sn |

Yeni ızgarada geçmiş sıfırlanıyor. Ağ henüz hazır değilse o kare için NR sonucu gelmiyor ve köprü güncel oyun görüntüsünü kullanıyor. Üç geçişin her birinde en az bir kare NR’siz geçmiş. Kaç karenin etkilendiği ve oyuncunun ne kadarını fark ettiği bilinmiyor.

Değişim öncesindeki ağların ortalama GPU süreleri aynı sırayla 13,81 → 7,91 → 6,50 ms. Bu değerler sırasıyla 2560 × 1440, 2240 × 1344 ve 1984 × 1216 için. İç görüntü küçüldükçe ölçülen süre de düştü. Sahne ve diğer seçenekler sabit tutulmadığı için net FPS kazancı hesaplanamaz.

> Boyut sabit kaldığında geçiş kesintisiz gerçekleşebildi. İki Black Flag açılışında altı, CoD2’de bir kez yeni ağ hazırlanırken eski ağın çalışmaya devam ettiği açıkça kaydedilmiş. Foveation geçişinde bu devamlılık yok.

### Üç ayrı olay

- 00:04:49,987–00:04:56,649 aralığında XeFG 6,662 saniye kapalı. 14.400’üncü köprü karesinde de FG kapalı görünüyor. Kapanma nedeni kaydedilmemiş.
- 00:06:34–00:12:45 arasında pencere moduna geçiş ve kenarlıksız tam ekrana dönüş kaydı var. Hız hesabına bu 371 saniye dahil edilmedi. Dönüşten sonra 00:12:47–00:14:29 arasında, 5.400 karede hız 53,31 kaynak kare/sn. İkinci pencere geçişinden sonra 00:14:46–00:17:16 arasında 7.200 karede 48,18.
- 00:15:09–00:15:15 arasında iki kısa HUD denemesinde 136 ve 93 etiket kaydı var. Her kapatmada 62.980.096 bayt serbest bırakıldı. Bu, arayüzü koruma yolunun çalıştığını gösterir. Yazının netliği ve hayalet izleri için görüntü karşılaştırması yok.

<details>
<summary>XeFG’nin kapanıp açıldığı 12 aralık</summary>

Başlangıç ve ayar geçişleri dahil. Geçiş anları saniyeye kırpıldı. Süreler tam zaman damgalarından hesaplandı. Son sütun yeniden açılış satırıdır.

| Kapanış | Açılış | Süre | Satır |
|---|---|---|---|
| 00:00:00 | 00:00:01 | 0,201 sn | 254 |
| 00:00:08 | 00:00:08 | 0,177 sn | 272 |
| 00:00:08 | 00:00:08 | 0,200 sn | 280 |
| 00:00:57 | 00:00:57 | 0,179 sn | 322 |
| 00:00:57 | 00:00:57 | 0,187 sn | 335 |
| 00:01:15 | 00:01:15 | 0,057 sn | 349 |
| 00:01:29 | 00:01:29 | 0,163 sn | 365 |
| 00:03:25 | 00:03:26 | 0,220 sn | 433 |
| 00:03:26 | 00:03:26 | 0,231 sn | 446 |
| 00:03:58 | 00:03:58 | 0,234 sn | 469 |
| 00:03:58 | 00:03:58 | 0,239 sn | 482 |
| 00:04:49 | 00:04:56 | 6,662 sn | 524 |

</details>

<details>
<summary>Kaynak ve kapsam</summary>

OptiScaler satır 247–482, 517–524, 619–630 · mochizuki_nr satır 125–178, 222–300 · dxgi-x86 satır 25–31 · dx9-host satır 69–103.

</details>

## Cronos The New Dawn

Oyun DLSS girişini kullandı. Yükseltmeyi AMD’nin FSR 4.1.2 sağlayıcısı üstlendi. Oyun 1705 × 960 çizim alanı bildirdi. NR’nin işlem yaptığı renk tamponu ise 1708 × 960. Çıkış 2560 × 1440.

### Bellek koruması devreye girdi

> 00:08:28,920 anında yeni ağ için 1.129 MB gerekiyordu. Modun kullanabildiği alan 924 MB’tı. 205 MB eksik kalınca yeni ağın kurulması ertelendi ve mevcut ağ çalışmayı sürdürdü. Bu değer, kartın tüm fiziksel belleğinin dolduğunu göstermez.

İki geçişli işlem kaydı 2 ms sonra geldi ve yaklaşık 1,27 saniye sonra tek geçişe döndü. Ağ değişikliğinin ertelenmesi, her ayarın reddedildiği anlamına gelmiyor. Menüde hangi ayarın gerçekten yürürlükte olduğunu göstermek burada işe yarayabilir.

Bu açılışta 1708 × 960 boyutunda iki renk biçimi arasında 27 değişim kaydedildi. Ağ yeniden kurulmadı. Oturum sonunda 46.750 kare kaydedildi. Ağın GPU süresi ortalama 4,06 ms, son örneklerde p95 4,18 ms. Aynı boyutta format değişimleri ayrı bir yoldan yönetiliyor. Açık olan deneysel süreklilik ayarının devreye girdiğini kanıtlayan kayıt yok.

### XeFG 3× ile 4× arasında gerçek kare hızı

3× için 110, 4× için 92 zamanlayıcı raporu kullanıldı. **Etkileşimli rapordaki grafik** · Yaklaşık beş saniyede bir yazılan XeFG zamanlayıcı raporları. Çizgi son gerçek kare sürelerinden hesaplanan hızı gösteriyor. 00:13:56–00:14:00 arasındaki kapanma işaretli. Bazı kısa takılmalar bu grafiğe yansımaz.

| Dönem | Medyan kaynak hızı | Raporlarda en düşük ve en yüksek |
|---|---|---|
| 3× · 00:02:45–00:11:52 | 45,95 kare/sn | 36,7–49,3 |
| 4× · 00:11:57–00:19:35 | 36,00 kare/sn | 35,8–36,1 |

4× döneminde kaynak hız daha sabitti. 3× döneminde ise medyan kaynak hızı yaklaşık 10 kare/sn daha yüksekti. 144 Hz’ye kilitli bir çıkışta 4× için aritmetik sınır 36 gerçek kare/sn olur. Ölçüm bu değerle uyumlu. Bu kayıttan kilidin nedeni ya da giriş gecikmesi çıkarılamaz. İki dönem farklı sahneler içeriyor.

### İncelenecek XeFG hataları

- 00:01:13–00:01:46 aralığında dört kez hareket vektörü eksik, altı kez arayüz ve iki kez derinlik kaynağı aynı kare için tekrar işaretlenmiş. Dört eksik hareket vektörü kaydı da 2× seçiliyken geldi. Sonrasında XeFG tekrar açıldı. Bu ilişki, hatayı 2× seçiminin ürettiğini kanıtlamıyor.
- 00:13:56–00:14:00 aralığında XeFG 4,037 saniye kapandı. Zamanlayıcıda aynı bölümde 4,087 saniyelik aralık var. O sırada 95 kare sayacı uyarısı kaydedildi. Oyunun tamamen durduğuna ilişkin ölçüm yok.
- 473 sayaç uyarısının 304’ü ilk etkinleşmeden önce, 166’sı son kayıt kapalıyken, üçü açıkken geldi. Kod başlangıçta da sayacı eşitliyor. Bu uyarıları kayıp kare olarak toplamak hatalı olur.

<details>
<summary>Zamanlayıcı raporlarının kapsamı</summary>

203 rapordan biri karşılaştırmaya alınmadı. Bu raporda 2× sonrasındaki ilk 4× geçişinde yaklaşık 95,89 saniyelik bir kayıt boşluğu vardı. 2× için bu zamanlama yöntemi çalışmıyor. Son satırda 57.364 zamanlayıcı çağrısı ve sıfır ret var. Çağrı sayısı sunulan kare sayısını vermiyor.

00:07:06 anında iç zamanlama aralığı en fazla 487 ms’ye çıktı. Bu olay, 00:13:56 anındaki kapanıştan ayrı. gap zamanlanan çağrılar arasındaki aralığı ölçüyor. Ekranın tarama aralığını veya oyuncunun komut gecikmesini göstermiyor.

</details>

<details>
<summary>XeFG’nin kapanıp açıldığı 16 aralık</summary>

Başlangıç ve ayar geçişleri dahil. Geçiş anları saniyeye kırpıldı. Süreler tam zaman damgalarından hesaplandı. Son sütun yeniden açılış satırıdır.

| Kapanış | Açılış | Süre | Satır |
|---|---|---|---|
| 00:01:04 | 00:01:04 | 0,085 sn | 1139 |
| 00:01:04 | 00:01:04 | 0,088 sn | 1152 |
| 00:01:04 | 00:01:04 | 0,079 sn | 1163 |
| 00:01:13 | 00:01:17 | 3,787 sn | 1185 |
| 00:01:19 | 00:01:19 | 0,488 sn | 1208 |
| 00:01:31 | 00:01:31 | 0,440 sn | 1233 |
| 00:01:32 | 00:01:32 | 0,113 sn | 1247 |
| 00:01:34 | 00:01:35 | 0,451 sn | 1262 |
| 00:01:41 | 00:01:46 | 5,731 sn | 1284 |
| 00:02:40 | 00:02:40 | 0,188 sn | 1329 |
| 00:02:40 | 00:02:40 | 0,203 sn | 1340 |
| 00:02:42 | 00:02:42 | 0,196 sn | 1360 |
| 00:02:42 | 00:02:42 | 0,208 sn | 1368 |
| 00:11:54 | 00:11:54 | 0,186 sn | 1802 |
| 00:11:54 | 00:11:54 | 0,208 sn | 1810 |
| 00:13:56 | 00:14:00 | 4,037 sn | 1943 |

</details>

<details>
<summary>Kaynak ve kapsam</summary>

OptiScaler satır 762–800, 1130–1284, 1342–1370, 1675, 1795–1814, 1847–1944, 2023–2034 · mochizuki_nr satır 118–238, özellikle 198–200.

</details>

## EXODUS Demo

00:00:58 anında oyunun FFX isteği alındı. AMD sürücüsündeki FSR 4.1.2 sağlayıcısı seçildi. 1707 × 961 girişten 2560 × 1440 çıkışa geçildi. İlk başarılı NR kaydı 00:01:01 anında geldi. Düşük gecikme yolu Anti-Lag 2. Başlangıçta kare üretimi kapalı ve kayıtta XeFG etkinleşmesi yok.

> 42 dakika 49 saniyenin bir bölümünde kayıt yok. 00:01:58 anında 30 saniyedir etkin yükseltici görülmediği yazıyor. Sonraki OptiScaler satırı 00:32:26 anında geldi. Yaklaşık 30 dakika 27 saniyelik bu aralığa Black Flag’in ilk açılışı da denk geliyor. EXODUS’un bu sürede kaç kare çizdiği ya da NR’nin kaç saniye devre dışı kaldığı belli değil.

### Giriş yüksekliği değişince ne oldu?

| Geçen süre | Durum |
|---|---|
| 00:42:20,483 | Giriş 1707 × 961’den 1707 × 727’ye geçti. |
| 00:42:20,813 | Yeni ağ hazırlanıyor. Önceki ağın ortalama GPU süresi 4,99 ms. |
| 00:42:22,861 | İlk başarılı NR kaydı geldi. Yeniden hazırlık 2,05 sn, değişimden itibaren 2,38 sn. |
| 00:42:49,758 | Yeni ağın ortalaması 3,74 ms. Oturum sayacı 39.181 karede kapandı. |

> **Düzeltme · Menü seçimi ve korumanın devreye girmesi**
>
> Başlangıçta okunan MochizukiContinuity: false yalnızca ilk ayarı gösterir. Oyuncu daha sonra özelliği menüden açtığını bildirdi. 2.1.9 bu seçimi oyun çalışırken okuyor. Menü açılışları ve ayarları kaydetme girişimleri kayda geçmiş. Günlük, kutunun değiştiği anı veya o andaki yeni değerini göstermiyor.

00:42:20 anındaki geçişte eski NR ağı korunmadı. Oyunun yükselticiye bildirdiği giriş 1707 × 961’den 1707 × 727’ye, yükselticinin hedefi 2560 × 1440’tan 2560 × 1089’a geçti. Yeni FSR bağlamı oluşturuldu. NR continuity: enter kaydı yok ve Mochizuki yeni boyutta ağ kurdu. Değişimden sonraki ilk başarılı NR kaydına kadar 2,38 saniye geçti. Bu süre oyunun donma süresini göstermez.

Girdi yüksekliği öncekinin %75,65’ine indi ve genişlik sabit kaldı. Bu, boyut koşuluna uyuyor. Karar ayrıca son 32 geçerli zamanlama örneğine, geçiş anındaki kare süresine, hareket verisine, kaynakların uyumuna ve ağın hazır olmasına bağlı. Hangi koşulun geçişi engellediği kaydedilmemiş. Ayarın geçiş anında kapalı olduğu sonucu çıkarılamaz.

<details>
<summary>Kaynak ve kapsam</summary>

OptiScaler satır 15, 50, 592–609, 633–710, 824–849, 864–954, 966–986 · mochizuki_nr satır 31–81 · DlssNr_Menu.cpp satır 1254–1256 · AmdBridge.cpp satır 760–821 · Continuity.h satır 60–120. Oturum sayacı kümülatiftir. İlk ağın 37.393 karesi son toplamın içindedir.

</details>

## 8 bit SDR ölçümleri

Her ölçüm aynı karede 36.864 noktayı karşılaştırıyor. Referans oyunun kendi görüntüsü. Tabloda soldaki değer ham NR çıkışının, sağdaki değer koruma sonrası çıkışın referansa göre farkı. Düşüş özgün görüntüye yaklaşmayı ifade ediyor. NR’nin yaptığı her değişiklik istenmeyen bir değişiklik olmayabilir.

| Ortalama ölçüm | Call of Duty 2 | Black Flag |
|---|---|---|
| Görüntü farkı · dE | 0,03366 → 0,02877 (56/60 örnekte azaldı) | 0,03634 → 0,03441 (21/23 örnekte azaldı) |
| Kenar taşması | 2,226 → 2,108 (58/60 örnekte azaldı) | 2,248 → 2,154 (22/22 örnekte azaldı) |
| Koyu bölgelerde sapma | 2,71 → 1,94 (49/60 örnekte azaldı) | 3,60 → 2,79 (19/22 örnekte azaldı) |
| Parlak bölgelerde sapma | 34,00 → 29,62 (55/60 örnekte azaldı) | 11,93 → 10,71 (21/22 örnekte azaldı) |
| Genel parlaklık sapması | 1,19 → 1,29 (30/60 örnekte azaldı) | 0,70 → 0,77 (7/23 örnekte azaldı) |
| Renk tonu sapması (°) | 6,26 → 6,47 (28/60 örnekte azaldı) | 4,84 → 4,90 (5/22 örnekte azaldı) |

dE, OKLab uzayındaki renk ve açıklık uzaklığıdır. Parlaklık ve kenar değerleri 0–255 ölçeğindedir. Kenar taşması, özgün 5 × 5 çevrenin en açık ve en koyu değerleri dışına çıkma miktarıdır. Her geçerli kareye eşit ağırlık verildi. İlgili bölgesi bulunmayan ölçümler o satırda sayılmadı.

> CoD2’de ortalama dE %14,54, Black Flag’te %5,32 azaldı. Beş korumanın aynı anda etkin olduğu 71 örnekte sonuç daha tutarlı. 70’inde dE azaldı. Ölçülebilir kenar ve parlak bölge içeren 70 örneğin tamamında hem kenar taşması hem de parlak bölge sapması azaldı.

### Örnekleri tek tek incele

Ayrı örnekler, filtreler ve ölçüm değerleri [etkileşimli raporda](Lemmylevni-2.1.9-Oyun-Analizi.html) incelenebilir.

Ortak ayarlar siyah seviyesi koruması, parlak bölge ve renk koruması, hale azaltma, zamansal filtre ve dither. Bu bileşimde CoD2’de 52/52 ve Black Flag’te 18/19 örnek yaklaştı. Beş ayar birlikte çalıştığından tek tek katkıları bu kayıtlardan ayrılamıyor.

### Nerede gerileme var?

- Genel parlaklık ve renk tonu. Ortalama sapmalar iki oyunda da bir miktar arttı. Koyu ve parlak bölgelerdeki iyileşme, tüm sahnede ortalama parlaklığın aynı yönde değişmesini gerektirmiyor.
- Black Flag, 00:03:47. Örneklenen özgün görüntü tamamen siyah. Ortalama parlaklık 0 → 0,182 → 0,249 oldu. Fark tek bir 8 bit ton basamağından küçük. Tam siyahın korunması için uygun bir test örneği.
- CoD2. dE artan dört örnekte yalnızca dither ve zamansal filtre açıktı. Bu ayar grubunda toplam beş örnek var. Hangisinin etkili olduğunu belirlemek için aynı sahnede ayrı ölçüm gerekir.
- Renk sadakati. CoD2’de açık olduğu üç örnekte ortalama renk tonu sapması 3,81° → 1,73° oldu. Üç örnek ve eşzamanlı başka filtreler nedeniyle bu bulgu genelleştirilemez.

Diğer oyunlar. Cronos’taki tek 10 bit örneğin 36.864 noktasından 36.742’si koyu. Ham NR ve son çıkış sayıları aynı. EXODUS’ta SDR ölçümü yok. Bu iki oyun 8 bit tablosuna dahil edilmedi.

<details>
<summary>Kaynak ve kapsam</summary>

OptiScaler satırları · CoD2 275–895, Black Flag 291–659, Cronos 661. Her ölçümde runtimeSettings=unavailable. Renk satırından tek başına kullanılan model, geçiş sayısı veya gecikme çıkarılamaz. Bu örnekler hareket kaydı içermediğinden hayalet izi, titreme ve bantlaşmayı doğrulamaz.

</details>

## 2.1.9 için geliştirme önerileri

1. Cronos’ta XeFG kaynaklarını doğrula. Hareket vektörü olmayan karede üretim talebini atla. Derinlik ve arayüzü aynı kare için yalnızca bir kez işaretle. Sonraki geçerli karede geri dönüşü, kapanış nedenini ve süresini sınamaya al. Hatanın hangi katmanda oluştuğu ayrıca doğrulanmalı.
2. Black Flag’te NR geçişini kısalt. Hızlı ardışık Foveation seçimlerini tek hazırlıkta birleştirmeyi dene. Bellek payı varsa yeni ağ hazır olana kadar eski ızgarada güncel kareleri işle. Eski görüntüyü dondurup tekrar gösterme. Her geçişte NR’siz kareleri say.
3. EXODUS’ta aynı geçişi karşılaştır. 1707 × 961 → 1707 × 727 değişimini aynı koşullarda çalıştır. Süreklilik korumasının devreye girişini, NR’siz kare sayısını ve GPU süresini birlikte ölç.
4. FG’nin kapanma nedenini kaydet. Kullanıcı seçimi, oyunun isteği, pencere değişimi veya eksik hareket verisi gibi gerçek nedeni yaz. Aynı menü uyarısını yalnızca durum değiştiğinde kaydet.
5. Renk korumalarını şimdilik koru. Tam siyahı, renk tonu sapmasını ve kenar taşmasını aynı karede ayrı ayrı karşılaştır. Mevcut sonuçlar filtrelerin tek tek kaldırılmasını veya tüm oyunlarda varsayılan açılmasını desteklemiyor.

> Karar. Bu kayıtlar, CoD2’nin 2× zamanlamasını veya genel gecikme ayarlarını değiştirmek için gerekçe sunmuyor. Öncelik geçişlerdeki kare kaybını ölçmek ve nedenlerini ayırmak. Bu öneriler 2.1.9 sürümündeki gözlemlere dayanır. Sonraki sürümler ayrı değerlendirilmelidir.

## Hesap ve doğrulama

14 günlük dosyası, 3 INI dosyası ve 3 kurulum kaydı zaman damgaları, oyun dizini ve çalışan süreç yardımıyla eşleştirildi. Yerel saatler, dosya adları ve ham günlükler yayımlanmadı. Önceki açılışların satırları ayrı tutuldu. INI son ayarı gösterir. Oyun sırasındaki çarpan, Interpolation count changed satırındaki ara kare sayısına bir eklenerek hesaplandı.

CoD2 ve Black Flag’in ikişer köprü açılışı, Cronos’un iki açılışı ve EXODUS’un tek açılışı görünüyor. Ölçümler özellikle dört ana OptiScaler kaydına odaklanıyor.

<details>
<summary>32 bit köprüde 333 örnek ve 197.400 kaynak kare</summary>

CoD2 sayaçları 6.600 ve 137.400, Black Flag sayaçları 20.400 ve 33.000 kareye ulaştı. Bu dört son değer toplamı en az 197.400 kaynak kareyi doğruluyor. Her açılışta ilk kare ve her 600’üncü kare için Present sonucu yazılıyor. 333 örneğin hepsinde sonuç 00000000. GPU bağlantı kaybı veya tamamlanamayan kopya kaydı yok.

İki 32 bit ana günlükte normal kapanış satırı bulunmuyor. Son sunumların başarılı olması kapanış şeklinin kanıtı sayılamaz. İki 64 bit günlükte olağan kapatma satırları mevcut.

</details>

<details>
<summary>Başlangıç hataları ve uyarılar</summary>

Dört oyunda da FSR 4 önayar seçimini bulamayan iki başlangıç hatası var. İki D3D12 oyununda daha sonra sürücünün amdxcffx64.dll dosyasında seçim noktası bulundu ve FSR 4.1.2 başlatıldı. Ayrıca bu iki oyunda dörder Denoiser sağlayıcı hatası ve Streamline açılış hataları var. Bu günlüklerde söz konusu hataları belirli bir görüntü sorununa bağlayan kanıt yok.

CoD2’de 404, Black Flag’te 117 tekrar eden InputHwnd uyarısı var. Harici süreçteki menü yedek giriş yolunu kullanıyor. Bu uyarılar oyuncunun kaç tuş komutunu kaybettiğini ölçmüyor. Hiçbir kayıtta 8× çalışması doğrulanmadı.

</details>

<details>
<summary>Kodla kontrol edilen noktalar</summary>

Kaynak sürümü lemmylevni-2.1.9, kısa kimlik 9c35e67. Yerel dosyalar ve bu etiketteki kaynaklar günlüklerin yorumlanmasında kullanıldı.

- tools/dx9-x86/host.cpp · 269–298, köprü sayaçları ve sunum sonucu.
- OptiScaler/with_dx12/dx11_with_dx12_sc.cpp · 531–570 ve nr_frame_reuse_policy.hpp, Frame Reuse koşulları.
- MochizukiBackend.cpp · 1017–1022 ve PresentExperimental.h · 899–974, 1100–1111, hazır olmayan ağ ve görüntü geçişi.
- MochizukiNrRuntime.cpp · 2293, 3210–3243, 3811–3841. P95 son en fazla 120 GPU süre örneğinin 95. yüzdelik değeridir. Ağ ortalaması farklı bir zaman aralığını kapsayabilir.
- Continuity.h ve AmdBridge.cpp, boyut koşulları ve renk tamponlarının dönüşümlü kullanımı.
- IFGFeature.cpp · 37–48 ve XeFGPacing.h · 399–495, kare sayacı ve zamanlama istatistikleri.
- PassiveSdr.h ve arastirma/renk/pasif/review.py, renk örnekleri ve ölçüm tanımları.

</details>

Bu inceleme fiziksel ekran kartından alınan oyun kayıtlarını yorumlar. Yeni oyun oturumu veya karşılaştırmalı performans testi çalıştırılmadı. Rapor çevrimdışı açılır ve dışarıya veri göndermez.

## Ek · Bu kayıtların 2.1.10 geliştirmesinde yeniden incelenmesi

[İncelenen değişiklik](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/88dfa0950affd25f39f5639cdb99442b425e4f38) · [Test kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49665513225) · [2.1.10 ile sonraki gerçek oyun kayıtları](../../arsiv/2.1/2.1.10/oyun-analizi/README.md)

**EXODUS Demo** · 2.1.9 oturumunda FSR bağlamını hazırlayan iki kayıt arasındaki süre 35,370 ms idi. Giriş 1707 × 961’den 1707 × 727’ye değişti. Geçiş kararının nedenini mevcut günlükten belirlemek mümkün olmadı. Bu boyutlarla ve hazırlık süresiyle yapılan denetimde 96 başlangıç çağrısını 90 geçiş sonrası çağrı izledi. Taban hız, GPU süresi ve donanım yanıtları yapay olarak verildi.

| İlk NR sonucundan önce atlanan köprü çağrıları | 2.1.9 | 2.1.10 geliştirme kodu |
|---|---:|---:|
| 30 taban, koruma açık | 11 | 0 |
| 60 taban, koruma açık | 20 | 0 |
| 30 taban, koruma kapalı | 11 | 11 |
| 60 taban, koruma kapalı | 20 | 20 |
| 60’tan 30’a düşüş, koruma açık | 11 | 11 |
| 30’dan 15’e düşüş, koruma açık | 7 | 7 |

Çağrı başına ekrana bir kare gönderildiği varsayılamaz. Son iki satırda kaynak hızın düştüğü koşullarda koruma davranışı değişmedi.

**AC IV Black Flag** · 900 yapay boyut geçişinde eski ağ hazırlık sırasında 135.450 güncel kare işledi. İki iş parçacıklı 4.500 geçişte 1.819.611 yapay kare kullanıldı. Hazır kararı verildikten sonra kilit dışarıdan tutulduğunda bir çağrı NR’siz geçti, sonraki çağrı toparlandı. Deneme fiziksel GPU belleğini ölçmedi.

**Cronos, Call of Duty 2 ve Black Flag** · Dört Streamline sorunu kontrollü olarak yeniden üretildi. Düzeltme sonrası üç farklı kuyruk ayarıyla 300.000 işaret sınandı. Ayrı bir denemede tekrar eden iki pencere uyarısı 404 ve 117 kayıttan birer kayda indi. Bu deneyler, oyundaki her hareket vektörü uyarısının veya FG kapanmasının nedenini açıklamıyor.

*Kaynak · Lemmylevni-2.1.10-Test-Raporu.md içindeki 2.1.9 günlüklerine dayalı inceleme. Bu bölümdeki karşılaştırmalar yeni bir fiziksel oyun oturumu içermiyor.*
