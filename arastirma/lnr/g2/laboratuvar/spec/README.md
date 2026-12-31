# G2-F için işlem modunu derlemede sabitleme

Bu bağımsız deney, birleştirilmiş G2-F FP32 yolunun maliyetini inceler. Ölçülen iki program da her pikselin üç kanalını aynı görüntü boyutunda işler. A, mod numarasını Vulkan komutlarından alır. B, aynı numarayı işlem hattı oluşturulurken `VkSpecializationInfo` üzerinden 7 numaralı SPIR-V sabitine bağlar. Mod 5, doğrudan son görüntüyü üretir. Mod 6 ayrıca gizli katmanı, g ve Δ değerlerini yazar. Derleyici, çalışma sırasında gerekmeyen yazımları ve koşulları önceden ayırabilir. Aynı G2-F dosyası iki programda da doğrulanıp GPU tamponuna yüklenir.

[Ön kayıt](ON-KAYIT.md) sabit 64 satır, tek yazılım işçisi ve sıra düzenini belirler. `prepare.py` laboratuvar kopyası A ve B'yi boş bir çalışma dizininde kurar. Her iki kaynak ağacı, SPIR-V ve çalıştırılabilir dosya özetleri ham kayıtta yer alır. A ile B yalnız üç geçici dosyada farklıdır. `gate.comp` mod sabitini, `main.cpp` seçilen modu, `device.h` işlem hattına aktarımı tanımlar. Asıl G2 derlemesi, ağırlıklar ve oyun bağlantısı değişmez.

## Tekrar

G2 dizininden başlayın. CMake 3.18 veya üstü, C++17, Vulkan SDK 1.2 veya üstü, glslang, spirv-val, spirv-dis ve NumPy gerekir. Vulkan yükleyicisini Mesa lavapipe yazılım sürücüsüne yönlendirin. `D`, geçerli `train` ve `dev` alt dizinlerini ve manifestlerini içeren ray2-1 üretim klasörüdür. `R` boş deney yolu olmalıdır. `CORE` bu ölçümde 4 olan tek mantıksal işlemci numarasıdır. Kendi sisteminizde izin verilen bir işlemciyi seçin. Süre deneyi doğrulama katmanları kapalıyken yapılır. Başarısız tekrarlar için yeni klasör seçin.

```sh
S=laboratuvar/spec
D=.work/spec-data
R=.work/spec-01
CORE=4
export LP_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
python3 - "$D" <<'PY'
from pathlib import Path
import sys
import scene2
for split in ("train", "dev"):
    scene2.generate(split, Path(sys.argv[1])/split)
PY
python3 "$S/selfcheck.py"
python3 "$S/prepare.py" . "$R"
nice -n 5 taskset -c "$CORE" python3 "$S/experiment.py" . "$D" "$R" "$R/run"
python3 "$S/summarize.py" "$R/run/spec.json.gz"
python3 "$S/inspect_spv.py" "$R"
```

Test, tek sayılı boyutlu parlak ve koyu eğik kenarlarda köşeler, şerit sınırı ve tekrarlı kareyi kapsar. Ardından her sahnenin 24 görünür ve 24 nesnesiz ikiz karesini işler. Yalnız eğitim ve geliştirme girdileri okunur. Her eşin giriş hizası ve veri özeti doğrulanır. Piksel sayıları bu iki kümede sahne sayısı veya istatistiksel bağımsızlık ölçüsü değildir.

Ara tensör sırası H, g, Δ ve Y'dir. `p99_upper` örnek bazında yüzde 99'lukların en büyüğüdür. Doku, yüzey yaşı 2→3, ilk kare izi ve ters iz G2'nin aynı `measure2.score` ölçümleridir. Kenar doğruluğu için HUD dışında 3×3 giriş parlaklığı aralığı en az 0,1 olan piksellerde hedefe göre pozitif ve negatif parlaklık hataları ayrı tutulur. Özet, geçerli piksel sayısıyla ağırlıklandırılır. `n` geçerli piksel sayısı, `pixels` sahne grubundaki toplam piksel sayısıdır.

Süre koşusunda iki yöntem aynı rastgele üretilmiş kareleri kullanır. `total_ms` aygıt üzerindeki ilk ve son işaret arasındadır. `model_ms` bileşimle birleşik hesap süresidir. Her çağrıda ilk kareyi ve derlemeyi ayrı veririz. `saving`, 1 − medyan(B) / medyan(A) oranıdır. İşlemciyi paylaşan diğer süreçler ve ölçüm sırası sonuçları etkileyebilir. Bu kısa deney, görüntü kalitesi kabulü, donanım hızı, giriş gecikmesi, canlı oynanış veya Silver için bir sonuç sağlamaz.

## Derleyicideki olası mekanizma

Ek [statik karşılaştırma](static.json), ön kayıttaki süre ve eşlik koşullarından ayrıdır. `inspect_spv.py` iki modülü de spirv-opt ile inceler. B'de 7 numaralı sabiti sırasıyla 5 ve 6 yapar. Aynı geçişleri uyguladıktan sonra kalan koşullu dalları ve saklama komutlarını sayar. A'da 10 koşullu dal ve 10 saklama, B'nin tanısız modunda 4 ve 6, tanı modunda 5 ve 10 kaldı. Altı tampon bağlaması her üçünde de bildirildi. Bunlar çalışma sırasında yürütülen işlem sayısını vermez. Bu incelemede üretilen SPIR-V yürütülmedi. Süre deneyi sürücünün derlediği orijinal modülleri kullanır.
## Sonuç

**Süre hipotezi iki çözünürlükte de başarısız.** G2-F işlem modunu sabitlemek 1080p'de üç eşin ikisinde, 1440p'de yalnız bir eşte toplam süreyi azalttı. Eşlerin medyan tasarrufu sırasıyla %7,64 ve −%3,65. Ortak işlemci yükü altında sonuçlar iki yöne de dağıldı. G2'nin varsayılan yolu korunuyor.

| Boyut | Sıra | A toplam ms | B toplam ms | Tasarruf |
|---|---|---:|---:|---:|
| 1920×1080 | AB | 416,55 | 104,40 | %74,94 |
| 1920×1080 | BA | 183,64 | 169,61 | %7,64 |
| 1920×1080 | AB | 402,22 | 575,45 | −%43,07 |
| 2560×1440 | AB | 1040,48 | 1078,44 | −%3,65 |
| 2560×1440 | BA | 733,41 | 583,63 | %20,42 |
| 2560×1440 | AB | 807,86 | 974,91 | −%20,68 |

16 eğitim ve 4 geliştirme varyantı, ikizler ve 6 kenar karesinde toplam 966 girdi sınandı. A ve B, CPU ile FP32 karşılaştırmasında bütün tensörlerde sıfır hata verdi. İki Vulkan yolunun tanı ve normal sonuçları bit düzeyinde aynı kaldı. Geliştirmede iki yöntemin doku hatası 213.540 pikselde 0,018513, yüzey yaşı geçiş hatası 4.112 pikselde 0,030258, ilk açılma izi 7.298 pikselde 0,008103 idi. Kenarda pozitif ve negatif hata 100.299 pikselde sırasıyla 0,003952 ve 0,052444. Var olan kusurlar da aynen kaldı.

[Özet](summary.json) ve [sıkıştırılmış ham kayıt](spec.json.gz) aynı deneyden gelir. Yalnız ray2-1 ve sentetik girdiler ölçüldü. Bu tanı deneyinde oyuna bağlanılmadı.
