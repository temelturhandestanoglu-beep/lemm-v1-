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
