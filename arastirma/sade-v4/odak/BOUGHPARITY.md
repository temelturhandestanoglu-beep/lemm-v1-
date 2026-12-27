# 22. seri · Bough gösterim hesabı

[Ön kayıttaki](BOUGH-PLAN.md) dört aday `634448d3a288c0a9c5d1eaf28a2e0c775087aaaa` ile sabitlendi. [Betik](boughparity.py) her adayın temiz gölgelendiricisinden `v4_picture` işlevini çıkarıp Vulkan 1.3 için derler ve doğrular. İki fazda, güç 3,00 ve grup içi yol için aynı FP32 girdileri hem depolama tamponuyla bu çekirdeğe hem [NumPy işlevine](boughmodel.py) verir. P ve Q, duvar işlemi **sonrasındaki** girişleri temsil eder. Duvar düzeltmesi, eşleştirme, geçmiş üretimi ve tüm kare hattı bu hesapta yoktur. Bu çalışma fiziksel GPU, oyun kalitesi veya süre sonucu vermez.

[Önceki 11 bankanın](evidence/parity_glade.json) girdileri SHA-256 özetleriyle birebir doğrulanır. Her adayda eski bankalarda 11.274.720 ve yeni bankada 952.560 kanal, toplam **12.227.280 kanal** vardır. Ham mutlak fark 255 ile çarpılarak RGB8 kodunda ölçülür. 0,0001 kodu aşan her kanal ayrı ihlaldir. FP16 sonuçları ayrıca karşılaştırılır. RGB8 için saklanan FP16 değer FP64'te 255 ile çarpılır, en yakın tam sayıya ve eşit uzaklıkta çift olana yuvarlanır.

## İşaretli eğrinin sınırları

12. banka her fazda 158.760 giriş içerir. SHA-256 özeti `4c19fce6e49b89c02c39e7df7d7ed2c7f0d21f424d9c91a2265140bf6ddb46d0`.

* A = P−X. Seçilen R, G veya B kanalında A'nın normalize edilmiş FP32 değeri −24, −6, 0, 6 ve 24 kod kırılmalarının tam üzerinde veya iki yanında. İki yanda P'nin farkı gerçekten değiştiren en yakın temsili kullanılır.
* Diğer iki kanalda (28,28), (28,−28), (28,−10) ve bunların tersleri seçilir. Böylece ortak parlaklık ve karşıt kanal katkıları ayrı gözlenebilir.
* Boşluk g için 0, 1/8192, 0,5 ve iki bitişik FP32 değeri, 1−1/8192 ve 1 seçilir. Açılma ağırlıkları 0, 0,5 ve 1. Geçmiş kullanılabilir veya kapalıdır. Her örnekte bir geçmiş güncel katkıyla aynı, diğeri bağımsızdır. Merkez değişimi bilinmiyor işareti ile 0, 0,5 ve 3 koddan tohumlu seçilir.

Ek düzeltme iç çarpımın işaretine bağlıdır. F, A'nın seçilen kanalını sıfırlayarak elde edilen vektör, c = 1−0,4g ve B = Q−P olsun. d için 0 ve ±0,5, ±1/8192, ±2⁻²² alınır. 1/8192 aynı zamanda kayıtlı eğim ve parlaklık katsayılarının ızgarasıdır. Bu deney katsayıları değiştirmeden girişteki orana o ölçekte bir sapma verir.

* Faz 0'da B = (c‖A‖²/‖F‖² + d) F. Güncel katkı A, hata B−cA. Gerçek sayılarda iç çarpım d‖F‖².
* Faz 1'de B = (1−d) F/c. Güncel katkı B, hata A−cB. İç çarpım d(1−d)‖F‖²/c.

Böylece iki fazda da d işareti iç çarpımın hedef işaretidir. Dondurulmuş modeldeki işlem sırasına göre NumPy FP32 hesabında ±0,5 ve ±1/8192 için her işaret korundu. −2⁻²², 0 ve +2⁻²²'nin her birinde iki fazda da negatif, sıfır ve pozitif sonuçlar birlikte görüldü. `offset` ayrımı hedef sapmaya dayanır. Çekirdek içinde ara katsayıları okuyan ek kod yoktur.

## Sonuç

**48.909.120 kanal karşılaştırmasında ham sınır aşımı yok.** FP16 saklamaya geçişte 38 kanal ayrıldı. Bunların 30'unda en az bir sonuç iki FP16 değeri arasında tam ortadaydı. FP16'dan RGB8'e geçince beş kanal birer kod farklı kaldı. Bu nedenle Aspen ve Rowan için RGB8 özdeşliği söylenemez.

| Aday | Ham tepe, kod | FP16 farkı | Orta noktada | RGB8 farkı | 12. banka ham tepe |
|---|---:|---:|---:|---:|---:|
| Hazel | 0,000030398 | 7 | 6 | 0 | 0,000015199 |
| Holly | 0,000030398 | 9 | 8 | 0 | 0,000015199 |
| Aspen | 0,000045598 | 10 | 7 | 2 | 0,000030398 |
| Rowan | 0,000060797 | 12 | 9 | 3 | 0,000030398 |

12. bankanın dört adayında da FP16 ve RGB8 eşleşti. Ayrılan kanallar önceki bankalardaydı. [Kayıtta](evidence/parity_bough.json) konumlar sıfırdan sayılır.

* Aspen ve Rowan için `grove` faz 1'de 130296 ve 130297 numaralı iki örneğin yeşil kanalı NumPy'de 43, Vulkan'da 42 oldu. İlk örnekte 0,16668701171875 ile 0,1666869968175888 arasındaki fark 0,000003800 kod. Açılma işareti sıfır, boşluk yaklaşık 0,999.
* Rowan için `micro_gap` faz 0'da 70432 numaralı örneğin yeşil kanalı NumPy'de 83, Vulkan'da 84 oldu. 0,3275146186351776 ile 0,3275146484375 arasındaki fark 0,000007600 kod. Boşluk yaklaşık 5,96 × 10⁻⁸, geçmiş kapalı.

## Çift denetimleri

Hazel–Holly ve Aspen–Rowan çiftlerinin her birinde açılma ağırlığı sıfır olan 5.524.380 kanal, kullanılabilir geçmiş işareti açık 7.599.072 kanal ve tam boşluktaki 1.605.600 kanal iki uygulamada da çift içinde ham olarak eşleşti. Bu maskeler örtüşür. Kullanılamayan geçmiş içeriğini değiştiren Glade ve Bough eşlerinde farklı sonuç bulunmadı.

Sıfır boşlukta 3.043.296 kanal var. Çiftlerin ayrıldığı tüm konumlar bunların geçmiş işareti kapalı ve açılma ağırlığı pozitif olan 659.367 kanallık alt kümesindeydi. Bu kümede Hazel–Holly için NumPy'de 538.172, Vulkan'da 538.178 ham kanal farklıydı. Aspen–Rowan için sayılar 553.089 ve 553.090. İki uygulamada da çift içi RGB8 fark sayıları sırasıyla 267.539 ve 272.784. Bunlar iki adayın farklı çıkış ürettiği yerleri sayar. Aynı adayın NumPy–Vulkan farkları yukarıdaki tabloda verilmiştir.

## Yeniden üretim

[Kayıt testi](test_boughparity.py) Vulkan çalıştırmadan bankaları, önceki özetleri, maskeleri, tanıkları ve toplamları doğrular. `test_boughparity.verify(read('parity_bough'))` aynı kaydı denetler. Yeniden ölçüm için çalışma alanındaki [Mesa kurulumu](LAVASTUDY.md), llvmpipe LLVM 20.1.2, NumPy 2.3.5, Vulkan başlıkları ve yükleyicisi, C++20, glslang 15.2.0 ve spirv-val kullanıldı. Depo kökünden çalıştırın.

```bash
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
export TMPDIR=/workspace/scratch/boughparity
mkdir -p "$TMPDIR"
taskset -c 3 python3 -B boughparity.py --phase bough
taskset -c 3 python3 -B test_boughparity.py
```
