# Jointfit · 43.200 karede hareket ve duruş

**Dört adayda da 32 koşulun tamamında tüm yolun RGB ve zamansal RMS hataları V3’ten düşüktü.** Aynı 32 koşulda dört aday da V3’ün sabit kaldığı piksellerde bir kodu aşan yeni renk adımları üretti. Her iki sonuç doğru ve kusurlu vektörlerle ayrı ayrı doğrulandı. Duruşta en az yeni adım Rivet’te görüldü. Bu yöntem de 9.853 ve 11.007 yeni adım üretti.

## Ölçümler

Her hücre **doğru / kusurlu vektör** sırasındadır. Kayıp, ilgili RMS değeri V3’ü 10⁻¹⁰ koddan fazla aşan koşul sayısıdır. Payda 32. Tepe, tek bir kare ve 5 × 5 yamada işaretli zamansal hata ortalamalarının kanallar üzerinden en yüksek RMS değeridir.

### Tüm yol

| Yöntem | RGB | RGB kayıp | Zamansal | Zamansal kayıp | 5 × 5 tepe | Yeni adım |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 6,76551 / 7,30990 | 0 / 0 | 5,42826 / 5,78126 | 0 / 0 | 25,91605 / 25,91605 | 0 / 0 |
| Plane | 5,06722 / 5,33677 | 0 / 0 | 3,24745 / 3,54570 | 0 / 0 | 11,70031 / 11,70031 | 45.329 / 47.743 |
| Facet | 4,69250 / 5,00374 | 0 / 0 | 3,21342 / 3,55403 | 0 / 0 | 12,23604 / 12,23604 | 44.949 / 47.169 |
| Rivet | 4,88118 / 5,35036 | 0 / 0 | 3,46946 / 3,96990 | 0 / 0 | 13,36817 / 13,92697 | 23.151 / 24.898 |
| Relief | 4,97439 / 5,44642 | 0 / 0 | 3,48836 / 4,00262 | 0 / 0 | 13,21951 / 14,02316 | 26.563 / 28.369 |

### Duruş bölümleri

| Yöntem | RGB | RGB kayıp | Zamansal | Zamansal kayıp | 5 × 5 tepe | Yeni adım |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 5,33299 / 5,45264 | 0 / 0 | 0,70732 / 1,13909 | 0 / 0 | 4,42988 / 14,08150 | 0 / 0 |
| Plane | 4,76217 / 4,79804 | 8 / 8 | 0,61271 / 0,81441 | 8 / 0 | 5,00960 / 5,40059 | 15.041 / 16.944 |
| Facet | 4,33562 / 4,37347 | 0 / 0 | 0,60801 / 0,84304 | 8 / 0 | 4,88373 / 6,43099 | 15.026 / 16.821 |
| Rivet | 4,40668 / 4,45683 | 0 / 0 | 0,52289 / 0,91265 | 0 / 0 | 3,69273 / 9,64636 | 9.853 / 11.007 |
| Relief | 4,50695 / 4,55660 | 0 / 0 | 0,51807 / 0,91626 | 0 / 1 | 4,25268 / 9,27966 | 10.869 / 12.355 |

Yeni adım sayacı için kamera ve giriş pikseli sabit olmalı. FP16 ardından RGB8 dönüşümünden sonra V3’te hem R−G hem B−G değişmezken adayın bunlardan birinde bir kodu aşan fark üretmesi bir olaydır. Uygun piksel geçişleri tüm yolda 8.761.999 / 8.697.241, duruş bölümlerinde 2.927.672 / 2.879.404. Duruşlar tüm yolun içindedir.

## Sınav neyi kapsıyor?

[Uzun kamera sınavını](longrun.py) değiştirmeden [Jointfit’in](jointmodel.py) dört adayını aynı karelerde çalıştırdık. 48 × 27 ve 80 × 45 piksel, 30/45/60/90 Hz, iki yazılım vekili ve iki başlangıç fazı 32 koşul oluşturur. Her koşul 24 saniye sürer. İlk 12 saniyede doğru vektörlerle işlenen yol, geçmiş sıfırlanmadan kusurlu vektörlerle tekrarlanır. Bazı blokların vektörü silinir, iki kare geciktirilir veya küçültülür. Diğer vektörler yarım piksele yuvarlanır.

Sınav her iki geçişte de tam güven ve sıfır açılma yaşı bildirir. Önceki ham merkez bu arayüzde yoktur. Facet, Rivet ve Relief için `change=-1` kullanıldığı için merkez çarpanı 1 kalır. Gerçek gölgelendiricideki yavaş hareket sırasında alınabilen merkez ölçümünün etkisi burada sınanmaz. İki ham katkı taşınır. V3 görüntüsü adaylara verilmez. Hedef aynı kare üzerinde vekilin art arda üç uygulamasıdır. Bu sentetik CPU ölçümü gerçek ağın, Vulkan hattının, bir oyunun veya donanım süresinin sonucu olarak yorumlanamaz.

Her geçişin ilk 0,2 saniyesi puan dışında kalır. Kesme anındaki zamansal karşılaştırma dışlanır. Her kenardan altı piksel çıkarılır. RGB hatası hedeften farkı, zamansal hata gerçek kamera yoluyla hizalanmış ardışık hataların farkını ölçer. RMS değerleri ham 8 bit kod birimindedir. Her koşulun RMS değeri eşit ağırlıkla ortalamaya girer. Duruş bölümleri 3,4–4,0 ve 10,6–11,2 saniye aralıklarının başlangıç anından sonraki karelerdir.

## Kayıt ve tekrar

[Sonuç kaydı](evidence/long_jointfit.json) her koşulun ayrıntılarını `cases`, 20 grubun özetini `groups` altında saklar. `joint_check` içindeki özetler, 6cad77a065b36c963f71342c44257642e0a263ba sürümündeki kaynakları, katsayıları, eski kayıtları ve yeni denetim betiğini bağlar. [Denetim betiği](jointlong.py) özgün kaydın verilerini ve yeniden hesapladığı grup özetlerini doğrular.

V3, Shield, Arc, Secant, Grad ve Firm için 32 koşulun her birindeki 20 grubun tüm alanları, kare numaraları ve yama koordinatları [ilk](evidence/longrun.json), [Residual](evidence/longrun_residual.json) ve [Recovery](evidence/longrun_recovery.json) arşivleriyle karşılaştırıldı. Ortak altı yöntemin sırası ve tüm sayıları toleranssız eşleşti. Bu, arşivlenen ölçüler düzeyinde bir kontroldür. Arşivlerde tam çıktı görüntüleri yoktur.

Depo kökünden Python 3.12 ve NumPy 2.3.5 ile çalıştırın. İlk komut yalnız kaydı denetler. İkinci komut için C++17 destekli g++ gerekir. Ölçümü baştan yapar ve denetimleri geçince yalnız yeni sonuç kaydını yeniler.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B arastirma/sade-v4/odak/jointlong.py
python3 -B arastirma/sade-v4/odak/jointlong.py --rerun --jobs 2
```
