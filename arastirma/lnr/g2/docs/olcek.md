# 1080p oyun görüntüleriyle G2-F eğitimi

**1080p eğitim tek başına yeterli olmadı.** Yeni ağ sekiz geliştirme bölümünün tamamında eş büyüklükteki 320×180 eğitim kolundan daha düşük RGB ve doku hatası verdi. Kurulu F karşısında RGB hatası beş bölümde azaldı, üçünde büyüdü. Ortalama avantaj 0,00000774 oldu.

[Ön kayda](olcek-on-kayit.md) göre her iki ağ aynı sekiz eğitim bölümünden üçer kare, 391 tohumu ve 400 Adam adımında 4×24² yama kullandı. Her iki model de son adımdan alındı. Kurulu F daha önce 16 bölümün 320×180 görüntüleriyle eğitilmişti. Küçük ve büyük girişler farklı oturumlardan geldi. Kamera, hareket ve fizik adımları değişebildiğinden farkın tümünü çözünürlüğe bağlayamayız.

Geliştirmede sekiz ayrı bölümün 24 yeni 1080p karesi kullanıldı. T aynı anda alınan 3840×2160 çizimin doğrusal 2×2 ortalamasıdır. Kurulu F canlı ölçüldü. Diğer modeller kaydedilmiş aynı X üzerinde çevrimdışı çalıştı. sRGB8 çıktılar doğrusal RGB'ye açıldı. 24 bölüm kaydının tümü doğrulandı. Bölümler eşit ağırlıklıdır.

|Yöntem|RGB MAE|Doku|Kenar MAE|Kırpma oranı|
|---|---:|---:|---:|---:|
|Ham X|0,0010670|0,0011974|0,0156744|0,0018694|
|Kurulu F|0,0009651|0,0010638|0,0132435|0,0015514|
|F, 320×180 eğitim|0,0009880|0,0010941|0,0137934|0,0016683|
|F, 1080p eğitim|0,0009574|0,0010466|0,0130860|0,0014136|
|1080p renk dönüşümü|0,0011139|0,0011973|0,0156865|0,0016020|
|Oyun refit|0,0010766|0,0011975|0,0156789|0,0019891|
|Oyun tek piksel|0,0010777|0,0011974|0,0156783|0,0020423|
|Donmuş A1|0,0282673|0,0016334|0,0531532|0,0631033|

Kazanç, diğer yöntemin hatasından 1080p eğitimli F'nin hatası çıkarılarak hesaplandı. 2027 tohumlu 4.000 eşli bölüm örneklemesinin %95 aralıkları aşağıda.

|Karşılaştırma|MAE kazancı|%95 aralık|
|---|---:|---:|
|Ham X|0,00010962|[0,00005723, 0,00017212]|
|Kurulu F|0,00000774|[0,00000033, 0,00001637]|
|Eş küçük eğitim|0,00003060|[0,00001371, 0,00004963]|

Ham X'e karşı MAE kazancının alt sınırı 0,0001'i geçmedi. Doku kazancının alt sınırı da 0,00008327'de kaldı. Kurulu F'ye göre en büyük MAE kaybı easy'de 0,00000688 oldu. Kırpma oranı her bölümde düştü. Sonuç yalnız geliştirme tanısıdır. Kurulu F değişmedi ve kör sınav açılmadı.

[Sayısal kayıt](../evidence/olcek.json.gz) tüm bölüm değerlerini ve eşli aralıkları içerir. Tek CPU iş parçacığında çalışma 154,7 saniye sürdü. Tepe RSS 472 MiB oldu. Yerel veriler hazırken yeni bir dizinde yeniden üretim için aşağıdaki komut kullanılabilir.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 6 python scale2.py .work/scene2/.work/trainAA .work/scale-fit .work/yeni-olcek
```

## Yeni bir yakalama yapmak

Özgün kayda ait görüntü dosyaları dağıtılmaz. Aynı bölümler ve seçenekler kullanılsa bile zaman ve fizik adımları değişebilir. Yeterli boş alan ve çalışan özel istemciyle, G2 dizininde yeni bir eğitim karşılaştırması aşağıdaki sırayla yapılabilir. İlk komut düşük çözünürlükteki 16 eğitim bölümünü alır. Ölçek deneyi bunlardan yalnız çift numaralı sekizini kullanır. İlk çalışmada bu girdi daha önce toplanmış özel trainAA diziniydi.

```sh
python3 g2.py capture --offline --split train --out .work/tekrar-kucuk
python3 - <<'PY'
from pathlib import Path
import game_deps as g
import game_target as target
import installer
from resolution import acquire

out = g.private(Path(".work/tekrar-buyuk"))
with installer.locked(False):
    installer.audit()
    out.mkdir(exist_ok=False)
    with g.display(g.env(g.ROOT, out/"server"), out/"xvfb", 2080, 1200) as display:
        for split, levels in [("train", target.TRAIN[::2]), ("dev", target.LEVELS)]:
            (out/split).mkdir()
            for i, level in enumerate(levels):
                row = acquire(out/split/f"L{i}", display, level, 1920, 1080)
                print(split, i, level, row["valid"], flush=True)
PY
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 scale2.py .work/tekrar-kucuk .work/tekrar-buyuk .work/tekrar-olcek
```

Yeni verinin kimliği, eşleme denetimi ve eksik düzeyler ayrıca incelenmelidir. Betik geçersiz düzeyi atlamaz. Eski bir eğitim sonucunu yeni veriye bağlamayın.
