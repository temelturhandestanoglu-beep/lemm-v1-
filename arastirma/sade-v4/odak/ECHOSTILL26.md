# Echo 3,00 · Yerleşmiş gösterim hesabı

**Echo ve Plum, ölçülen bütün merkezlerde ve iki yuvada bit düzeyinde aynı sonucu verdi.** V3'e göre ham N3 ortalaması 4,05875'ten 4,03031'e indi. N1 7,61032'den 7,62075'e yükseldi. Saklamadan sonra 288 bölgenin 195'inde N3 hatası arttı. Yeni yüzeydeki katkı seçimi bu ölçümde devreye girmedi.

[Ölçüm](echostill26.py) · [Kayıt](evidence/echostill26.json) · [Aygıtsız denetim](test_echostill26.py) · [Witness karşılaştırması](WITNESSSTILL25.md)

## Ne hesaplandı?

Tek bir The Witcher 3 sahnesinin Standard, Natural ve Cinematic stillerindeki [dokuz sabit JPEG](../koruma/pins.json) kullanıldı. Giriş X ile ilk iki AMD çıktısı P ve Q sabit. Gruplu hesap, güç 3,00, geçerli geçmiş, sıfır boşluk, sıfır yeni yüzey işareti ve sıfır merkez değişimi seçildi. Her iki yuvada önceki katkı güncel katkıya eşitlendi. İlk yuvada P−X, ikinci yuvada Q−P kullanıldı. V3 ve NVIDIA panelleri Echo'ya girdi olarak verilmedi.

Her stilde 3, 2 ve 1 numaralı ayrık bölge grupları işlendi. Grup 0 değerlendirmeye katılmadı. Toplam 288 adet 108×108 bölge, 3.359.232 merkez var. Örnekler daha önce incelenmişti. Bu çalışmada eğitim veya eşik ayarı yapılmadı. N1 ve N3, kaydedilmiş NVIDIA birinci ve üçüncü değerlendirme panelleridir. Sade güç seviyeleriyle özdeş değiller.

[26. seri yakalamasındaki](evidence/local26stats.json) iki tam kaynağın SHA-256 özeti denetlendi. Echo için `f31dc53cc30dec8c40269897ca9ca0b2cf19e3bb385436bb3a6c20c6312aa3a8`, Plum için `11c58efa1858bd64bcb57ae13e3bfe587e8c6df22f7616f98704f81cc047b2c5`. [Özgün çıkarıcı](jointparity.py) iki ayrı `v4_picture` çekirdeği üretti. Ayrı derlemeler, SPIR-V doğrulamaları ve yazılımsal Vulkan çağrıları yapıldı. Çekirdek metinleri birebir eşleşti. İki SPIR-V özeti de `1fdd3eab455e80ba057fe8e589702a9676c756bd0b7a4aba6b8dd82ae59eb891` çıktı. Aynı girişlerde [Witness](evidence/witnessstill25.json) ile çıktı özetleri de aynı.

V3 karşılaştırması, [yerleşik gösterim vekilinin](../koruma/quiet/quiet.py) yeni FP64 hesabıdır. V3 ve Plum CPU sonuçları [önceki grup değerleriyle](evidence/stills_orchard.json) birebir karşılaştırıldı. Ağ çağrısı, hareket kestirimi, geçmiş yazımı ve tam RenoDX çalıştırması yapılmadı. Gerçek oyun görüntüsü, fiziksel GPU hızı ve yeni açılan yüzeyin görünümü bu deneyden çıkarılamaz.

## Adres düzeltmesinden sonra kimlik kontrolü

[Adres düzeltmesi](FOOTPRINT26.md) ilk Domain ve Accord sonuçlarını geçersiz kıldı. Bu iki yöntemin hiçbir sonucu burada kullanılmadı. Önceki üreticinin ve testin `evidence/retired26` altındaki iki metin kopyası yalnız SHA-256 denetimi için okundu. Özetleri ilk `local26stats` kaydının hem kaynak hem yakalama alanlarıyla eşleşti. [Güncel üreticinin](local26.py) ve [testinin](test_local26.py) özetleri ayrı tutuldu.

Güncel üreticinin Plum'dan yeniden oluşturduğu tam Echo metni, eski `local26/echo` ve yeni `fix26/echo` dizinleriyle birebir aynı. İki dizindeki `renodx_il_sade.spv` özeti `42a1d9bd6558c4e6409418353e503188959c3ae932a846a00bdbc7ff7009da36`, `renodx_il_sade_ga.spv` özeti `f2f0652db86360e88f0e496c5a264bb73278c62db78067f392e4d2d6fcbb5c63`. İki tam modülün kimliği doğrulandı. JPEG ölçümünde güncel kaynaklardan çıkarılan küçük gösterim çekirdekleri yeniden çalıştırıldı. Ölçümler ve tanı işaretleri değişmedi.

## Geçmiş dalı çalıştı mı?

Tam kaynakta Echo'nun komşu seçimi `g_new>0. && !v4_valid` gerektirir. Bu koşul sağlanmadığından sekiz komşu arasındaki seçim ve yarım kodluk kabul denetimi devreye girmez. Bu bölüm gösterim çekirdeğinin önündedir. Ayrı tanı çekirdeği özgün dış önkoşulu sınar, komşuları taklit etmez.

Gösterimin içindeki `in_group() && v4_valid && gap<1.` ise doğrudur. İki yuvadaki toplam 6.718.464 tanı örneğinde bu dalın işareti her seferinde 1 çıktı. Güncel ve önceki katkı farkı `u` her örnekte sıfırdı. Dolayısıyla genlik sıfır ve `deltaF` her seferinde sıfır. Boşluk düzeltmesi de kapalıydı. Bunlar ayrı tanı çalıştırmasının mantıksal sonuçlarıdır. Derleyicinin fiziksel olarak kaç dal komutu yürüttüğünü ölçmez. Ana puanlar değiştirilmemiş çekirdeğin çıktısından hesaplandı.

## Hatalar

Birim RGB8 kodu, ölçü RMS. Ham Echo FP32 üretir. Saklama iki yöntemde de önce FP16, ardından en yakın RGB8 koduna yuvarlamadır. Hedefler değişmez. Bölgenin ortalama kare hatasındaki artış 10⁻⁹ kod² sınırını aşarsa V3'e göre kayıp sayılır.

| Yöntem | N1 | N3 | N1 kaybı | N3 kaybı | Koyu N3 | Koyu kenar | N3 renk farkı |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ham V3 | 7,61032 | 4,05875 | 0 | 0 | 2,63045 | 3,95916 | 2,78257 |
| Ham Echo | 7,62075 | 4,03031 | 82 | 188 | 2,72097 | 4,11858 | 2,87971 |
| Saklanan V3 | 7,60752 | 4,06554 | 0 | 0 | 2,64152 | 3,96559 | 2,79554 |
| Saklanan Echo | 7,62522 | 4,03870 | 86 | 195 | 2,73307 | 4,12622 | 2,90132 |

Saklamadan sonra en büyük N1 kaybı Cinematic 113'te 7,84746'dan 9,92596'ya, N3 kaybı Standard 97'de 3,61467'den 4,31397'ye çıktı. Yuva eşliği nedeniyle aritmetik karşılaştırmada merkezler bir kez sayıldı. Echo ile Plum FP64 arasında 10.077.696 kanalda en büyük ham fark 0,0000283131 koddu. 0,0001 sınırını aşan kanal olmadı. FP16'da 938, RGB8'de 19 kanal ayrıldı.

## Shield için ayrı geometrik sınır

[Ham Shield ölçümünde](evidence/stills_orchard.json) N3 3,52203 iken N1 8,77165'tir. N1'in de V3'ü geçmemesi istenirse gereken değişiklik, iki hedefin aynı 288 bölgedeki uzaklığıyla sınırlanabilir. Bu yalnızca matematiksel bir karşılaştırmadır. Eğitim, yeni puan eşiği veya aday değildir.

Bütün RGB örneklerinde RMS normuyla T = ‖N3−N1‖ = 10,365984. Bir çıktının iki hatası e₁ ve e₃ olsun. N1'den N3'e doğru izdüşümü p = (e₁² + T² − e₃²)/(2T), dik kalan bileşeninin büyüklüğü q = √(e₁² − p²) olur. Echo için p = 7,20077 ve q = 2,49495. Shield için p = 8,29592 ve q = 2,84948.

A = 7,61032 ve B = 3,52203 alınırsa e₁ ≤ A ve e₃ ≤ B birlikte q² ≤ min(A²−p², B²−(T−p)²) gerektirir. Sağ tarafın en büyüğü iki ifadenin kesişimindedir. Kesişim 0 ile T arasındadır. Sonuç q ≤ 1,86500, yani Echo'ya göre dik bileşenin kare büyüklüğünde en az %44,1 azalma gerekir. Bu gerekli koşul ulaşılabilirliği göstermez. Yerleşik gösterim çekirdeği sabit kalırsa yalnız yeni yüzey kapısını değiştirmek bu farkı kapatamaz.

## Tekrar

```bash
source /workspace/scratch/env.sh
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES" LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
taskset -c 2 python3 -B echostill26.py /workspace/scratch/data /workspace/scratch/local26 --fixed /workspace/scratch/fix26
taskset -c 2 python3 -B -m unittest test_echostill26 test_witnessstill25
```

İlk komut mevcut kaydı baştan doğrular. `--record` yalnız yeni dosya açar. Ayrı geometrik hesabın T değeri için aynı dokuz gruptaki N1 ve N3 panel farkları kullanılır.

```bash
taskset -c 2 python3 -B - <<'PY'
from echostill26 import s, w, np, Path
ms = []
for style in s.STYLES:
    n1, n3 = s.st.read(Path('/workspace/scratch/data'), style)[-2:]
    for group in w.PHASES:
        ms.append(np.mean((255 * (s.sub(n3, group) - s.sub(n1, group)))**2))
print(np.sqrt(np.mean(ms)))
PY
```
