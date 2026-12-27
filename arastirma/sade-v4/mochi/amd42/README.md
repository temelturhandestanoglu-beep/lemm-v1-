# AMDNR kaynak denetimi ve 2,00 artım deneyi

**Karar** — Görünen yüzey değiştiğinde veya hareket yönü güvenilir biçimde ayrıştığında geçmişi sorgulamak yararlı olabilir. Tek başına silüet sınırı ince renkli ayrıntıya, nötr ışık varsayımı renk değiştiren ışığa zarar verdi. Birleşik kuralı ürün için önermiyorum. Sonuçlar yalnız yapay çiftlerden geliyor.

## Hangi sürüm görüldü?

[AMDNR](https://github.com/3zwr1/AMD-NR---OptiScaler) bağımsız bir topluluk projesi. [Proje açıklaması](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/ebad44824d06bfd22fd45c4532cd96548f6827c7/README.md#L31-L34) AMD ile ilişkisini belirtiyor. GitHub'daki tarihsel kaynak, [herkese açık çatalla](https://github.com/nick24051998/AMD-NR---OptiScaler/tree/d8b9b537186c520f3eab340d8715b7989d053cc5) aynı kimlik üzerinden asıl depodan doğrulandı. [Eski README](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/README.md#L3) başlığında 0.3.5.8R Public View yazarken [kaynak sürüm tanımı](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/resource.h#L38) 0.3.4.2. Bu nedenle aşağıdaki algoritmaların dayanağı o tarihsel dosyalardır. [Dosya kimlikleri ve satırlar](sources.json) ayrı kayıtlı.

[İncelenen güncel dal](https://github.com/3zwr1/AMD-NR---OptiScaler/tree/ebad44824d06bfd22fd45c4532cd96548f6827c7) ile [Windows 0.3.5.8.32 etiketi](https://github.com/3zwr1/AMD-NR---OptiScaler/tree/c83e94f2e3a35272678a7a47f652e2025ebf4873) ağaçlarında bu uygulama kaynakları yok. [Özellik listesi](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/ebad44824d06bfd22fd45c4532cd96548f6827c7/README.md#L66) Silhouette Halo Guard ve çok geçişli Chained History adlarını, [SSS](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/ebad44824d06bfd22fd45c4532cd96548f6827c7/docs/FAQ.md#L32-L34) seçenekleri bildiriyor. Bunlardan güncel formül çıkmıyor. [Yasal not](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/ebad44824d06bfd22fd45c4532cd96548f6827c7/Licenses/AMDNR_NOTICE.txt#L148-L150) üç koruma başlığının adını veriyor. Bunlar tarihsel ağaçta da görünmüyor. Kaynak yayını için [README](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/ebad44824d06bfd22fd45c4532cd96548f6827c7/README.md#L143) 0.3.6, [bildirim](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/ebad44824d06bfd22fd45c4532cd96548f6827c7/Licenses/AMDNR_NOTICE.txt#L365) 0.5.0 diyor. Bu bilgilerden bir teslim tarihi çıkarılamaz.

## Uygulamadaki ayrımlar

* **Geçmişin geçerliliği.** [TemporalStability.h 1578–1599](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/TemporalStability.h#L1578-L1599) ton eşlenmiş önceki komşuluk ortalamasından taşınan düzenlemeyi çıkarır. Gürültü, ışıklılık tabanı ve yerel renk açıklığıyla ölçeklenen fark ile göreli derinlik farkını ayrı hesaplar. Derinlik toleransı en az 0,0015, iki derinliğin büyüğünün %5'i ve yerel yayılımın %75'i arasındaki en büyük değerdir. Bu daldaki [özellik sınıfı](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/TemporalStability.h#L1608-L1625) [üç ağırlığın hesabını](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/TemporalStability.h#L1698-L1706) besler. Her yol aynı testi uygulamaz.
* **Piksel güveni.** [AmdPreSr.cpp 154–199](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/AmdPreSr.cpp#L154-L199) özgün pikselle düşük çözünürlüklü tabanın çift doğrusal karşılığını karşılaştırır. En büyük göreli RGB uyumsuzluğu 0,15 ile 0,75 arasında güveni azaltır. Düzeltmeye tek çarpan uygulanır. Burada önceki kare okunmaz. Bunu doğrudan zamansal güven diye yorumlamak hatalı olur.
* **Hareket tutarlılığı.** [Önceki vektör boyu](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/TemporalStability.h#L641-L652) taşınan adreste ölçülür. Güncel hız 1 pikselin üzerindeyse kısalmaya dayalı ayrışma, hızın 20 piksele oranının küpüyle ağırlıklandırılır ve doygunlaştırılır. Aynı boydaki ters yön bu sinyali tetiklemez. [Diğer dal](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/TemporalStability.h#L1148-L1187) iki piksel ötede dört yönde en büyük vektör farkını kullanır. Fark 2 piksele ulaşınca güven sıfırdır. Birlikte yanlış hareket eden bölge yine kaçabilir.
* **Zincir.** [Interleave.h 53–74](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/Interleave.h#L53-L74) taşınmış adresten hareket biriktirir ve model karesinde birikimi sıfırlar. [LmxxfBackend.cpp 301–310](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/lmxxf/LmxxfBackend.cpp#L301-L310) iki adımda ikinci hareketi birinci adımın hedefinde örnekler. [3188–3198](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/lmxxf/LmxxfBackend.cpp#L3188-L3198) ve [3229](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/lmxxf/LmxxfBackend.cpp#L3229) yanıt, sıfırlama ve aralıkla geçmişin korunmasını belirler. Bu iki somut yol güncel çok geçişli Chained History'nin içeriğini kesinleştirmez.
* **Hale.** [Menü](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/menu/NeuralLook.cpp#L1011-L1012) ve [varsayılan değer](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/Config.h#L770) ayar katmanıdır. [Köprü](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/AmdBridge.cpp#L955), [parametre](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/AmdPreSr.cpp#L4038) ve [AmdLookShader.h 34–64](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/amd/AmdLookShader.h#L34-L64) zincirinde yerel ışıklılık açıklığıyla parlaklık ekine sınır konur. Ayrı bir [derinlik koruması](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/lmxxf/LmxxfBackend.cpp#L457-L466) dört komşuya göre artımı küçültür ve [ham ağ modunda kapanır](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/lmxxf/LmxxfBackend.cpp#L2627). [2762–2780](https://github.com/3zwr1/AMD-NR---OptiScaler/blob/d8b9b537186c520f3eab340d8715b7989d053cc5/main/AMDNR-source/optiscaler/dlssnr/lmxxf/LmxxfBackend.cpp#L2762-L2780) önemli bir zaman ayrımı gösterir. Edit accumulation önceki karenin artımı için önceki derinliği, Classic carry güncel derinliği kullanır. Yüzeyin yeri değişiyorsa yanlış zamandan alınan sınır bir kare kayar.

## Sade'ye aktarım sınırı

Sade'de [vektör denetimi](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1831-L1872), [renk kutusu, derinlik ve geçersiz hareket](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1887-L1908) var. Derinlik denetimi önceki 2×2 çevrenin en yakın örneğini açılma yönünde değerlendirir. [Hareket bileşimi](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il_mv.comp#L33-L41) de mevcut. [Çağrı](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2747-L2749) taze geçmiş seçimine bağlı. Bayrakları görmeden tüm yolları açık sayamayız. Araştırma tarafında [Aralık](../two/display.glsl#L12-L48) aynı yuvadaki değişim ve güvenle geçmişi ağırlıklandırır, [Çift Eksen](../two/next/cifteksen.glsl) dört komşudan destek arar. Bir sonraki anlamlı denetim artımı, derinliği ve rehberi aynı zaman ve konuma bağlamak. Çizgide geçerli ayrıntıyı kısan bir sınır güvenli varsayılamaz.

## Sayısal sınama

[Ön tanım](PLAN.md) ve [kayıt](results.json) 13 olayın her birinde 1.024 çiftin iki yuvasını içerir. Her çiftte gerçek artımlar `u+d` ve `u−d`. F gözlenen, S karşı yuvadaki güncel katkıdır. Temiz toplam `F+S`. Sağlam geçmiş H, S'ye en çok yarım kod gürültü eklenerek, yanlış geçmiş başka bir artımdan kurulmuştur. Algoritma S'yi görmez. Kestirim `2F+c(H−F)` olur. Bu nedenle H reddedilince kalan hatanın yönü yuvayla değişir, büyüklüğü `2‖d‖` olur. Çarpanların toplamını korumak yerel etkiyi garanti etmez.

[Bağımsız GLSL](gate42.comp) ile [NumPy hesabı](gate42.py) aynı giriş tarifini kullanır. 12 adet vec4 içinde iki olası adresteki örnekler, geçerlilik, kamera ivmesi, dört komşu hareketi, yerel nötr ışık farkı, derinlik kenarı ve komşu artım desteği verilir. İki adımlı kol doğru bileşik adresteki örneğin önceden bulunduğunu varsayar. Gerçek yeniden izdüşüm, örnekleme ve bellek maliyeti ölçülmedi. Yeni sinyaller gerçek uygulamada ek okuma veya saklama gerektirebilir.

| POLICY | Kural |
|---|---|
| 0 | Tek adres ve girdi güveni. Geçersiz hareket, örnek veya yaş varsa c sıfır. |
| 1 | Nötr ışık çıkarıldıktan sonra mutlak en büyük kanal farkı 2–10 kod, göreli doğrusal derinlik farkı %1–5 arasında güven yumuşakça azalır. |
| 2 | Kamera ivmesinden arındırılmış yön değişimi ile her eksende iki komşudan yakın olanının hareket farkı alınır. Bunların en büyüğü 0,5–2 piksel aralığında güveni azaltır. |
| 3 | İki karelik aralıkta iki adımı da geçerli olan bileşik adresi kullanır. Kopuk zinciri reddeder. |
| 4 | Tam kenar desteğinde yalnız H−F vektörünün en büyük bileşenini komşu artım farkı büyüklüğü artı bir kodla sınırlar. |
| 5 | Önce adresi seçer, sonra 1, 2 ve 4'ün çarpanlarını birlikte uygular. |

Ham toplam hatasının kanal başına RMS değeri RGB kod birimindedir. İki yuva da dahildir. Buradaki kontrol sentetik tek adres hesabıdır. V3, gerçek model, sürücü veya oyun çalıştırılmadı.

| Olay | Kontrol | Yüzey | Hareket | Zincir | Kenar | Birlikte |
|---|---:|---:|---:|---:|---:|---:|
| Sabit | 0,354 | 0,354 | 0,354 | 0,354 | 0,354 | 0,354 |
| Nötr ışık | 0,354 | 0,354 | 0,354 | 0,354 | 0,354 | 0,354 |
| Farklı yüzey | 14,576 | 6,012 | 14,576 | 14,576 | 14,576 | 6,012 |
| Derinlik | 14,645 | 5,902 | 14,645 | 14,645 | 14,645 | 5,902 |
| Ters yön | 14,809 | 14,809 | 5,817 | 14,809 | 14,809 | 5,817 |
| Ortak fren | 0,354 | 0,354 | 0,354 | 0,354 | 0,354 | 0,354 |
| Örtücü kıyısı | 14,636 | 14,636 | 5,922 | 14,636 | 8,317 | 5,922 |
| İki adım | 14,676 | 8,460 | 14,676 | 0,353 | 14,676 | 0,353 |
| Kopuk zincir | 14,517 | 8,325 | 14,517 | 5,857 | 14,517 | 5,857 |
| Vektör eksik | 5,935 | 5,935 | 5,935 | 5,935 | 5,935 | 5,935 |
| Gerçek ince detay | 0,357 | 0,357 | 0,357 | 0,357 | 11,567 | 11,567 |
| Görünüşü aynı yüzey | 14,618 | 14,618 | 14,618 | 14,618 | 14,618 | 14,618 |
| Renkli ışık | 0,352 | 4,991 | 0,352 | 0,352 | 0,352 | 4,991 |

RGB8 karşılaştırması önce FP16'ya yuvarlar, sonra 255 ile çift duyarlıkta çarpar ve en yakın çift kurallı tamsayıya yuvarlar. Kayıttaki better ve worse en büyük mutlak kanal hatası küçülen ve büyüyen örnekleri sayar. Ters yönde 1.904 örnek kazandı, 113 örnek kaybetti. İnce detayda 2.048 örneğin 2.018'i geriledi, renk farkı RMS değeri 0,64'ten 15,29'a çıktı. Aynı koşulda artım RMS oranı 1,29 olsa bile 83 yerel örnekte büyüklük yarının altında, 91'inde hedefle skaler çarpım negatif. Renkli ışıkta 2.044 kayıp var. Aynı görünüşlü farklı yüzeyde 408 ters yön ve 38 kod tepe hata kaldı. İki adım kazanımı doğru ikinci örneğin verildiği ideal duruma özgü. Bu dağılımlardan oyun sıklığı, zamansal iz, çalışma hızı veya genel üstünlük çıkarılamaz.

## Tekrar

Bu dizinde Python 3 ve NumPy ile ilk iki komut CPU kaydını doğrular. Son komut ayrıca altı SPIR-V dosyasını geçici dizinde derler ve doğrular. Derleyici ve araç sürümleri kayıttadır. Çalıştırma ve GPU eşliği sınanmadı.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 0 nice -n 16 python3 -B -m unittest test_gate42.py
taskset -c 0 nice -n 16 python3 -B gate42.py
taskset -c 0 nice -n 16 python3 -B gate42.py --compile
```
