# Interleaved dolgusunun üç ayrı deneyi · 3,00

**İncelenen 0.1.1 ve 0.1.2 etiketleri aynı dolgu kodunu taşıyor.** Sade'nin mevcut iki yuvalı yolunda önceki dolgu matematiği kullanılıyor. Üç yeni Spar türevi yalnızca birer etkiyi ayırıyor. Bu klasördeki deneyler işlemci hesabı ve derleme denetimiyle sınırlı. Ağ, Vulkan, oyun ve kare hızı ölçümü yapılmadı.

## Sürüm ve kapsam

[GitLab projesi](https://gitlab.com/mochizuki0323/DLSSNR-AMD) 88319462 için etiketlerin işaret ettiği kayıtlar aşağıda. [Döküm](pins.json) her dosyanın yolunu, uzunluğunu, Git nesne kimliğini ve SHA-256 özetini veriyor. [Denetim](provenance.py) yerel kaynak kopyalarındaki **39/39** dosyayı doğruladı. Sonuç bu kapsama ait.

| Etiket | Kaynak kaydı |
|---|---|
| v0.1.0-hotfix | [c538883](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/commit/c538883e79d0b13601f7ddd0d5e6e231bb619aa9) |
| v0.1.1-alpha | [ca359ee](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/commit/ca359eeaa47533f7e1929a18b27b27d8efc358da) |
| v0.1.1-alpha-hotfix | [9419050](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/commit/94190508acf079c8aa330c7bd2d778fdc0ca24b9) |
| v0.1.2-alpha | [561258f](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/commit/561258f55ab1e220933597a01c2b7dd179d35269) |
| v0.1.2-alpha-hotfix | [abefa73](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/commit/abefa733b86ade1a494f1a1d333a01c81adf4720) |

Dört yeni kayıtta `il.comp`, `il0.comp`, `il_mv.comp`, `il_pp.comp` ve `il_carry.comp` kendi aralarında dosya bazında özdeş. İlk alfa ile düzeltmesi arasında incelenen C++ dosyasında HDR biçim desteği farklı. [Yerel ürün tablosu](../../../../README.md#L18) 0.1.1-alpha-hotfix yazıyor. [Bileşen kaydı](../../../../third_party/mochizuki/UPSTREAM.md#L7) c538883 ve yerel yamaları işaret ediyor. Yerel `il0.comp` eski etiketle, hareket ve piramit gölgelendiricileri beş etiketle birebir eşleşiyor. Etkin Sade yolunu ayrıca karşılaştırdık.

## Satır karşılaştırması

Yeni sürüm için [il.comp](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/abefa733b86ade1a494f1a1d333a01c81adf4720/windows/shaders/renodx-fast/il.comp#L170-254) ve [nr_renodx.cpp](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/abefa733b86ade1a494f1a1d333a01c81adf4720/windows/src/core/nr_renodx.cpp#L2384-2389), yerel için [il.comp](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1293-1366) ve [nr_renodx.cpp](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2515-2520) kullanıldı. Eski ve yeni kaynaklarda değişen altı satır kümesi ve güven eşleşmeleri [study42.json](study42.json) içinde. Satır kayıtları işlem, eski başlangıç ve uzunluk, yeni başlangıç ve uzunluk sırasındadır.

| İşlem | Yeni sürüm | Sade |
|---|---|---|
| Hayalet iz önleme | C++ 2384–89, 2467, 2480. Varsayılan açık. | C++ 2515–20, 2627, 2640. Eski sürümde de var. |
| Hareket, 3×3 renk kutusu, önceki 2×2 derinlik, görüntü dışı | 651–52, 662–63, 667–75, 680 | 1872–73, 1887–88, 1892–1900, 1905 eş. 1906 geçersiz hareketi de reddediyor. |
| Piramit ve dolgu | C++ 2518, 2571–85. Görünüm ve derinlik dolgusu açıkken derinlik ağırlığı var. | C++ 2597, 2622–24, 2683, 2704, 2752–68. Yalnız kazanç için verilen derinlik hariç. Rehbersiz Sade alt düzeyleri topluca üretiyor. |
| Düzey ağırlığı | 177–202. Yakınlık oranının logaritmasına Gauss, standart sapma 0,03 × düzey. Ağırlıklar tekrar ölçeklenmiyor. | 1322–43. Göreli farkta 0,05–0,20 yumuşak eşik. Uyumlu ağırlık toplamı S > 0,0001 ise çarpan min(4, 1/S). |
| L6 başlangıcı | 204–248. İkinci dereceden B-spline, 3×3, dışarıdaki noktaları atlıyor. 1, 2, 4 aralıklı kafeslerde güven min(16α,1). En geniş kafeste rehbersiz taban. | 1293–1321 ve 1345–57. Paylaşılan 169 hücrenin son dördü L6. Tek kafeste çift doğrusal örnekleme yapılıyor, konumlar kenara sabitleniyor. Geçerli ağırlık yoksa aynı 2×2 alanda rehbersiz ortalama. |
| Katkı güncelleme | 536–52. Güven tam ise erken çıkış. | 1665–1700. İki yuva birlikte işleniyor. Spar'da eş bölümler 1524–1597, 1888–1931. Yalnız önceki yuvalar o anki ağ girdisine ekleniyor. |

Yerel 211–245 ile [eski 170–204](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/c538883e79d0b13601f7ddd0d5e6e231bb619aa9/windows/shaders/renodx-fast/il.comp#L170-204) aynı. Etkin Sade çağrısı 1672'deki `pull_both`. Dört yeni kayıttaki ek [il_carry.comp](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/abefa733b86ade1a494f1a1d333a01c81adf4720/windows/shaders/renodx-fast/il_carry.comp#L17-30) boyut değişiminde geçmişi yeniden örnekliyor (C++ 693–713, 1255). Yerel dizinde bulunmuyor. Sabit çözünürlükteki üç deneye katılmadı.

## Deney ve karşı örnek

[Hesap](study42.py) tek işaretli katkı kanalını FP64 ile inceliyor. Bir hücrede kullanılabilir pay α ve katkı v için (αv, α) toplanıyor. L6 çıktısı L5…L1 katmanlarından geçerken değişimin çarpanı, aynı alt katmanlarda, **(1−güven) × ∏(1−αₗ)**. Bu nedenle L6 farkı, son görüntüdeki farkı tek başına belirlemiyor.

- **gauss42** yalnız L1…L6 derinlik uyumunu değiştiriyor. Sade'nin ölçeklemesi korunuyor. İki eşit uzaklıktaki vericinin katkısı 0 ve 1. İlk vericinin yakınlığı merkezle aynı. Diğeri %5 yakınken L1'de payı 0,500 → 0,210. %25 yakınken L6'da 0 → 0,317. Farklı yüzeyde istenen 0, sürekli eğimde 0,5. Hangi seçimin iyi olduğu yüzeye bağlı. [Şerit girdisi](../../real/trained.cpp#L235-240) derinlik bağlamadığı için bu koşulda anahtarı açacak veri yok.
- **spline42** yalnız L6'da 3×3 ikinci dereceden B-spline kullanıyor. Sade'nin kenar kuralı ve tek kafesi korunuyor. 5×5 kafeste yatay ±1 dönüşümlü sinyalin ortadaki 192 pikselinde en büyük mutlak ikinci fark 0,03125 → 0,000977. Hedef sıfırken RMS hata 0,577 → 0,365. Aynı örnekler gerçek kosinüse aitse hata 0,151 → 0,343.
- **expand42** L6'da Sade'nin 2×2 örneklemesini tutup yetersiz destekte aralığı 2 ve 4'e çıkarıyor. Her kafeste α > 0,000001 ise güven min(16α,1). Taban rehbersiz. 5×5 kafesin yalnız köşelerinde +1 varken 20×20 düzenli sorguda sıfır çıktı sayısı 256 → 0. Aralık 2'ye 268, 4'e 78 sorgu ulaştı. Hedef +1 ise ortalama mutlak hata 0,64 → 0. Hedef −1 ise 1,36 → 2. Tümü boşsa 400 sonuç da sıfır. 64 sütunda yalnız 24'ünün eksik olduğu rehbersiz örnekte α ≥ 0,625 ve genişleme yok. Gerçek şeritteki güven dağılımı bu varsayımla ölçülemez.

Yeni yöntemlerde üst kafesin doğrudan okunması ek maliyet getirebilir. Spline yuva başına dokuz L6 okuması, genişleme en çok sekiz ilave L6 okuması tarif ediyor. Derinlik örnekleri iki yuva için ortak. Paylaşılan ilk yükleme kaldırılmadı. Bunlar mantıksal erişim sayılarıdır.

## Tekrar

[Derleyici](build42.py) özel dizindeki sabit Spar kaynağından üretir. [Çiftler](pairs42.json) ve [özetler](build.json) normal ve kapalı renk derecelendirmesi dosyalarını bağlar. Her yöntemin [bağımsız hesabı](probe.comp) da derlendi. İki Spar kontrolü, altı aday ve üç ayrı hesap modülü `spirv-val` denetiminden geçti. Spar çiftinin önceki özeti yeniden üretildi.

Bu dizinde, harici kaynaklar `$TMPDIR/<etiket>/windows/…` altında ve Spar kaynağı `/workspace/scratch/spar36/spar/v.comp` konumundayken mevcut ürünler şu komutlarla doğrulanır. Kaynaklar ve ikili dosyalar depoya eklenmedi. Yerel çalışma ağacı olmadan birim sınamalarının son ürün denetimi atlanır.

```sh
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/mochi40/upstream42
taskset -c 0 nice -n 16 python3 -B -m unittest -v test_upstream42
taskset -c 0 nice -n 16 python3 -B study42.py
taskset -c 0 nice -n 16 python3 -B build42.py
```
