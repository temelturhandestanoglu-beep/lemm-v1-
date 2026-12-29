# İki taraflı koruma çalıştığı halde beyaz şerit kalabiliyor

**Tanı deneyi.** Gerçek Sade V3 ve RenoDX kodunda yapay bir ışık çizgisini ilk çağrıdan dış korumaya kadar izledik. Silver Optimized Quality, oyun ve fiziksel donanım doğrulaması açık. Bu deney bir ürün adayı için kabul sağlamaz.

[Deney](../../tests/lab222/origin223.py) · [Kareler](origin/origin.csv) · [Kimlikler](origin/origin.json)

## Işık nerede arttı?

Original, Sade 2,00, ilk karede koyu yandaki bir piksellik çizginin merkezi (63, 9). Ağın yerini her çağrıda aynı renk düzenlemesini yapan bir shader aldı. Gerçek ağın bu hatayı ürettiği sonucuna varılamaz.

| Gözlenen aşama | Temiz | Işık ekli |
|---|---:|---:|
| İlk çağrı girdisi P0 | 0,15686 | 0,15686 |
| İlk yanıt A0 | 0,16913 | 0,41901 |
| İkinci çağrı girdisi P1 | 0,16913 | 0,41876 |
| İkinci yanıt A1 | 0,18140 | 0,68078 |
| Sade ekran bileşimi | 0,18140 | 0,68078 |
| İki taraflı koruma sonrası | 0,18140 | 0,68078 |

Tablodaki luma, ağın RGBA16F çalışma alanında. Şerit girişte yok. Aynı yere her çağrıda kanallara eklenen 0,25 ilk kez A0'da beliriyor. İkinci çağrı ilk yanıtın düzenlemesini de içeren bir girdi alıyor. İki çağrının birikimi A1'de görülüyor. Sade 3,00'da da bu noktadaki luma 0,68078 kaldı. [pair_strength](../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L569) büyük adımlarda ek kazancı sıfıra indiriyor. Bu örnek Sade 3,00'ın her kenarda Sade 2,00'a eşit olduğunu göstermez.

İlk karede iki çağrı, sonraki üç karede sırasıyla yalnız 1, 0 ve 1 numaralı çağrı yapıldı. Kare 2'de tek çağrının yanıtı 0,41901 iken bileşim 0,68078 verdi. Fark geçmişi kullanan bileşime ait. Bu karede ikinci bir ağ çağrısı yok.

[Daha zayıf şeritte](origin/moderate.csv) (çağrı başına +0,0625) iki güçte de A0 0,23163 ve A1 0,30627 çıktı. Bileşim 2,00'da 0,30627, 3,00'da 0,32472 verdi. Original'da SDR sonuç 78,28 ve 82,49 kod oldu. Çift taraflı seçenek bu merkezdeki iki değeri de değiştirmedi.

## İki taraflı seçenek

[Profile221::Apply](../../OptiScaler/dlssnr/backend/Profile221.h) kabulü, [run_look](../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L1390) kararı ve çıkış pikselleri ayrı denetlendi. Dual açıkken kazançlar 0,55 ve 0,45. [ShapeEdit](../../third_party/mochizuki/windows/shaders/renodx/look_common.hlsli#L188) `min(aD, 0)` ve `min(aM, 0)` ile ayrıntı ve orta bantlardaki kararmayı kaldırıyor. Dolayısıyla koyu izi aydınlatma ile pozitif fazlalığı azaltma farklı sınavlar.

Aşağıdaki değerler SDR çıktı kodu cinsinden, kare 0. Her hücrede aynı profil ve güçte çift taraflı koruma kapalı → açık. İlk üç örnek ışık artışı, sonuncu karartma kontrolü.

| Profil | Sade | Koyu 1 px | Açık 1 px | Koyu 4 px | Karartma |
|---|---:|---:|---:|---:|---:|
| Original | 2,00 | 173,28 → 173,28 | 255,00 → 255,00 | 173,28 → 173,28 | 92,28 → 118,28 |
| Original | 3,00 | 173,28 → 173,28 | 255,00 → 255,00 | 173,28 → 173,28 | 88,28 → 116,21 |
| Balanced Cinema | 2,00 | 58,14 → 58,14 | 199,00 → 199,00 | 58,14 → 58,14 | 116,21 → 125,49 |
| Balanced Cinema | 3,00 | 58,14 → 58,14 | 199,00 → 199,00 | 58,14 → 58,14 | 115,21 → 124,42 |
| Full N | 2,00 | 63,14 → 63,14 | 213,00 → 213,00 | 63,14 → 63,14 | 109,42 → 121,42 |
| Full N | 3,00 | 63,14 → 63,14 | 213,00 → 213,00 | 63,14 → 63,14 | 108,42 → 119,42 |

Üretim yolunda [MochizukiBackend](../../OptiScaler/dlssnr/backend/MochizukiBackend.cpp#L1169) `dualHaloApplied` alanını denetim yapısının kabulünden çıkarıyor. [AmdBridge](../../OptiScaler/dlssnr/amd/AmdBridge.cpp#L1527) ve [Present](../../OptiScaler/dlssnr/amd/PresentExperimental.h#L1612) bu alana göre dış parlak filtresini atlayabiliyor. Bu kapılar kaynakta incelendi. Windows köprüsü bu deneyde çalışmadı.

## Dış filtre

Yalnız çift taraflı kapalıyken aynı SDR çıkışı 2.1.22 paketinden çıkarılan DXBC Surface ve laboratuvarın B, C HLSL denemeleriyle ayrı ayrı işlendi. Original 2,00 ilk karede 1 px koyu çizgi DXBC ile 173,28 → 158,28 kod, 4 px çizgi 173,28 → 173,28. Temiz değer 46,28. İki aday da bu iki merkezde 46,28 verdi. Full N 3,00'da açık çizginin temiz düzeyi 157,49 iken iki aday 158,21 verdi. Dış filtrenin farklı derleyicileri arasında yüzde hesaplanmadı.

## Şerit eklenmese de aydınlanma var

**[Bantsız kontrolde](origin/clean-edge.csv)** Original 2,00 ile Sade sonucu 0,612425 iken açık yüzeyin ilk pikseli çift taraflı koruma sonrasında 0,620830 oldu. Aynı yerde SDR kodu 156,28 → 158,28 çıktı. Görüntüde pozitif bir düzenleme yapılırken bile ayrıştırılan bantlar negatif olabiliyor. Bu düzende uygunsuz aydınlatma doğrudan look aşamasında yeniden üretildi.

[Deneysel sınır](../../tests/lab222/look_cap223.py) yalnız geçici look_compose kopyasında karartma telafisini, koruma öncesi ton ve ayrıntı toplamı negatifse sıfıra kadar sınırladı. Toplam zaten pozitifse ek aydınlatmayı önledi. Aşağıda bütün kare ve güçlerde aynı girdide **yalnız çift taraflı seçeneği açmanın** eklediği en yüksek SDR luma farkı var. Enjeksiyonlu testlerin üç pozitif bölgesi birlikte tarandı. Eksi yöndeki kontrol ayrı tutuldu.

| Profil | Şeritsiz | +0,0625 | +0,25 | Sınırla üç tepe |
|---|---:|---:|---:|---:|
| Original | 3,0000 | 7,0000 | 16,8556 | 0 |
| Balanced Cinema | 2,0722 | 5,2848 | 8,0000 | 0 |
| Full N | 3,0000 | 7,2126 | 12,0000 | 0 |

Şeritsiz deneyde aynı profilin çift taraflı kapalı çıktısı yalnız seçeneğin eklediği aydınlanmayı ayırmak için karşılaştırma oldu. Eski çıktıda parlak tarafta 6–8 piksel değişti. Sınırla 24 karenin tamamında fark RGB düzeyinde sıfır. Karartma kontrolünün merkez pikseli korundu. Çevresinde değişiklik görüldü. Örneğin Full N 3,00, +0,25 koşulunda eksi kontrol alanındaki en yüksek kaldırma 14 → 12 kod oldu.

![Bantsız temiz kenar ve yükselme](origin/cap.png)

**[Enjeksiyon sınavında başarısız.](origin/cap.csv)** Hedef bu kez eş ayarlı eski çift taraflı açık temiz kare. Şeritte korumadan önce eklenen ışık kalıyor. 144 pozitif bölge/kare çiftinin tümünde H(K)/H(B) ve E(K)/E(B) 0,10 sınırını aştı. En yüksek H oranı 0,94717 (Original 3,00, 4 px, +0,25, kare 0), en yüksek E oranı 1,54156 (Balanced Cinema 2,00, koyu 1 px, +0,0625, kare 0). Eski temiz hedefe göre bölge başına 144 piksele kadar yeni eksi sapma çıktı. Bu sınır ürüne alınmadı.

## Bağımsız şeritsiz sınama

[792319, üç ayrı sahne](origin/hold.json) için konumlar, eğimler, renkler ve iki malzemeye uygulanan küçük RGB düzenlemeleri yeniden üretildi. Eğik sınır, ters açık-koyu yerleşimi ve eğri sınır kullanıldı. Her sahne yeni durumla başladı. İki bağımsız çalıştırma bit düzeyinde tekrarlandı. Bu sınamada yalnız look sınırı denendi, sonuçlardan sonra ayar yapılmadı.

| Profil | Eski korumanın eklediği en yüksek luma, 2,00 | 3,00 | Sınırla iki tepe |
|---|---:|---:|---:|
| Original | 5,0000 | 6,0000 | 0 |
| Balanced Cinema | 4,0000 | 4,7874 | 0 |
| Full N | 5,0000 | 5,8596 | 0 |

[72 kare eşinin](origin/hold.csv) tümünde H(B) sıfırdan büyük. Sınırla H, D, E ve RGB farkı sıfır. Buradaki B, çift taraflı açık eski kod. Kıyas noktası aynı profil ve güçte koruma kapalı çıkış. Ölçüm yalnız korumanın eklediği farkı ayırır. Gerçek bir oyunun temiz hedefini veya önceki aşamada oluşan şeridin giderildiğini kanıtlamaz.

## Nasıl tekrar edilir?

```sh
for t in origin223 origin_detail223 look_cap223 hold_look223; do
    python3 -B tests/lab222/$t.py evidence/2.1.23/origin || exit 1
done
```

* [RenoDX karşılaştırması](../../tests/compare218.sh) ve [Surface deneyi](../../tests/lab222/edge_vk223.py) bağımlılıkları, NumPy ve Matplotlib gerekir. [Ek doz](../../tests/lab222/origin_detail223.py), [sınır](origin/cap.json) ve [bağımsız deneme](../../tests/lab222/hold_look223.py) için aynı RenoDX derlemesi yeniden kullanıldı. Yukarıdaki komutlar ayrı derler. [Ek doz kimlikleri](origin/detail.json) ve ilk yakalamaların SHA-256 değerleri karşılaştırıldı. `LEMMY_222_ZIP` doğrulanmış arşivi göstermeli. Linux, Vulkan llvmpipe, doğrulama ve eşzamanlama denetimi. Çalıştırmadan önce araç 63312fbb ile çekirdek, shader, profil ve dayandığı eski test dosyalarının eşitliğini denetler.
* 128×72 tam etkin alan. Sabit kamera, sıfır jitter ve hareket (RG16F), derinlik ve ayrı pozlama yok. Ana deneyde giriş RGBA8 SDR, RGB 40 ve 150, sınır x=64. Her iki koşulda da her çağrıda RGB'ye (4, 3, 2)/256 eklendi. İşaretli koşulda, tepeden aşağı 18 satırlık dört alanda sırasıyla x=63, x=64 ve x=60…63'e +0,25, son alanda x=64'e −0,125 eklendi. Her yanıtta değerler [0,1] aralığına sınırlı. Her örnek alanın orta satırından alındı. Profil gücü 1,00. Cilt seçeneği kapalı.
* Ana deneyin bağımsız kontrolü her diziye yeni bir Stage ile başladı. Geçici teşhis kopyasında yalnız okuma ve doğrulama eklendi. Bu yürütümler her dizinin ilk karesinde geçmişi sıfırladı. Çağrı sırası, girişler, kaynak ve son RGB kontrolle bit düzeyinde eşleşti. İki bağımsız teşhis yürütümünün ara değerleri de aynıydı. Sınır denemesinde tek değişen shader look_compose. Eski derleme özeti eşleşti. Sınır etkinleştirilince eşlenik çağrı girdisi, yanıtı ve Sade bileşimi aynı kaldı. Çift taraflı kapalı sonuç değişmedi. Testteki bekleme ve geri okumalar üründe yok.
* CSV’de profil 0/1/2 sırasıyla Original, Balanced Cinema ve Full N. `clean` ve `inj` aynı karede eşlenik girişler. `P` ve `A` numaraları çağrı yuvasını, `Sade` bileşimi, `look` profil sonrasını gösterir. `F` ve `U` sırasıyla SDR giriş ve çözülmüş RenoDX çıkışı. Örnekler Rec.709 katsayılı luma. SDR kod alanında H, D ve E aynı koşulun temiz U çıktısına göre 0…1 ölçeğinde her 18×128 alanın toplamları. `cleanChanges` temiz kontrolde değişen RGB piksel sayısı. Alan sınırı yakınında filtre diğer alandan örnek alabilir.
* Sentetik ve sabit geometriler. Ayrıntı yarıçapı çözünürlükle değişir. HDR, gerçek hareket, HUD, #503, Boiling, FSR, OpenSR ve FG bu ölçüme dahil değil. Ölçümlerin oyunlara aktarılabilirliği doğrulanmadı.
