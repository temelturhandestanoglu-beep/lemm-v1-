# Ortak Hızlı 2 ve 3 için hareket düzeltmesi

21 Aralık 2026 · Geliştirme dalı · **Yayın kararı verilmedi**

## İki ek hareket kümesi

[Önceki aday](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/99cf39b61c673d786b0d1430d42c29f4a968e29a) ilk 31 sahnede geçmiş farkını sıfırladı. İlk sekiz ek sahne 256 × 144 SDR girişle denendiğinde tüm ekranda geçmiş renk etkisinin azalması Hızlı 2 için %67,36 ve Hızlı 3 için %81,45 oldu. Her ikisi de %95 sınırının altındaydı. Aynı sahnelerde Gerçek geçişe ortalama uzaklık 0,330935 → 0,358355 ve 4,054469 → 4,060124 olarak arttı. İlk sonuçları aşağıda ayrı tutuyoruz.

Yeni aday kamera hareketini doğrularken iki uzaklıkta vektör tutarlılığı arıyor. Kesirli hareket ayrıca çevrenin yeniden eşleşmesini gerektiriyor. Sıfır vektörlü bölgedeki değişiklikler de hesaba katılıyor. Kenara denk gelen yarım bloklarda güven hesabı gerçek örnek sayısını kullanıyor. Eski renkten etkilenebilecek blokların geçmiş hesabı atlanıyor. Düz renkli alandan taşınan düzeltmeye yerel ışık farkı yalnızca çevrede başka bir yüzey yoksa uygulanıyor.

Sadece ölçekleme, stil ve ön işleme bulunmayan uygun 8 bit SDR yolunda eksik geçişin hesabı, Gerçek geçişin ara görüntüyü sekiz bite yuvarlamasını hesaba katıyor. FP16 ve 10 bit yoluna bu yuvarlama eklenmedi. 2,00 üzerindeki gücü hesaplamak için, tahmin edilen geçiş ile ilk geçiş aynı yönde olduğunda görüntü düzeltmesinin dayandığı fark en fazla 1/255 kadar değişebiliyor. Bu değişim geçmişe yazılmıyor. Güç ayarı, parlaklık ve derinlik sınırları değişmedi.

[İki küme için tekrar komutları ve ölçüm kuralları](../../tests/fast_surface/HOLDOUT.md) · [İlk adayın ana doğrulama çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50803322001)

---

## Önceki adayın 31 sahnedeki sonuçları ve dosya özetleri

21 Aralık 2026 · Önceki 99cf39b kaydının ölçümleri · **Fiziksel GPU ve oyun doğrulaması yok**

Temel [2.2 ana paketinin kaynağı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/0aecc09b881b8f6affc7eed37ff85fecc9399431). Ölçümdeki başlangıç değeri bu sürüme aittir. [Ana sürümün karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/evidence/2.2-ana/README.md) farklı bir referans ve sahne kümesi kullanır. Yüzdeler birbiriyle toplanamaz.

## İz nereden geliyor?

[2.1.17’deki yöntem değişimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/11040b225f85fcdbd77bfaad5394466226b853b8) eski kayıtlı yöntemleri ortak dönüşümlü işleme yöneltiyor. Ekstrapolasyon o karedeki model düzeltmesini güçlendiriyor. Ortak Hızlı, normal karede bir geçişi hesaplıyor ve diğer geçişin renk düzeltmesini hareket vektörüyle önceki kareden taşıyor. İki farklı yüzey sırayla aynı ekran noktasını kapladığında eşleşme hatalı olabiliyor. Örneğin bir karakter yürüyünce arkasından sabit duvar görünüyor. Duvarın hareket vektörü sıfır olsa bile o noktadaki eski düzeltme karaktere ait olabiliyor.

Yanlış düzeltme hem modelin girişine hem birleşik görüntüye ulaşabiliyor. 8 × 8 bloklarda yapılan dengeleme de kısa süreli kalıntıyı yayabiliyor. 3,00 gücü, ikili sonucu ayrıca güçlendiriyor. Gerçek 2 ve 3 her geçişi güncel karede yeniden hesaplıyor. Eğitimli bir modelin kendi geçmişi bunlardan bağımsız olarak etkili olabilir.

## Düzeltme

Hareket vektörlerinin güvenilmez olduğu yerlerde hem modelin geçmiş görüntüsü hem de ekrana taşınan düzeltme yeniden oluşturuluyor. Dengeleme sırasında yeni değişen bir yüzeyin düzeltmesi başka bir bölgenin ortalamasına katılmıyor. Yeni görünen yüzey için aynı renkte, güvenilir ve daha önce ölçülmüş bir bölge aranıyor. Kısa süre önce tahmin edilmiş bir piksel, başka bir yüzeyin renk kaynağı olamıyor. Uygun eş yoksa o karede modelin giriş ve çıkışından renk, kontrast ve yerel ayrıntı değişimi hesaplanıyor. Bu tahmin yalnızca eksik geçişi tamamlıyor. Tahminle ilk kez doldurulan yüzey durduğunda, güncellenmemiş ikinci geçiş ekranda kalmıyor.

Düzeltme hareket bilgisi bulunan ve tam sahne derinliğini kullanmayan ortak Hızlı yoluna ait. Oyun adı denetlenmiyor. [Ölçülen gölgelendiricide](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/99cf39b61c673d786b0d1430d42c29f4a968e29a/third_party/mochizuki/windows/shaders/renodx-fast/il.comp) aynı 16 × 16 bloğun pikselleri 64 örnekten çıkan hesabı paylaşıyor. Yeni model çağrısı veya GPU görüntü tamponu eklenmedi. Gerçek geçişlere, Ekstrapolasyona, görüntü gücünü artıran formüle, XeFG’ye, kuyruk ve gecikme ayarlarına dokunulmadı. Ek komşu okumalarının ve hesabın gerçek GPU maliyeti bilinmiyor.

## İz ve görüntü ayrı ölçüldü

Aynı sahnenin iki kopyasında geçmişteki ön plan renkleri farklı. Ardından girişler tamamen eşitleniyor. Geçmiş sıfırlanmıyor. Çıkışta farklı kalan RGB kanalları eski renkten etkileniyor. Bu test bütün çizgi, titreşim veya bulanıklık biçimlerini ölçmez. Bu yüzden aynı güçteki Gerçek geçişe ortalama mutlak kanal uzaklığı da ölçüldü. Küçük değer bu referansa daha yakındır. Algısal kalite puanı değildir. Her satır iki filtreyi birleştirir. Her sahnenin ayrı ayrı iyileştiği anlamına gelmez.

Aşağıdaki [24 sahnede](../../tests/fast_surface/README.md) iki doğrusal olmayan filtre kullanıldı. 128 × 72, klip başına 14 kare. Sabit sahne denetimi iki güç ve iki filtreyle 13 gradyan ve 13 donmuş doku içerir. [Sürekli hareketteki 7 ek sahne](../../tests/fast_surface/CONTINUOUS.md) kamera dönüşü ve ön plan hareketini birleştirir. 128 × 48, klip başına 18 kare. İki farklı filtrede film eğrisi ve yerel gölge değişimi kullanılır. Bu bölümdeki dört filtre de önceki kareyi doğrudan okumaz. Gerçek RenoDX aşaması yazılımsal Vulkan üzerinde çalıştı. Kare üretimi devre dışıydı.

| Giriş ve sahne | Güç | Tüm ekranda farklı kanal, 2.2 | Aday | Gerçek geçişe uzaklık, 2.2 | Aday |
|---|---:|---:|---:|---:|---:|
| SDR standart | 2,00 | 338.087 | 0 | 0,563465 | 0,418935 |
| SDR standart | 3,00 | 287.939 | 0 | 4,860684 | 4,714521 |
| SDR zor | 2,00 | 315.351 | 0 | 1,486591 | 0,580015 |
| SDR zor | 3,00 | 283.656 | 0 | 6,931728 | 6,398401 |
| SDR sürekli | 2,00 | 22.690 | 0 | 0,359921 | 0,322270 |
| SDR sürekli | 3,00 | 26.407 | 0 | 2,493832 | 2,472226 |
| FP16 standart | 2,00 | 1.451.113 | 0 | 0,367407 | 0,293350 |
| FP16 standart | 3,00 | 875.254 | 0 | 4,187450 | 4,064778 |
| FP16 zor | 2,00 | 1.556.321 | 0 | 1,354811 | 0,435702 |
| FP16 zor | 3,00 | 779.223 | 0 | 7,053847 | 6,430343 |
| FP16 sürekli | 2,00 | 74.770 | 0 | 0,139707 | 0,097192 |
| FP16 sürekli | 3,00 | 83.902 | 0 | 1,995274 | 1,949780 |

Girişlerin eşitlendiği andan itibaren toplam **50.577.408** kanal örneğinde 2.2 ile 6.094.713, adayla 0 fark ölçüldü. Standart ve zor grupların her satırında 4.976.640, sürekli harekette 2.691.072 örnek var. Aynı örnekler üzerinde Ekstrapolasyon ve Gerçek geçiş referanslarında fark görülmedi. İlk dört karede yeni görünen yüzeylerin farkı da ayrıca denetlendi. Standart grupta 316.998, zor grupta 531.780, sürekli harekette 24.162 kanal örneği karşılaştırıldı. SDR ile doğrusal FP16 aktarım eğrileri farklıdır. Her satır kendi tabanıyla karşılaştırılır.

## Sürekli hareket boyunca

Açılan yüzey hatası her karede yeni görünen arka planı kapsar. Zamansal hata aynı noktada Gerçek geçişten sapmanın ardışık kareler arasındaki değişimidir. İki ölçütte de küçük değer daha iyidir.

| Giriş | Güç | Açılan yüzey, 2.2 | Aday | Zamansal hata, 2.2 | Aday |
|---|---:|---:|---:|---:|---:|
| SDR | 2,00 | 0,475930 | 0,318078 | 0,507100 | 0,422242 |
| SDR | 3,00 | 2,533210 | 2,386948 | 0,818661 | 0,716793 |
| FP16 | 2,00 | 0,265983 | 0,093080 | 0,191925 | 0,079000 |
| FP16 | 3,00 | 2,098463 | 1,946347 | 0,484366 | 0,358313 |

## Model girdisindeki geçmiş

[Geçmiş testi](../../tests/fast_surface/HISTORY.md), aynı görüntü çiftlerini iki sentetik filtreye tekrar verir. Bu kez filtreler RenoDX’in model için hazırladığı geçmişi doğrudan okur. Eski görüntünün çıkışa katkısı, iki görüntü arasındaki farka bağlı olarak %0 ile %8 arasında değişir. Her güç ve filtre için 676 çağrı geçmişi okur, 104 başlangıç çağrısı geçmişi kullanmaz.

Bir ara denemede özellikle durgun görünen arka planda aynı renge yakın bir nesne kaybolunca görüntünün uzak bir köşesinde üç kare boyunca küçük bir renk sapması kaldı. İki güçte de 706 yeşil kanal örneğinde fark 1/255 düzeyindeydi. Dengelemeyi kapatmak farkı ortadan kaldırdı. Son değişiklikte dengeleme etkin kaldı. Yakın zamanda onarılan veya güvenilirliğini yitiren uzak bloklar, hareketsiz bölgenin ortalamasına katılmadı.

| Giriş | Güç | Yeni yüzeyde farklı kanal, 2.2 | Aday | Ekranda farklı kanal, 2.2 | Aday | Adayın en yüksek farkı |
|---|---:|---:|---:|---:|---:|---:|
| SDR | 2,00 | 131.295 | 0 | 784.661 | 0 | 0,00000 |
| SDR | 3,00 | 141.588 | 0 | 730.723 | 0 | 0,00000 |
| FP16 | 2,00 | 599.230 | 0 | 3.626.420 | 0 | 0,00000 |
| FP16 | 3,00 | 553.804 | 0 | 2.700.389 | 0 | 0,00000 |

Her satır 848.778 yeni yüzey ve 9.953.280 tam ekran kanal örneği içerir. Bunlar önceki bölümdeki 50.577.408 örneğe eklenmedi. Filtreye verilen ağırlık deneme için seçildi. Eğitimli ağın geçmişten ne kadar etkilendiğini göstermez.

## Diğer kontroller

- İki giriş biçiminde Hızlı 2 ve 3 için 26 sabit görüntüde 2.2 ile bayt düzeyinde eşitlik sağlandı.
- [Duvar, duruş ve ters dönüş](../../tests/fast_reveal.inl) iki filtrede de geçti. Her güç ve filtre için yeni açılan 21.120 kanal örneğindeki eski renk farkı sıfırdı. Hızlı 3 ile Hızlı 2 farklı sonuçlar üretti.
- Daha önce düz duvarın yeni açılan kısmında küçük bir ton sapması vardı. Beşinci karede örnek alınan düzeltme henüz iki kez ölçülmemişti. Ölçülmüş örnek koşulu ve daha geniş arama, denenen duvar testinde bu sapmayı giderdi. [Önceki adayın ölçümleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b18aaa433e54bc83b36d1ac59913b79a31c1c456/evidence/2.2.1-ana/README.md) kaynak geçmişinde korunuyor.
- [Black Flag karşılaştırmasında](../2.1.17/ac-lock.md) iki filtre de 7c08ee4 referansıyla korunan bölgelerde eşleşti. Filtre başına 2.958.336 piksel ve kamera dönüşlerinin iç bölgesinde 50.544 ek piksel karşılaştırıldı. Test için yapay sahneler kullanıldı.
- Yerel kaynak ve paket kilitleri, 2.240 Gerçek ve Hızlı mod dönüşü ve 67.200 güç değişimi geçti. Aşama yönetimi testinde ASan ve UBSan kullanıldı. LSan bu ortamda kapalıydı.
- Vulkan 1.4, Mesa llvmpipe ve LLVM 19.1.7 ile çalışıldı. İki renk işleme çeşidi Vulkan 1.3 hedefiyle derlendi ve SPIR-V doğrulamasından geçti. Kaynak ağacında yeniden derlenen dosyalar deneme dizinindeki dosyalarla bayt düzeyinde aynıydı.

| Dosya | SHA-256 |
|---|---|
| `renodx_il.spv` | `0cc7cea9925a5db8e04fce70808a6c95d47553fae42a24132ff6ab7709fbf02b` |
| `renodx_il_ga.spv` | `9f212cd5258050a3d0f333d18b6b9ef3d979b60f7037365d44c6a1d826754f83` |

## Sınırlar

Bu sonuçlar test edilen hareketlerde ortak Hızlı yolunun eski rengi taşımasını ölçüyor. Eğitimli Mochizuki modeli, Cronos, başka bir oyunun gerçek kareleri, RX 9070 XT, fiziksel GPU süresi, kare üretimi ve giriş gecikmesi ölçülmedi. Oyun içinde görülen toplam izin yüzde kaç azaldığı bilinmiyor. Özellikle bozuk hareket verileri, modelin kendi geçmişi ve kare üretimi ayrıca iz oluşturabilir.
