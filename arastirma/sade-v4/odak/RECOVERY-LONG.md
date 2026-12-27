# Recovery · Kamera, yaprak ve ince tel

**Dört adayın da gerilemeleri var.** Reclaim açılan zemindeki izi ve kamera akışında ortalama hatayı düşürdü. Buna karşılık hiç örtülmeyen yüzeyde 64 koşulun 61'inde hata arttı. İnce tel ve yaprak deneyinde dört Recovery adayı arasında en az yeni renk adımını Settle üretti. Bu sayı yine 6.020 oldu.

## Kamera

[Önceki ölçümle](LONG.md) aynı kurallar kullanıldı. [Yeni sonuçlarda](evidence/longrun_recovery.json) her çift doğru / kusurlu hareket vektörü sırasındadır. İlk iki sütun ham 8 bit kod biriminde RMS. Duruş ve hızlı kamera sütunlarında zamansal hatanın V3'ü aştığı akışlar sayılıyor. Son sütun, sabit giriş ve sabit kamerada FP16 → RGB8 sonrası V3'te renk adımı sıfırken bir kodu aşan yeni adımların sayısı.

| Yöntem | RGB | Zamansal | Duruş / 32 | Hızlı kamera / 32 | Yeni adım |
| --- | ---: | ---: | ---: | ---: | ---: |
| V3 | 6,7655 / 7,3099 | 5,4283 / 5,7813 | 0 / 0 | 0 / 0 | 0 / 0 |
| Split | 3,7809 / 4,1305 | 3,1589 / 3,4703 | 3 / 0 | 7 / 16 | 57.281 / 64.472 |
| Reclaim | 3,8083 / 4,1596 | 3,1635 / 3,4631 | 5 / 0 | 1 / 2 | 40.243 / 42.839 |
| Settle | 3,8465 / 4,1939 | 3,1954 / 3,4845 | 4 / 0 | 2 / 0 | 31.477 / 33.416 |
| Hinge | 3,8393 / 4,1847 | 3,1839 / 3,4704 | 5 / 0 | 0 / 0 | 38.250 / 40.925 |
| Balance | 3,8222 / 4,2228 | 3,2335 / 3,5704 | 4 / 0 | 0 / 0 | 28.639 / 30.773 |

Kusurlu vektörlerle Settle, Hinge ve Balance dokuz olay grubunun hiçbirinde zamansal RMS artışı üretmedi. Balance'ın 30.773 yeni adımının 13.110'u duruşta, 6.262'si parlama grubunda, 11.401'i sahne geçişinden sonra oluştu.

Kusurlu vektörlerle Reclaim'in en kötü RGB karesi 48 × 27, 60 Hz, `fine`, faz 1'de 1300. kareydi (21,667 s). Hata 15,097, aynı karede V3 için 22,212 koddu. Reclaim'in en kötü 5 × 5 bölgesi 80 × 45, 90 Hz, `fine`, faz 0'da 1746. karede (19,400 s) x=34 ve y=19'da başladı. Bölge hatası 14,889, aynı konumda V3 için 24,109 koddu. Kare ve konum sayımı sıfırdan başlar. Altı ortak yöntem için 82.080 kayıt alanı önceki koşuyla eşleşti. 40 uç değer NumPy ile ayrıca doğrulandı.

## Yaprak ve ince tel

[64 koşulda](evidence/foliage_recovery.json) iki zemin, iki nesne, dört hız, iki vekil ve iki faz denendi. Tablo FP16 → RGB8 ölçümünü gösteriyor. Açılma, nesne çekildiğinde ilk açık karedeki ortalama mutlak RGB farkı. Diğer üç sütun V3'e göre daha yüksek hatalı koşul sayısı. Yakın çevre, nesneye iki piksel mesafeye kadar açık merkezleri kapsıyor. Son iki sütunda V3 sabitken yeni renk adımları ve bu adımların tepe değeri var.

| Yöntem | Açılma | Yakın çevre | Hiç örtülmedi | Nesne durdu | Yeni adım | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 4,2898 | 0 | 0 | 0 | 0 | — |
| Shield | 2,5691 | 12 | 56 | 55 | 3.124 | 10 |
| Split | 2,6011 | 28 | 64 | 60 | 52.412 | 18 |
| Reclaim | 2,4385 | 16 | 61 | 56 | 7.997 | 21 |
| Settle | 2,5503 | 14 | 60 | 56 | 6.020 | 19 |
| Hinge | 2,4502 | 12 | 60 | 56 | 7.864 | 22 |
| Balance | 2,6616 | 20 | 62 | 55 | 7.422 | 20 |

Dört aday da her koşulda açılma hatasını ve renk adımının RMS değerini V3'ün altına indirdi. 4.184.784 geçişin 3.765.572'sinde V3'teki iki renk farkı sabitti. En büyük yeni sıçrama dört adayda da 30 Hz yaprak deneyinde `bark/fine/0` koşulunda, 8. karede x=22, y=16 konumunda görüldü. [Önceki kayıttaki](evidence/foliage.json) dört ortak yönteme ait ölçüler ve ortak sayımlar dahil 24.270 alan birebir eşleşti.

## Tekrar

[Uzun kamera deneyi](LONG.md) ile aynı 32 akış ve 43.200 kare kullanıldı. Bu tekrar bir gerileme kontrolüdür. CPU sonuçlarından gerçek oyun performansı veya NVIDIA görüntüsü hakkında karar çıkmaz.

Odak dizininde aşağıdaki komutları çalıştırın. [Bitki örtüsü betiği](foliage.py) sabit bir dosyaya yazdığı için önceki kaydın bağımlılıklarını geçici bir dizine kopyalıyoruz. Yalnız yeni sonucu geri alıyoruz.

```sh
python3 -B longrun.py --candidate recoverymodel.py --out evidence/longrun_recovery.json --jobs 2
python3 -B - <<'PY'
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path
base = Path('evidence/foliage.json')
files = json.loads(base.read_text())['sha256']
with tempfile.TemporaryDirectory() as tmp:
    for name in [*files, 'odak/recoverymodel.py']:
        src, dst = Path('..')/name, Path(tmp)/name
        if name in files:
            assert hashlib.sha256(src.read_bytes()).hexdigest() == files[name]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    folder = Path(tmp)/'odak'
    subprocess.run([sys.executable, '-B', 'foliage.py', '--candidate', 'recoverymodel.py'],
                   cwd=folder, check=True)
    shutil.copyfile(folder/base, 'evidence/foliage_recovery.json')
PY
```
