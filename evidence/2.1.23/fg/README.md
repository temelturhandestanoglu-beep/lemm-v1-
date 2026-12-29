# FG-01 · OpenFG Anti-Lag 2 bekleme koruması

**GEÇTİ** · Yalnız sanal saat ve sahte sürücüyle, Linux x86-64. Fareden ekrana gecikme ve AMD sürücü tepkisi **ÖLÇÜLMEDİ**.

| Ürün kaynağı | Çarpan taraması | Genel arayüzden bekleme | Ek sınırlar |
|---|---:|---:|---:|
| 2.1.21 · `9532cdcd5d791e10b106ff6b1c886a3a044bd35a` | 30/340 hata | 15/105 hata | 54/315 hata |
| 2.1.22 · `63312fbb6eed0e4ce8f803119dc171c88f5ac9be` | 30/340 hata | 15/105 hata | 54/315 hata |
| Aday · `ll_antilag2.cpp` Git nesnesi `d77015a63963a78fad0392b288d23fc4bdd33317` | 0/340 hata | 0/105 hata | 0/315 hata |

Aynı kök neden her iki sürümde de var. İki sabit ürünü ayrı derledik. Üç CSV ve makbuz iki sürümde bayt bayt eşleşti, ortak kopya [kırmızı](red/fg.json). [Aday bilgisi](green/fg.json) ve bu dizinlerdeki CSV’ler test aracını, derlenmiş CPU programlarını, ürün kaynağını ve her olayda gözlenen sonucu bağlıyor. `fg_probe222.py` ve `fg_holds222.py`, denetimin `0b1cff3282a45e0f8f90eabc622eccd6994e4260` kaydındaki `tests/lemmylevni2` betikleriyle birebir aynı.

## Hatalı karar ve düzeltme

`OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp` içinde `AntiLag2::al2_sleep` yalnız etkin, kabul edilmiş ve yüksek çarpan korumasına giren isteklerde orta beklemeleri sayıyor. Yorum ve kapatma iletisi, on saniyeden kısa aralıkta 1,5 gerçek kareyi aşan beş orta beklemede o oturumdaki yüksek çarpan uykusunun kapanmasını gerektiriyor. Önceki kod yazılacak hücrenin eski değerini okuduğu için beşincide boş hücre buluyor ve ancak altıncıda karşılaştırıyordu. Aday önce zamanı yazıyor, dolu halkada sıradaki hücreden son beş olayın en eskisini alıyor. Doluluk bilgisi, başlangıç zamanı sıfır olan geçerli olayı da koruyor. Ek bekleme, sayaç taşması veya kare başına tahsis eklenmedi.

Örneğin 4×, ortanca 16 ms, iki saniyede bir 25 ms. [Önce](red/fg_holds222.csv) beşinci olayda (8 s, 514. çağrı) durum 1, sonraki istek açık. Altıncıda ilk olayla fark tam 10 s olduğundan yedincide bile açıktı. [Sonra](green/fg_holds222.csv) beşincide durum 2, hemen sonraki istek kapalı. 5× ve 6× aynı. [Sınır testlerinde](green/fg_window223.csv) 23.999 ve 24.000 µs sayılmadı, 24.001 µs sayıldı. 40.000 µs orta, 40.001 µs bağımsız ağır olay. Tek ağır olay korumayı tetiklemedi. 9.999.999 µs pencereye girdi. 10.000.000 ve 10.000.001 µs’de ilk olay düştü, sonraki beşli altıncı olayla kapattı. Ayrı süreçler yeni oyun oturumunu temsil ediyor. Tek süreçte kapatıp açmak oturum korumasını silmiyor.

## Tüm çarpanlar hakkında

`input_reflex.cpp` içindeki `D3D_Sleep`, `input_common.cpp` içindeki `InputCommon::sleep` üzerinden etkin teknolojiye ulaşıyor. Çağıran etkin girdiyle eşleşmeli. Sürücü hazırlanamazsa LatencyFlex geri dönüşü, girdi kapalıysa etkin olmayan istek ve dinamik çoklu üretimde `latency_override` ayrı nedenlerdir. AMD Vulkan yolunda `AntiLagVk` seçimi ayrıca değerlendirilir. `PacerAntiLagStatus` son üç saniyedeki isteği gösterir. 0 yüksek çarpan tercihi kapalı, 1 etkin, 2 oturum koruması, 3 sabit 2×/3× isteği, 4 kapatma isteği, 5 bağlam veya sürücü hatası, −1 güncel veri eksikliği. `OpenFGAntiLagAt4X=auto` için `Config.h` varsayılanı false. Okuma, yazma, güç, FPS sınırı ve kullanıcı tercihi değişmedi.

[Çarpan verisi](green/fg_probe222.csv) ve [ek yazılım sonuçları](software.txt) sabit 2×/3×, yüksek çarpandan dönüşte 2.999/3.000 ms, başarısız SDK isteği, 60 FPS sınırı, XeMFG, XeLL, girdi seçimi ve dinamik korumayı içerir. 3.600 sabit 2×/3× çağrısı ve 3.000 geçiş adımı geçti. Genel bir yazılımsal devre dışılık üretilmedi. Gerçek oyunda hangi girdinin ve çıktının etkin olduğu, bekleme süresi ve fiziksel gecikme kazancı açık.

## Tekrar

Sınanacak ürünün kökünde, Python 3.11+, g++ C++20, ASan ve UBSan ile çalıştırın. Eski ürünler için `LAB` aday ağacındaki `tests/lab222` dizininin mutlak yolu olmalı. Her deneme yeni bir çıktı dizini kullanır. Eksik satır, derleme hatası veya tek hatalı gözlemde çıkış sıfırdan farklıdır. İki eski üründe beklenen kod 1, adayda 0.

```sh
LAB="$PWD/tests/lab222"
python3 -IB "$LAB/fg_window223.py" --out fg-results
for suite in fg221 xefg_al2_217 xell217 xell_compare222; do
  python3 -IB "tests/lemmylevni2/$suite.py"
done
python3 -B tests/lemmylevni2/xefg_wake222.py
```

İlk `xefg_wake222.py` denemesinde `-I`, yerel `run` modülünün yüklenmesini engelledi. İş akışındaki `-B` komutuyla sınama tamamlandı.
