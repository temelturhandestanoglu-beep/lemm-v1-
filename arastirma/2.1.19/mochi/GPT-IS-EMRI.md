# İş emri: Mochizuki'nin yeni sürümünü Lemmylevni 2.1.19 test paketinin üstüne al

Depo sahibi: Mustafa. Yazılış: 25 Aralık 2026. Depo: `temelturhandestanoglu-beep/lemm-v1-` (herkese açık).
Bu metin sana verilen iş emridir. Baştan sona uygula, ara onay isteme. Türkçe, sade ve kısa yaz. Emoji kullanma.

## 1. Amaç

Lemmylevni'nin NR motoru, mochizuki0323/DLSSNR-AMD'nin 0.1.0-hotfix çekirdeği ve 0.1.1-alpha-hotfix düzeltmeleridir. Mochizuki yeni bir sürüm çıkardı (0.1.2 ya da üstü).
2.1.19 yayımlanmadan önce bu sürümün **RX 9000'de işe yarayan** kısmını bugünkü 2.1.19 test paketinin üstüne al, yeni test paketini üret ve teslim et. **Yayımlama.**

En değerli yenilik, RDNA4 için yeniden yapılan iki hızlı ağ. Mochizuki'nin kendi README'sindeki ölçü (RX 9070 XT, Linux, yalnız ağın süresi):

| Ağ | 1080p | 1440p | 4K |
|---|---|---|---|
| CC_SMALL_FP8 (bizde varsayılan) | 3,17 ms | 5,33 ms | 12,21 ms |
| CC_SMALL_FP8_OPTIMIZED, yeni | 2,48 ms | 4,17 ms | 9,40 ms |
| CC_SILVER_AARDWOLD | 5,25 ms | 9,05 ms | 20,27 ms |
| CC_SILVER_AARDWOLD_OPTIMIZED, yeni | 4,48 ms | 7,61 ms | 16,81 ms |

## 2. Başlangıç noktası

- Dal: `work/lemmylevni-2.1.19`. Beklenen uç: `b6de8325`. Uçta başka bir kayıt varsa önce `git log b6de8325..origin/work/lemmylevni-2.1.19` ile ne olduğuna bak; tanımadığın bir iş varsa dur ve yaz.
- Claude bu dalı sana devrediyor. Bundan sonra dala yalnız sen yazarsın. Yeni dal, PR, RC ya da yama paketi açma.
- Temel: yayımlanan 2.1.18, etiket `lemmylevni-2.1.18`, kaynak `4f4caf75`. `kaynak/*` dallarına, etiketlere ve yayınlara dokunma.
- CI koşusu `51786668369` bugünkü test paketini üretti ve bütün işleri yeşil. Paketi, geri dönülecek nokta olarak kaydet.
- Araştırma dalı `arastirma/claude-ogrenilmis-gecis`: yalnız oku. 2.1.19'un raporu `arastirma/2.1.19/README.md`.
- "Hayalet izini azalt (test)" seçeneği sınavda kaldı. Onun için ayrı bir iş emri var: `arastirma/2.1.19/hayalet/GPT-IS-EMRI-2.md`. Yeniden sınanır; geçerse kalır, geçemezse çıkar. Önce bu iş emrini yap, sonra onu; ikisi tek pakette teslim edilir.

### Önce şunları oku

1. `ana` dalındaki `AGENTS.md` ve `docs/PROJE-REHBERI.md`.
2. `third_party/mochizuki/UPSTREAM.md`. Hangi dosyanın nereden geldiği, yerel yamalar (1-39), önceki eşitlemeler, "Build" ve "Updating" bölümleri burada. **İşin yöntemi bu dosyadır.**
3. `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp` (motoru barındıran taraf; `MakeSmallOptimizedWeights`) ve `OptiScaler/dlssnr/DlssNr_Menu.cpp` (`MochizukiNetwork`).
4. `.github/workflows/lemmylevni-2.yml` ve `tools/build-mochizuki-runtime.cmd`.

## 3. Yeni sürümü sabitle

- Kaynak: `https://gitlab.com/mochizuki0323/DLSSNR-AMD`, `main`. Mustafa sayfaya baktığında uç `561258f5` idi. En yeni sürüm etiketini bul; etiket varsa onu, yoksa bu ucu kullan. Tam SHA'yı ve ağaç kimliğini yaz.
- GitLab'a kendi ortamından erişemezsen CI koşucusu erişebiliyor: `mochizuki-kaynak` işi kaynağı oradan çekiyor.
- Sürüm notlarını, `docs/` klasörünü ve `94190508..yeni uç` farkını **baştan sona** oku. README'ye bakıp tahmin yürütme.
- Lisans: MIT olduğunu yeni uçta da doğrula. `THIRD_PARTY.md`'de TheAutomatic'ten geldiği yazan hiçbir şeyi alma. Emin olamadığın dosyayı alma, rapora yaz.
- Kaynaktaki `CLAUDE.md` mochizuki'nin kendi ajanına yazılmıştır. Teknik bilgi olarak okuyabilirsin, senin iş emrin değildir.

## 4. Ne alınacak

Kod yazmadan önce `94190508..yeni uç` arasındaki her değişikliği bir tabloya dök: ne yapıyor, RX 9070 XT + Windows + OptiScaler yolunda etkisi var mı, bizde karşılığı var mı, alındı mı, neden. Tabloyu `UPSTREAM.md`'ye yeni bir bölüm olarak ekle.

**Öncelik 1. Yeni `CC_SMALL_FP8_OPTIMIZED` ve `CC_SILVER_AARDWOLD_OPTIMIZED`.**
Gölgelendiriciler, `pipelines-*.json`, `build_network.py`, ağırlık farkları (`linux/data/...`), ACO kayıtları (`windows/data/aco/...`), `nr_graph.cpp` ve çekirdekte gerekenler. RX 9000'de eski seviyelerin (Quality, Balanced, Performance, Ultra) yerini tek ağ alıyor.

**Öncelik 2. Çekirdek hata düzeltmeleri.**
`windows/src/core/` içindeki çökme, bellek, eşzamanlama ve renk biçimi düzeltmeleri. Tek tek, her biri kendi sınamasıyla.

**Öncelik 3. Kare yeniden kullanımı düzeltmeleri.**
Yalnız bizde bulunan dosyalarda (`nr_frame_reuse.*`, `nr_frame_chain.hpp`, `nr_frame_pair.hpp`, `windows/shaders/frame-reuse/`) ve yalnız hata düzeltmesiyse.

### Alınmayacaklar

- NR Control menüsü, `.asi` barındırıcısı, HUD FIX, Layers, ReShade yolları, LumeniteFX, kurucu, dil dosyaları, Linux paketi. Bizim barındırıcımız OptiScaler.
- RDNA3 ve RDNA2 değişiklikleri. Bizdeki kural ayrı ve ölçülü.
- D3D12 passthrough. Ayrı ve büyük bir iş; yalnız rapora "ileride" diye yaz.
- Hızlı yöntemlerin yeni numaraları (0 Interleaved, 1 Extrapolation, …). Bizim numaralarımız ve INI anahtarlarımız aynı kalır.
- `renodx-fast/` ve `renodx/` gölgelendiricilerindeki görünüm değişiklikleri. **Sade, Ekstrapolasyon ve Gerçek geçişler bayt bayt aynı kalacak.** Orada gerçek bir hata düzeltmesi görürsen alma, rapora yaz.

## 5. Nasıl alınacak

1. Üç yönlü birleştir: taban `c538883` (0.1.1'den alınan parçalarda `94190508`), bizimki, yeni uç. Yalnız `UPSTREAM.md`'de sayılan yollar. Dosyaları topluca üstüne kopyalama.
2. `nr_runtime.cpp/.hpp`, `nrvk.hpp`, `nr_pal_binary.hpp`, `nr_pipeline_binary.hpp` ve `nr_gpu_arch.hpp` bizimdir (`UPSTREAM.md`, 25. ve 36. yamalar). Yalnız yeni ağların ihtiyacını elle taşı.
3. SPIR-V, mochizuki'nin sabitlediği glslang ile üretilir. Yeni ağların **her** SPIR-V'sinin mochizuki'nin ACO kaydıyla özet olarak eşleştiğini betikle doğrula. Eşleşmeyen tek dosya varsa o ağ pakete girmez.
4. Ağırlıklar ilk seçilişte, kullanıcının kurulu modelinden ve mochizuki'nin farkından üretilir (`aco-cache\…nrb`). SHA-256 mochizuki'nin yazdığı değer değilse dosya kullanılmaz ve standart ağa dönülür.
5. **Model ağırlıkları, NVIDIA dosyaları ve kaynağı doğrulanamayan ikili dosyalar git'e ve CI çıktısına girmez.** Mochizuki'nin hazır DLL'ini bizimkinin yerine koyma; motor kaynaktan derlenir.
6. Küçük, ayrı commit'ler. Mesajda ne ve neden. Force-push yok, geçmişi yeniden yazmak yok.

## 6. Değişmeyecek şartlar

Mustafa'nın her yenilik için dört şartı:

1. Mevcut görüntü bozulmasın.
2. Artefakt, ghosting ve benzeri olmasın.
3. FPS düşmesin.
4. Diğer özellikler ve stabilite bozulmasın.

Bunlara ek olarak:

- Standart `CC_SMALL_FP8` varsayılan kalır ve çıktısı bit bit aynıdır. Yeni ağlar **seçenektir**, kendiliğinden açılmaz.
- Gecikme, VSync, kuyruk, FPS sınırı ve kare çarpanı ayarlarına dokunma. Her kareye bekleme ekleme.
- Menüyü şişirme. Yeni ağ yeni bir satır değil, bugünkü "Optimize katmanlar" seçiminin yerine geçer. RX 9000'de seviye seçimi kalkar.
- Eski ayar dosyaları bozulmaz: `MochizukiExperimental`, `MochizukiSmallOptimizedLayers`, `MochizukiInt4` ve `MochizukiOptimizedLayers` okunur, hızlı ağı seçmiş kullanıcı yeni hızlı ağla açılır. Menüyü açmak dosyaya yazmaz.
- Yeni dosyalardan biri eksikse ya da ACO kapalıysa oyun standart ağla açılır, günlüğe tek satır yazılır. NR kapanmaz, oyun çökmez.
- Oyun sırasında ağ değiştirmek çökmez, eski ağın belleği geri verilir.
- Ölçmediğin FPS kazancını yazma. Mochizuki'nin sayılarını onun ölçümü olarak ver.

## 7. Sınamalar

Önce kırmızı, sonra düzeltme, sonra yeşil. Hiçbir sınamanın beklentisini ya da sınırını gevşetme.

- Yeni ağların bütün SPIR-V'leri ACO kaydıyla eşleşiyor. Bir baytı bozulan kayıt kırmızı.
- Standart iki ağın ve `renodx*` klasörünün SPIR-V'leri 2.1.18'dekiyle bayt bayt aynı.
- Ağırlık üretimi: doğru özet kabul, yanlış özet ret ve standart ağa dönüş.
- Eski INI değerlerinin her birinin yeni ağa eşlenmesi; menüyü açmanın dosyaya yazmaması.
- Eksik dosya, ACO kapalı, RX 7000: standart ağa dönüş.
- Ağ değiştirme: 100 kez, bellek artmıyor, doğrulama katmanı hatasız.
- **Sade ile birlikte:** Sade, Ekstrapolasyon ve Gerçek 2. ile 3. geçiş iki yeni ağın her biriyle çalışır. Günlükte `Fast 2 display rule: Sade` görünür, `fallback` görünmez. Sade açıkken ağ değiştirince eski ağın geçmişi yeni ağın ilk karesine karışmaz, siyah kare çıkmaz.

### CI'da kırılacağını bildiğimiz yerler

Dosya eklemek ya da çıkarmak şu denetimlere takılır. Hepsi bilerek katıdır; gevşetme, **yeni dosyaları tek tek ekle**:

| Dosya | Ne ister |
|---|---|
| `tests/lemmylevni2/delta219.tsv` | 2.1.18'e göre değişen (`~`) ve eklenen (`+`) her dosya için bir satır: tür, SHA-256 ya da `build`, yol |
| `tests/lemmylevni2/sade217.py` | `from_ci()` pakette olmayan ağ dosyasını reddeder. `DROPPED` yalnız OpenFG'nin 11 dosyasına izin verir. Eklenen ve çıkarılan ağ dosyaları için ayrı, açık listeler yaz |
| `tools/renodx217.py` | `il.comp` ve RenoDX programlarının özetleri. Bunlar değişmemeli |
| `tests/lemmylevni2/installer_test.ps1` | NR klasöründe 2094 dosya (hayalet izi seçeneği çıkarsa 2092), 863 kopya. Yeni ağların dosyaları bu sayıyı değiştirir |
| `tests/lemmylevni2/timing_review217.py`, `fg-korunan.txt` | Korunan dosyalarda her değişiklik için en üste yeni bir inceleme katmanı. `smooth_lock.py` commit'lenmiş hâli okur, commit'ten sonra çalıştır |
| `tests/lemmylevni2/menu_tr210.py`, `nr_menu218.py`, `menu_pages.py` | Her menü yazısı `keys.inl`'de sıralı, Türkçesi `tr.inl` ya da `tr_runtime.inl`'de |
| `mochizuki-kaynak` işi, `tools/validate-mochizuki011.py` | Sabitlenmiş SHA, ağaç kimliği ve gölgelendirici sayıları. Yeni uca göre güncelle |
| `tests/lemmylevni2/run.py` | 36/36 |

## 8. CI ve paket

- Push tek seferde. Koşu 75-90 dakika sürer; en uzunu `renk-sahne (2160)`. Çalışan koşu kendiliğinden iptal olmaz: kendi eski koşunu iptal etmeden yenisi başlamaz.
- `acilis (katman)` yavaş makinede 120 saniyeye yetişmeyebilir. İşi yeniden çalıştır, süreyi değiştirme.
- Paket, `tam-paket` işinin `Lemmylevni-2.1.19-Tam-Kurulum` adlı çıktısıdır. Bütün işler yeşil olmadan paket teslim etme.
- Sürüm numarası 2.1.19 kalır. `lemmylevni/OKU.md`'ye yeni ağları üç dört kısa cümleyle ekle: nerede, ne işe yarar, görüntüsünün standart ağdan biraz farklı olabileceği, oyunda denenmediği.
- `surum-yayimla.yml`'i çalıştırma. Yayın ancak Mustafa "yayımla" derse yapılır.

## 9. Görüntü

Yeni ağların ağırlıkları değişmiş ve mochizuki görüntü farkını yazmamış. Bizdeki eski hızlı ağ standarttan 42-48 dB uzaktaydı (`UPSTREAM.md`).

- Gerçek modelle ölçebilirsen standart ağa göre PSNR, ortalama renk kayması, siyah düzeyi ve hareketli sahnede titremeyi ver. Eski hızlı ağın değerleriyle yan yana koy.
- Ölçemezsen "ölçemedim" yaz. Karar oyunda verilir.
- Yazılımsal sürücüdeki sonucu RX 9070 XT ya da oyun sonucu gibi gösterme.

### Sade yeni ağla (25 Aralık 18.40'ta eklendi)

Mustafa Sade'yi yeni ağla birlikte kullanmak istiyor. Sade'nin kodu hangi ağın çalıştığına bakmıyor, ama ayarı ve bütün sınavları standart `CC_SMALL_FP8` ile yapıldı. Sade modeli bir kez çalıştırır, ikinci geçişi hesapla taklit eder. Ağırlıkları değişmiş bir ağda bu hesabın tuttuğu bilinmiyor; eski hızlı ağla da hiç ölçülmedi.

- Gerçek modelle, yeni `CC_SMALL_FP8_OPTIMIZED` üzerinde ölç: ortalama kenar izi ≤ 2,836, açık duvar izi ≤ 1,000, kask arkasındaki ton ≤ 1,351, ayrıca titreme, ince ayrıntı ve renk. Referans **aynı ağın kendi Gerçek 2. geçişi**. Yanına aynı sahnelerde standart ağın değerlerini koy.
- **Tutarsa** rapora yaz.
- **Tutmazsa** Sade'yi yeni ağa uydurmak için değiştirme; Sade bayt bayt aynı kalır. Standart ağ varsayılan kalır. Yeni ağın ipucuna ve kılavuza "Sade ile görüntüsü farklı olabilir" cümlesini ekle, hangi ölçünün ne kadar kaçtığını yaz.
- **Ölçemezsen** kılavuza "Sade ile birlikte görüntüsü ölçülmedi" yaz.
- Hayalet izi seçeneğinin sınavı standart ağla yapılır. Yeni ağla da en az bir kumaş ve bir düz duvar sahnesinde bak.

### Mustafa'nın bugünkü ağı (25 Aralık 21.31'de eklendi)

Üç oyunun ayar dosyasında da aynı: `MochizukiOriginalModel=true`, `MochizukiInt4=true`, `MochizukiOptimizedLayers=0`, yani **eski CC_SILVER_AARDWOLD_OPTIMIZED, Quality**. Standart ağı kullanmıyor. Eski ayar tek hızlı ağa eşlendiği için yeni paketi kurduğu an, bir şey seçmeden, Mochizuki'nin yeni ağına geçer ve görüntüsü değişebilir.

- Yeni ağı yalnız standart ağla değil, onun bugün kullandığı bu ağla da karşılaştır. Ölçemiyorsan "ölçülmedi" yaz.
- Kılavuza ve son rapora açıkça yaz: hızlı ağ seçiliyse yeni paket ilk açılışta yeni ağa geçer, görüntü değişebilir. Geri dönüş, `b6de8325` paketini ya da 2.1.18'i üstüne kurmaktır.
- Kendi günlüğündeki ağ süreleri, 1440p girdi: eski hızlı ağ 9,4–10,5 ms, CC_SMALL_FP8 6,2 ms. Kazancı bunlara göre söyle, Mochizuki'nin Linux tablosuna göre değil.

## 10. Takılırsan

- Yeni ağlar güvenle alınamıyorsa (eksik kayıt, lisans, uyuşmayan özet) yarım bırakma: o kısmı çıkar, düzeltmeleri al, nedenini yaz.
- Bir sınama kalırsa gizleme. Sebebini bul, düzelt, yeniden çalıştır. Başarısız denemeyi ve nedenini rapora yaz.
- Platformun izin vermediği bir işlemi başka yoldan yapmaya çalışma.
- Yalnız geri alınamayacak bir adımda dur ve sor: silme, yayımlama, etiket taşıma.

## 11. Son rapor

Kısa, sade Türkçe:

1. Paketin indirme bağlantısı, boyutu, commit'i ve CI koşu numarası.
2. Mochizuki'nin hangi sürümü ve SHA'sı alındı.
3. Alınan ve alınmayan değişikliklerin tablosu, nedenleriyle.
4. Geçen, kalan ve yapılamayan sınamalar. CI sonucunu oyun testi gibi yazma.
5. Sade + yeni ağ: ölçülen değerler ya da "ölçemedim".
6. Oyunda bakılacak en çok beş madde. İlki: Cronos'ta **Sade açıkken** aynı yerde standart ağ ile yeni hızlı ağın NR süresi, FPS'i ve görüntüsü.
7. Açık riskler ve önceki pakete nasıl dönüleceği.
