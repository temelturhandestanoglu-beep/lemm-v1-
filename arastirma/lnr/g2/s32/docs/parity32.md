# S32 hesap eşliği ve katman katkısı

Ön plan. Kaynak `identity.candidate` ile seçilen LNG2-2, doğrusal Rec.709, tam çözünürlük ve tek kare. Vulkan çevrimdışı çıkarım oyuncusudur. Ölçülen değerler sayısal farklardır. Hız ölçülmez, eğitim ve sınav verisi okunmaz.

1. PyTorch dışa aktarımını bayt düzeyinde doğrula. G2'nin değişmemiş `vk_check` karşılaştırmasını aynı ikililerle kullan. 138 karede şerit sınırı, tek sayı, kenar, sabit değer, karanlık ve hareket testi. Eşikler `configs/thresholds.json` dosyasındaki FP32 p99 ≤ 0,00001 ve en büyük ≤ 0,00005, karma FP16 p99 ≤ 0,002 ve en büyük ≤ 0,008. Tanılar ayrı tutulur.
2. İlk ve ikinci ReLU sonrası özellikler, kırpılmamış Δ, X + Δ ve [0,1] çıktı için ayrıca iki uzun dizi. Tohum 2027, her biri 1.201 adet 5×3 kare. Her 50 karede aynı referans. 601. kareye kadar aynı geçmiş ve aynı güncel RGB. Sonraki girdileri değiştirmek bu öneki etkilememeli. Farklı geçmişte aynı güncel RGB tüm ara tensör ve çıktılarda aynı kalmalı. Aday durumsuzdur, kesme işareti kullanmaz. Eş kodlu sRGB8 giriş ve çıktı ayrıca sınanır. Kod farkı sınırı en fazla 1. Kayan nokta ve kod kararları ayrı kaydedilir.
3. İki uzamsal katmanın merkez dışı ağırlıklarını tek tek ve birlikte sıfırla. Son katmanı tümüyle sıfırlayan kontrol X üretmeli. Aynı adayın geçici varyantlarında parametre sayısı, sıra ve hassasiyet sabit. İki ekleme sırasının ortalama katkısı, etkileşim, en yüksek ve ortalama farklar doğrusal kırpma öncesinde ölçülecek. Bir merkez ve bir ile iki piksel uzaklıkta kontrollü renk darbeleri kullanılır. Tek 3×3 katman kalan varyantta ikinci halka, yalnız merkez kalan varyantta iki halka da merkezi etkileyemez. Tam 5×5 alanı aşan değişimler tümünde etkisiz kalmalı.
4. Örnekler tam boyutlu kararlılık veya canlı kalite sınavı yerine geçmez. Karma FP16 yalnız çarpımları azaltır. Ara depolama ve toplama FP32. Sıfırdan farklı sayısal katkı bir kalite kazancı göstermez. Katman çıkarma eğitim ve gerçek oyun kanıtlarını devralmaz.

## Sonuç ve kapsam

G2 dizininden `python3 s32/lnr.py parity --model g32 --vk` ile çalıştırılır. Vulkan SDK, sürücü ve derlenmiş iki oynatıcı gerekir. Yalnız CPU denetiminde `--vk` çıkarılır ve Vulkan kararı boş kalır. `run(name, vk=True)` JSON uyumlu tek kayıt döndürür. [Ön plan](../evidence/parity32-plan.md), [özet](../evidence/parity32-summary.json) ve [sıkıştırılmış ölçümler](../evidence/parity32.json.gz) aynı eşiklere bağlıdır. Her adayın kendi SHA-256 değeri, kullanılan kaynaklar, derlenmiş programlar ve giriş özetleri kayıtlıdır. İlk beş birim sınaması uygulama eklenmeden önce içe aktarma hatasında kaldı, sonrasında beşi de geçti.

Mesa lavapipe, LLVM 19.1.7, tek yazılım işçisi. S32, N32, L32, fresh, P32, pruned, student8, G32, E32 ve U32 için hesap eşliği, tekrar, nedensellik ve katman kontrolleri geçti. Aşağıdaki üst sınırlar her tensör ve örnekte hesaplanan değerlerin en büyüğüdür. sRGB8 karşılaştırmasında kod girişi önce standart eğriyle doğrusal değere açıldı, çıkışta tek defa aynı eğriyle kodlandı. Her yöntem çifti için aday başına 134.610 kanal değeri sınandı. Canlı oyunda sunum kontrolü ayrıca yapılmalıdır.

| Karşılaştırma | p99 üst sınırı | En büyük fark | Y en büyük fark | En çok sRGB8 kod farkı |
| --- | ---: | ---: | ---: | ---: |
| PyTorch ve C++ CPU | 2,230×10⁻⁷ | 1,431×10⁻⁶ | 1,789×10⁻⁷ | 1 |
| C++ CPU ve Vulkan FP32 | 0 | 0 | 0 | 0 |
| C++ CPU ve karma FP16 | 0,000339 | 0,001133 | 0,000417 | 1 |

G32 karma FP16 farkı en çok 0,000766, nihai görüntüde 0,000216. Tam modelde merkezden 1 ve 2 piksel uzaktaki seçilmiş renk darbeleri merkez çıktısını en çok 0,003213 ve 0,003215 değiştirdi. 3 pikselde değişim sıfır. Sekiz denetim girdisi boyunca komşuluğun ortalama mutlak katkısı ilk katmanda 0,001281 ve ikinci katmanda 0,001028. Katmanlar arası etkileşimin ortalama mutlak büyüklüğü 0,002046. Bunlar görüntü kalitesi puanı veya fiziksel ışık hatası değildir.

Kanal azaltma karşılaştırmasında teorik piksel maliyeti 9C² + 30C MAC. C=32 için 10.176, C=8 için 816. İkinci evrişimde sırasıyla 9.216 ve 576 MAC. OpenGL için giriş kopyası ve ilk aktivasyonun RGBA32F dokularının alt sınırı (4 + 4C) × piksel sayısı bayttır. Bu fark, hesap eşliğini geçen iki adayın aynı göründüğü veya gerçek kartta hızlandığı anlamına gelmez.
