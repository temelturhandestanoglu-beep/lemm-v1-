# Harbor 28 · C++ ve NumPy kalan işlemi

Shuttle ve on kontrol [sabitlendikten](evidence/harbor28_methods.json) sonra ilk CPU girdi doğrulaması `beam/fps24` merkez sayısında durdu. Hata levhanın üst yarığındaki tek bir satırdan kaynaklandı. [Ön kayıt](evidence/harbor28_plan.json), [özgün üretici](harbor28.py) ve [ilk koşucu](harbor28run.py) korunuyor.

## Hatanın kaynağı

Levha merkezine göre düşey konum −19 olduğunda yarık kuralında bölünen değer −1 olur. C++ tamsayı ifadesi `(-1) % 18` için −1, NumPy `%` için 17 döndürür. −1 < 3 olduğundan önceden sabitlenen C++ bu satırı yarığa katar. Bu fark yalnız yatay uzaklığı 23'ten küçük 45 konumdadır. Geri kalan tüm ilgili düşey konumlarda bölünen değer sıfır veya pozitiftir.

[Ek koşucu](harbor28fix.py) Python tarafında yalnız bu ifadeyi `np.fmod(b+18, 18)` olarak değerlendirir. Böylece kalan bölünenin işaretini taşır. Düzeltilen maske ayrı bellektedir. Koşucu, merkez çıkarımı, eleman sırası, alt kümeler, komşuluklar ve ham iz okuma için aynı Python referansını kullanır. C++ sahne metni, kamera, renkler, hareket, hızlar, aday, altı yaş, 5×5 kuralı ve eşikler değişmedi.

## CPU denetimi

| Örnekleme | İlk NumPy merkez sayısı | Sabit C++ ve düzeltilmiş NumPy | Aynı başlangıçta tam 5×5 pencere |
|---|---:|---:|---:|
| 24 Hz | 16.930 | 16.890 | 8.667 |
| 48 Hz | 14.463 | 14.463 | 3.054 |

Sayılar her ışık koşulu için ayrı geçerlidir. 24 Hz'de ilk Python listesindeki 40 adres, özgün C++ listesinde yoktu. 48 Hz'de adresler aynı olsa da levhanın giriş maskesi farklıydı. Dört koşulda da olay ve örtücüsüz eş için renk, hareket, derinlik, dünya koordinatları ve altı yaşın ekran adresi işaretleri artık C++ çıktısıyla bayt bayt eşleşiyor.

[Üç yeni test](test_harbor28fix.py) ve yedi özgün test geçti. Yalnız CPU girdi denetimi yapıldı. Bu düzeltmenin sınamasında ağ ve Vulkan çalıştırılmadı.

## Tekrar

```bash
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/harbor28
mkdir -p "$TMPDIR"
taskset -c 3 python3 -B -m unittest -v test_harbor28fix test_harbor28
taskset -c 3 python3 -B harbor28fix.py plan
```

İlk kayıt SHA-256 değeri `12eef2c9d99dcb7f95dd8a4215c2d96e2ef25807f69b502dfa98caf75e7e79f1`. Yöntem listesi SHA-256 değeri `a5e9493ff2009176294da96f27f6474f111f194514d8aa95f32f746a8af55625`. Yeni yöntem listesi oluşturma kapalıdır.

Sonraki hazırlama, inceleme, yakalama, doğrulama ve puanlama adımlarında [ilk kullanım kılavuzundaki](HARBOR28.md) `harbor28run.py` yerine `harbor28fix.py` kullanılır. Hazırlamanın son satırı `prepared.json` özetidir. Öncesindeki RCHECK ve ACHECK satırları özete katılmaz. `input.json` içinde özgün üretecin kimliğiyle birlikte `sha256.python_reference` alanı da saklanır. Hazırlama ve puanlamaya ait kaynak listeleri ek koşucu ve testin özetlerini içerir.
