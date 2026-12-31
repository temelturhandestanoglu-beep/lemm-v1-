# R42 • tam çözünürlükte geliştirme tanısı

Sekiz field geliştirme ailesinin ilk karesi (k=0) ayrı ayrı 1920×1080 ve 2560×1440 ışınlarıyla yeniden hesaplandı. Daha önce kaydedilmiş 16 dosyanın X, T, X₀, T₀, yüzey kimliği ve ölçüm kodu özetleri, sınıf sayıları ve ham MAE değerleri doğrulandı. X doğrusal RGB FP32 olarak tek seferde kurulu R42 C++ CPU uygulamasına verildi. Böylece ölçer tüm görüntüyü gördü. Çalıştırılabilir dosya ve ağırlıklar çalışmanın başında ve sonunda client.audit ile doğrulandı. Görüntü kaydedilmedi. Kareler sabit. Hareket, oyun hızı ve kör genelleme bu tanının kapsamı dışında.

Hatayı her RGB bileşeninin T'den mutlak farkı üzerinden hesapladık. Δ = MAE(R42) − MAE(karşılaştırma). Eksi değer iyileşme demektir. Tüm pikseller ortalaması öndeki silueti de içerir. Altı malzeme ortalaması silueti dışarıda bırakır ve her sınıfa eşit ağırlık verir. Sonra sekiz ailenin ortalaması alınır. Sayısal kayıtta farklar için %95 yüzdelik aralık, 2027 tohumu ile sekiz ailenin yerine koyarak 4.000 kez yeniden örneklenmesinden geliyor. İki çözünürlük aynı ailelere aittir.

## Tekrarlama

G2 kökünde aynı R42 kurulumu gerekir. Komutlar oyun başlatmaz. İlk ikisi yeni çalışma kayıtları üretir. Son komut depodaki sayısal kaydı ve kontrollerin örnekleme yöntemini sınar.

```sh
export PYTHONPATH=s32/next:s32:. PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m field.native42 .work/n42-rows
python3 -m field.native42_report .work/n42-rows .work/n42-replay.json.gz
python3 -m unittest field.test_native42 -v
```

## Tam kare sonuçları

| Bölge | 1080p X | 1080p R42 | Δ | 1440p X | 1440p R42 | Δ |
|---|---:|---:|---:|---:|---:|---:|
| Ten | 0,018715 | 0,018718 | 0,000003 | 0,018716 | 0,018718 | 0,000002 |
| Saç | 0,008397 | 0,008372 | -0,000026 | 0,008400 | 0,008374 | -0,000026 |
| Kumaş | 0,017101 | 0,012820 | -0,004281 | 0,017100 | 0,013483 | -0,003617 |
| Metal | 0,056662 | 0,056502 | -0,000160 | 0,056667 | 0,056528 | -0,000139 |
| Taş | 0,018126 | 0,015742 | -0,002384 | 0,018127 | 0,016341 | -0,001786 |
| Bitki | 0,012218 | 0,008642 | -0,003576 | 0,012221 | 0,008811 | -0,003410 |
| Siluet | 0,000000 | 0,000009 | 0,000009 | 0,000000 | 0,000007 | 0,000007 |
| Altı malzeme | 0,021870 | 0,020133 | -0,001737 | 0,021872 | 0,020376 | -0,001496 |
| Tüm pikseller | 0,021292 | 0,019667 | -0,001626 | 0,021294 | 0,019896 | -0,001398 |

1080p için tüm piksel ortalaması 8/8 ailede iyileşti. Fark aralığı [-0,001998, -0,001294].
1440p için tüm piksel ortalaması 8/8 ailede iyileşti. Fark aralığı [-0,001737, -0,001118].

## Aynı iç piksellerde S32 ve G32

Karşılaştırmalar için her sınıftan her karede 256 farklı piksel seçildi. İki piksellik dış kenar hariç, tohum [391, aile dizini, genişlik]. S32 ve G32 için 5×5 yamanın yalnız merkezini kullandık. Bu iki ağda ardışık iki 3×3 katman sonrasında 1×1 çıkış var. Merkez hesabı tam alıcı alanı içeriyor. X ve R42 aynı konumlardaki tam kare sonuçlarıdır. Tabloda altı malzemenin eşit ağırlıklı örnek ortalaması var.

| Çözünürlük | X | S32 | G32 | R42 | Δ S32 | Δ G32 |
|---|---:|---:|---:|---:|---:|---:|
| 1080p | 0,022084 | 0,022101 | 0,021099 | 0,020331 | -0,001770 | -0,000768 |
| 1440p | 0,021561 | 0,021756 | 0,020584 | 0,020073 | -0,001683 | -0,000511 |

Tam karede kazancı en çok kumaş, bitki ve taş sağladı. Tende ve siluette iki çözünürlükte de sekiz ailenin tamamında küçük kötüleşme var. Metalde sekiz ailenin dördünde iyileşme görüldü ve eşli farkın aralığı sıfırı kapsıyor. Kayıt `native42.json.gz` içinde. Kontrol örneklerinin ortalamaları tam kare geneline taşınmamalı.
