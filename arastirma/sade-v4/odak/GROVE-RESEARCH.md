# Araştırma notu · Bir merkezin geçmişini komşularından ayırmak

[Önceki incelemeler](RESEARCH.md) · [19. seri](GROVE.md) · [20. seri için sabit girdiler](CANOPY-SCENE.md)

## Erişilebilir kaynaklar

- NVIDIA [Real-Time Denoisers, girişler](https://github.com/NVIDIA-RTX/NRD#inputs), README v4.18.1, dosya nesnesi `725181d543f9b53ce19deaa2e58a78031282472e`, özellikle 436–464. Geçmiş konumun güncel konum ve hareketin toplamıyla bulunduğu gösteriliyor. İki boyutlu hareket, bakış yönündeki derinlik değişimini vermez. 2,5 boyutlu örnekte üçüncü bileşen önceki ve güncel görüş derinliklerinin farkıdır. Normal kodlaması ve malzeme kimliği uygun olduğunda farklı malzemeler birbirinden ayrılabilir. Doğrudan aydınlatma için malzeme katkısını ayırma motor girdileri gerektirir. NRD’nin burada tarif ettiği gürültü gidericilerden Sade veya DLSS’nin kapalı işlem adımları çıkarsanamaz.
- [Temporally Adaptive Shading Reuse for Real-Time Rendering and Virtual Reality](https://dl.acm.org/doi/10.1145/3446790), özellikle §6.1 ve Şekil 15. TARC piksel başına geçmiş verilerini iki tampon arasında taşır. Örneğin yeniden kullanıldığı anın kalıcı sonuçları var. Buradan aldığımız deney fikri aynı geçişi iki başlangıç fazında ölçmek, yeniden kullanılabilen veriyle geometrik olarak doğru veriyi ayrı saymak ve geciken tepkiyi ilk kare ortalamasında kaybetmemek.
- [Multi-Layer Reservoir Splatting for Temporal Reuse under Disocclusion](https://dl.acm.org/doi/10.1145/3799902.3811232) başlığının işaret ettiği ayrı görünürlük katmanları Ridge ve Canopy için bir araştırma sorusu veriyor. Örtülen duvarın gerçek rengi saklanmamışsa öndeki renkli nesneden tek bir geçmiş örneği taşımak ne kadar bilgi kaybediyor? Yalnız erişilebilen giriş incelendi. Makalenin yöntemini yeniden üretme veya hızına ilişkin bir iddia yok.

## Burada ölçülebilenler

[Üretilen kaynakta](groveshader.py) `DepthIn`, `DepthCur` ve `DepthPrev` seçenekli. Ana bilgisayarın `third_party/mochizuki/windows/src/core/nr_renodx.cpp` dosyasında derinlik seçimi ve kaynak kullanılabilirliği koşulları var. `flags & 512` etkin olduğunda geçmişin 2 × 2 yakınlık denetimi güven hesabına katılabiliyor. Görüş uzayında gerçek derinlik farkı, albedo, malzeme kimliği ve normal tamponunu her oyunda var sayamayız. Hiçbir oyun ayarını değiştirmedik.

Sabit kaynakta `wide = smoothstep(0.02, 0.25, area)`, `some = mix(wide, 1, used)`, `gap = clamp(1−some, 0, 1)`. Birim aralıkta bu çarpım (1−wide)(1−used). Merkez kullanılabilirse used = 1. Merkez kullanılamazken çevre alanı 0,25 veya üzerindeyse wide = 1. Her iki durumda da gap = 0. Dolayısıyla sıfır boşluk, merkezde geçerli geçmiş olduğunu kanıtlamıyor. İlk durum ile ikincisini aynı ele alan bir formülün ışıkta verdiği iyileşmenin karakter arkasında görülmesi gerekmiyor.

Buna karşılık [CPU vekilinde](grovemodel.py) gap = 1−güven, geçmiş kullanımı güven ≥ 0,999 varsayımıyla sınanıyor. Sıfır güven için ikinci durum bu tek değişkenle ifade edilemiyor. [Işık izi](GAPTRACE.md) ve Ridge karşılaştırmalarını ayrı yorumlamak gerekiyor. Sonraki deneyde yeni okuma eklemeden mevcut `v4_valid`, `g_new`, `g_used`, `v4_change` ve yerel geçişin birlikte dağılımı gözlenmeli. Tek başına bir güven eşiğine göre rengi taşımak [sabit giriş sınavında](SUMSHIFT.md) yeni adımlar doğurdu.

## İki ayırıcı sınav

1. Geçerli merkezin aynı konumda kaldığı bir ışık değişimi ile hareket sonucu ilk kez açılan bir merkez. Ortalamaları eşit olsa bile ilk altı karedeki etkinlik, renk ve sürüklenme ayrı ölçülmeli.
2. Canopy’de kamera hareketi ve gölge sabitken yalnız ince geometri rengi değişiyor. Güncel merkez ve yakın çevresi birebir eşleşen alt kümede üç geçişli hedefi de sınamak, geçmişten taşınan rengi güncel gerçek değişimden ayırmayı sağlıyor. Girdi maskesi tek başına çıktı hedefinin eşit olduğunu göstermiyor.
