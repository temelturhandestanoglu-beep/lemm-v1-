# Neverball’da ikinci yönlü ışığın geri kazanımı

**R17 bu hedefte tam kare hatasını artırdı.** Üç bölüm ortalamasında, iki ışıkla dört örnekli görüntüye göre doğrusal RGB mutlak hatası 0,021563’ten 0,040226’ya çıktı. Dokuz karenin yalnız birinde hata düştü. Sınama ek bir açık geliştirme tanısıdır. Eğitim, seçim ve kör kabulde kullanılmaz.

## Müdahale

Ön kayıt `plan.md` dosyasında. Geçici kopyadaki `ball/game_draw.c` içinde `game_draw_light` her çağrıda `light_conf()` ile oyun ışıklarını yeniden kurar. X için bu çağrıdan hemen sonra yalnız GL_LIGHT1 kapatılır. Bu, yansıma geçişine de uygulanır. `share/geom.c` ve `data/lights.txt` ikinci lambanın sahne eğiminden önceki yönünü (+8, +32, +8, 0), RGB yayınık ve aynasal bileşenlerini (0,8 1,0 0,8), ortam bileşenini (0,7 0,7 0,7) verir. Diğer lamba ve genel ortam değişmez. Işık, renk dönüşümüyle taklit edilmez. T, oyunun iki lambalı kendi aydınlatmasıdır. X kontrollü olarak karartılmıştır. Bu deney gerçek dünya ışınımı veya küresel aydınlatma doğruluğunu ölçmez.

Özel Xvfb üzerinde llvmpipe ile sessiz, çevrimdışı ayrı ikili çalışır. Girdi, HUD ve R17 öncesi 320×180 arka tampondur. Easy, fence ve maze bölümlerinde otomatik rota 2 ile hareket edilir. Her bölümün 18, 34 ve 52. oyun karelerinde aynı sahne zamanı, kamera konumu ve hedefi korunarak fizik adımı atmadan yeniden çizilir. Her çizimde lambanın başlangıçta etkin olduğu denetlenir. Sırayla D ve L kapalı, N açık, T ve U açık, E tekrar kapalı, B geri dönülen arka tampon, Y canlı R17 çıktısı. D, N ve E eş boyutlu. L, T ve U ayrı 640×360 çizimleridir. RGB8 sRGB olarak açılır ve doğrusal uzayda her 2×2 örnek ortalanır. X, S32 ve G32 aynı girişten ölçülür. S32 ve G32 bağımsız C++ çıktısı RGB8’e yuvarlanır. R17 için değişmemiş filtre ile aynı tam karenin CPU hesabı ayrıca denetlenir.

Dokuz çiftte de X, D ve E RGB kanalları bire bir eşleşti. D/E, T/U ve X/B çiftlerinin dört kanalı eşit. X ile D/E arasında alfa farkı en çok 141 düzeydi. Pencere alfası sabit 255, ayrı RGBA8 tamponda değişken. Bu nedenle X ile D/E için dört kanallı eşlik iddia edilmez. X/Y alfası değişmedi. Y’nin CPU R17’den RGB8 farkı en çok bir kod düzeyi. Görüntü geçişi katsayısı her çiftte sıfır.

## Sonuçlar

Tabloda doğrusal RGB ortalama mutlak hatası var. Önce kareler, sonra bölümler eşit ağırlıkla birleştirildi.

| Çıktı | N aynı boy iki ışık | T dört örnek iki ışık | L dört örnek tek ışık | T iç bölge |
|---|---:|---:|---:|---:|
| X | 0,018162 | 0,021563 | 0,004515 | 0,029802 |
| S32 | 0,037345 | 0,039043 | 0,030164 | 0,025164 |
| G32 | 0,018337 | 0,021199 | 0,007551 | 0,027579 |
| R17 | 0,038499 | 0,040226 | 0,027594 | 0,027780 |

T−L ortalama mutlak ışık etkisi 0,018200. Önceden belirlenen iç bölge piksellerin ortalama %41,34’ü. Burada R17 tüm dokuz karede X’e göre T hatasını düşürdü. Tam karede her üç bölüm ortalaması geriledi. G32, T’ye göre hafif iyileşti ama N’ye göre ortalama hatası X’i aştı. Dört örnekli sonuç tek başına aydınlatma kazanımını kanıtlamaz.

**Sonradan eklenen inceleme** `post.py` ile hem N=X hem T=L olan pikselleri seçer. Bu bölgede ışık farkı ölçülmedi. Alan payı %53,27 iken toplam mutlak R17 değişiminin %79,68’i burada gerçekleşti. Burada T hatası 0,002879’dan 0,040863’e çıktı. Bu bulgu, modelin değişikliklerini lambanın ölçülebilir etkisiyle sınırlayamadığını gösterir. Bu maske kabul ölçütü değildir.

## Yeniden çalıştırma

G2 kökünde yerel `.work/lumen/game` SDK’sı, temiz stock kopyası ve üç model gerekir. Komutlar ayrı bir yalıtılmış Xvfb oturumu açar. `post.py` ana deneyi de baştan çalıştırır. Çıktıları daha önce bulunmamalıdır. Geçici oyun dosyaları ve pikseller oturum sonunda temizlenir. Duvar zamanıyla sürülen hareket ve fizik nedeniyle ayrı çalıştırmalarda kamera yolu değişebilir. Eşlik aynı kare içindedir.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
../.work/fresh/bin/python3 s32/next/lightgame/test_lightgame.py
mkdir -p .work/lumen
cd .work/lumen
../../../.work/fresh/bin/python3 ../../s32/next/lightgame/post.py
```

`lightgame.json` ana ölçüm, `post.json` sonradan eklenen inceleme. Yeniden çalıştırma `new-lightgame.json` ve `new-post.json` üretir. `checks.valid` yalnızca ölçüm eşliği ve CPU tutarlılığını gösterir. Altı birim testi kayıtları, sürüm kimliklerini ve hatalı çift reddini denetler. Gerçek ekran kartı, hız, uzun süre veya kör kabul sonucu çıkarılmaz.
