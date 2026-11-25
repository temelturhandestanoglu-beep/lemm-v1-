# AC Black Flag Resynced — 13 yeni kaydın süreç ve kanıt incelemesi

Tarih: 2026-11-25. Salt okunur inceleme; üretim kaynakları değiştirilmedi. Girdi kökü: `/workspace/scratch/e10ddb10c52d/upload/`. Ham dosya SHA-256, boyut ve özgün satır sayıları `inputs-sha256.json`; hesaplanmış sayaçlar ve saat eşlemesi `derived-summary.json` içindedir. Aşağıdaki `L` numaraları özgün dosyanın satırıdır.

## Sonuç

Son süreçte gerçek çalışma kanıtı bulunan NR modeli **Mochizuki / CC_SILVER_AARDWOLD_OPTIMIZED**. Model 2560×1440 boyutunda oluşturulmuş, ardından GPU slot fence tamamlanma kayıtları üretilmiş. Daniel tarafında host/varlık hazırlığı ve ayar dosyasına yazım görülüyor; bunlar Daniel modelinin GPU'da çalıştığını doğrulamıyor. Son kullanıcı model seçiminin tam eski→yeni değeri: **bilmiyorum**. Kayıt bu olayı adlandırmıyor.

Bu kayıtlar tek süreç değildir. Son süreçte 21,9 saniyelik model oluşturma tamamlanıyor; loglar ilerlemeye devam edip Streamline kapanışına ulaşıyor. Önceki süreçlerin log sonlanması ve son süreçteki yaklaşık 0,64 saniyelik düzenli boşluklar ayrı bulgulardır. Belirli bir deadlock/fence bekleme noktasını bu kayıtlardan bilmiyorum.

## 1. Süreçler ve saat otoritesi

RTXMFG oturum satırları saatin **UTC+03:00 yerel saat** olduğunu açıkça söylüyor. Sıra:

| Dosya | PID / süreç başlangıcı, yerel saat | Son kayıt ve yorum | Satır |
|---|---|---|---|
| `RTXMFG-acblackflag-6E2031D9D9386529.previous2.log` | 21532 / 22:06:56.573 | 22:08:03.289; açık Session end yok | L6, L258–259 |
| `...15568.log` | 15568 / 22:07:30.238 | 22:07:30.729 normal ExitProcess; 0,5 saniye | L6, L22, L27 |
| `...18696.log` | 18696 / 22:07:46.076 | 22:07:47.640 normal ExitProcess; 1,6 saniye | L6, L19, L24 |
| `...9840.log` | 9840 / 22:07:50.097 | 22:07:51.566 normal ExitProcess; 1,5 saniye | L6, L19, L24 |
| `RTXMFG-acblackflag-6E2031D9D9386529.previous.log` | 11028 / 22:08:08.189 | 22:10:47.627; açık Session end yok | L6, L342–344 |
| `RTXMFG-acblackflag-6E2031D9D9386529.log` | 16868 / 22:11:47.766 | 22:13:44.586 başarılı slShutdown, dört plug-in kaldırılmış | L6, L348 |

Üç kısa süreçte ana log açılamadığı için **error 32** ile PID ekli dosyaya geçildiği yazıyor (üçünün L12'si). Bunları model hatası veya çöken üç render oturumu saymak doğru değil; kendi kapanışlarında first-chance fault olmadığı da belirtilmiş. Önceki iki ana kayıtta Session end yokluğu sonlanma nedenini belirlemez. Son kayıtta Session end görünmese de slShutdown başarı kanıtı var.

`RTXMFG-Universal.status(20261125-191438).json` tek satırdır. L1'de PID 16868 ve FILETIME `processBirth=134401075077663682`, **19:11:47.766368 UTC** değerine dönüşür; current süreçle eşleşir. `heartbeat=1795634000` ise **19:13:20 UTC / 22:13:20 yerel**. Dolayısıyla bu status dosyası 22:13:29 sonrası geçişin veya 22:13:44 kapanışının son durum makbuzu değildir. Dosya adındaki saati olay zamanı kabul etmek hatalı olur.

## 2. Gerçek API ve yüklenen ürün

- Son OptiScaler günlüğü `2.3.8.1 final-lemmylevni (b3327ed3adf1) (20261125_134221)` kimliğini bildiriyor: `OptiScaler(20261125-191438).log` L2. MFGUnlocker kendi build'ini **1.7.2** olarak bildiriyor: current RTXMFG L36. Bu satırlar tüm disk DLL'lerinin bağımsız hash doğrulaması değildir.
- Oyun tarafında **D3D12 aygıtı** gözlenmiş: current RTXMFG L78, ACBlackFlag.exe çağırıcısından gelen D3D12 aygıtının Streamline proxy'sine başarılı yükseltilmesi. `slInit original result=0`: L77.
- Mochizuki ağ hesaplaması **Vulkan / FP8 / ACO** üzerinden RX 9070 XT'de: Mochi L5–9. Bu, oyunun Vulkan kullandığı anlamına gelmez.
- OptiScaler XeFG tanısı çalışır context ve `active=true` bildiriyor; örneğin main L549 ve L38293. Universal status'taki `activeFrameGeneration=none`, `ngxEvaluateCalls=0` ve `no active wrapper call`, o RTXMFG kontrol/gözlem yolunun durumudur. Bütün uygulamada FG veya NR'nin hiç çalışmadığı sonucu çıkarılamaz.

## 3. NR zaman çizgisi

| Yerel saat | Gözlenen olay | Kaynak |
|---|---|---|
| 22:11:02.226–02.480 | Mochizuki ACO/Vulkan başlatma; dört satırdan sonra bu bölümde ağ hazır kaydı yok | Mochi L1–4 |
| 22:11:48.869 | İstenen NR backend `daniel`, kalite `reference` | Main L26–27 |
| 22:11:49.704–49.720 | Daniel v0.10.0-pre.1 kimliği ve host-only import scope hazır; public çıktı/model çalışması henüz gözlenmediği açıkça yazılıyor | Main L131–134 |
| 22:12:09.550 | Daniel ayar dosyası yazılıp okunuyor | Main L1027 |
| 22:12:44.264 | Daniel host/model/copy-adapter dosyaları doğrulanıyor | Main L18681 |
| 22:12:46.204–46.448 | Mochizuki backend constructed → session ready | Main L19482, L19487–19490, L19597 |
| 22:12:46.469 | CC_SILVER_AARDWOLD_OPTIMIZED / eski 310.8 modeli, 2560×1440, gerçek tek model geçişi; mevcut Fast Passes işlemi açık | Mochi L10–13, L15–16 |
| 22:13:05.175 | Graph build 17,67 s; bunun 16,17 s'si pipeline oluşturma | Mochi L26 |
| 22:13:08.180–08.379 | Runtime 21,05 s; network ready 21,9 s | Mochi L28, L33 |
| 22:13:08.390 | İlk Record ok; henüz EnqueueHip bekliyor | Main L29339–29341 |
| 22:13:08.392–28.820 | Runtime frame 1→667 gönderim gözlemleri; açıkça submitted-not-completed | Mochi L40–51 |
| 22:13:27.367 ve 31.744 | Daniel `reference`, bir pass, structure=1, tone=0 ayar dosyası yeniden yazılıyor | Main L34803, L36331 |
| 22:13:39.455 | Mochizuki session end, 669 frame; callback GPU timing unavailable | Mochi L52 |
| 22:13:44.268–44.586 | DXGI proxy release, ardından başarılı Streamline shutdown | Main L39329; current RTXMFG L348 |

**Önceki oturumla karışma:** Mochi L1–4'ün 22:11:02 saati, PID 16868 doğumundan yaklaşık 45 saniye öncedir. Bu bölümü current süreçteki 22:12:46 model oluşturmasının başlangıcı sayamayız. Dosyada PID yoktur; ilk dört satırın kesin PID'sini bilmiyorum. Önceki PID 11028 zaman aralığıyla ilişkilendirmek bir çıkarım olur.

**Son model değişimi sınırı:** Main L29351 yalnız renk kaynağı/ayar değişimi bildirir: 2560×1440→2560×1440, NR scale 1→1. Model adı değiştirme kaydı değildir. Main L36331 son görünen NR ayar yazımıdır; modelin kabul edildiği veya GPU işinin başladığı kanıtı değildir. Mevcut runtime'ın en son adlandırılan modeli CC_SILVER_AARDWOLD_OPTIMIZED olarak kalır.

## 4. GPU tamamlanma kanıtının sınırı

`amd_nr_frames(1).log` birden çok akış ve en az iki yerel frame sayacı dizisi içerir:

| Akış | Özgün satırlar | Gözlem |
|---|---|---|
| `0x2792eeff0` → `0x2792ee230` | L1–1508 | Yerel frame 1→5134; 129 `record_failed`, 601 `result_unavailable`; completion kaydı yok |
| `0x1c72192a0` → `0x294c51a40` → `0x294c540c0` | L1510–2534 | Yeni frame sayacı 1→4441; son akışta 62 GPU completion kayıt satırı |

İlk tamamlanma L2172: runtime session/job 1/1, completion serial 1, `gpu_completion=runtime_slot_fence`, `completed_model_applied=yes`. Son tamamlanma L2391: runtime frame/job/serial 663, aynı nitelikler. Hepsinde `displayed=unknown`. Bunlar GPU slot fence tamamlanma örnekleridir; görüntünün ekrana çıktığı veya Daniel modelinin çalıştığı kanıtı değildir. Log satırı sayısı toplam GPU iş sayısı değildir: bastırılan olaylar var, dosyanın son L2535 satırı `suppressed_enqueue_total=8581` diyor.

NR frame dosyasında PID ve duvar saati yok. Mochi'deki runtime 1→667 dizisiyle ve current oturumla eşleştirme içerik uyumuna dayanır; doğrudan PID kimliği değildir. `record_failed`, tek başına native hata kodu veya GPU device-lost anlamına gelmez.

Mochi L40–51'de hem yerel saat hem `observedTick` bulunduğundan AMD bridge tick'leri yaklaşık hizalanabilir. Ortanca fark 72668,1045 saniye, örnekler arası yayılım 12 ms. Buna göre bridge L1–12 yaklaşık 22:08:31–32 (önceki oturum), L13–15 22:12:04–09, L16–32 22:13:08.401–08.697, L33–48 22:13:29.447–29.745 aralığıdır. Bu hesap yeni bir süreç kimliği üretmez. Bridge'in `waiting for resolution settings to settle` satırları açık bir fence wait kaydı değildir.

## 5. Donma, bekleme ve hata kanıtı

Main günlüğü monoton zaman damgalarıyla 22:13:43'e kadar yeni frame/tag üretir. En büyük komşu satır boşluğu 1,081217 s: L1221→1222, 22:12:10.040→11.121. Bu, bütün iş parçacıklarının veya ekranın sorunsuz olduğu anlamına gelmez; yalnız log devamının kanıtıdır.

Geç bölümde yaklaşık her 50 oyun frame'inde 0,63–0,65 s boşluklar var:

| Satırlar | Yerel zaman aralığı | Boşluk |
|---|---|---:|
| L36525→36526 | 22:13:32.627288→33.266321 | 639 ms |
| L36951→36952 | 22:13:34.282726→34.912937 | 630 ms |
| L37382→37383 | 22:13:35.919937→36.552995 | 633 ms |
| L37818→37819 | 22:13:37.555866→38.202766 | 647 ms |
| L38249→38250 | 22:13:39.194426→39.839943 | 646 ms |
| L38672→38673 | 22:13:40.833957→41.475380 | 641 ms |
| L39090→39091 | 22:13:42.465192→43.109230 | 644 ms |

Bunlar kaynakta sınırlı bekleme/retry yolu aramak için somut ipucudur. Bu boşlukların doğrudan nedeni veya belirli kilit/fence nesnesi: **bilmiyorum**. Verilen 13 dosyada hang stack'i veya crash dump yok. Son Mochi gönderim kaydı ile session end arasındaki 10,635 saniye de tek başına 10 saniyelik fence wait kanıtı değildir.

Main'de yalnız dört `[E]` satırı var: L167–168 NGX OTA updater/driver path yok; L221 ve L227 FFX Denoiser provider `0x80070057`. Bunlar 22:11:51 başlatma aşamasında. Son model değişimi sırasında açık native NR hata kodu, VK_ERROR_DEVICE_LOST, DXGI device-removed veya fence timeout satırı görünmüyor. 2450 `StartNewFrame ... jumped too much` uyarısı var; bu sayıyı kaybedilen veya gösterilmiş frame sayısı saymamak gerekir.

## 6. Korunan inceleme sınırı

Bu çalışma log otoritesi ve zaman çizgisini çıkarır. Kaynak tarafında iptal edilmiş ama hiç submit edilmemiş NR slotunun geçişi tutması ayrıca inceleniyor; bu oturumda o koşulun oluştuğu loglarda doğrudan yazmıyor. Aynı şekilde Daniel ayar dosyasının yazılması native model değerlendirmesi değildir. Sonuçları bu iki iddiaya genişletmemek gerekir.

Tam ham girdi kimlikleri aşağıdaki manifesttedir; özet sayaçlar yeniden üretilebilir JSON'da korunmuştur:

- `inputs-sha256.json`
- `derived-summary.json`
