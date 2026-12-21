# Ağ girişindeki geçmişi sınama

[history.py](history.py), Hızlı 2 Geçiş’in modele verdiği hizalanmış önceki görüntüyü iki sentetik filtreye okutur. Hareket vektörleri vardır, tam sahne derinliği verilmez. Güç 2,00 ve 3,00 ayrı çalışır. [Yüzey testiyle](README.md) aynı Linux ortamında ilk klasöre 2.2 ana paketinin, ikinciye adayın tam RenoDX SPIR-V dosyalarını koyun.

```bash
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
python3 -B tests/fast_surface/history.py ../spv-22 ../spv-aday --strict --strict-frame --jobs 1 --weight .08
```

- `--strict` ön planın açtığı bölgede ilk dört kare boyunca tek bir kanal farkını bile reddeder. `--strict-frame` girdiler aynı olduktan sonraki tüm ekranda eşitlik ister. İkisi de verilmezse test yalnızca ölçümleri ve temel kontrolleri çalıştırır.
- `--weight 0` geçmiş katkısını sıfırlar. `--fp16` doğrusal RGBA16F yolunu seçer. Varsayılan SDR’dir.
- Her güçte iki filtrenin sonuçları birlikte verilir. `changed` açılan bölgede, `postChanged` tüm ekranda farklı kanal sayısıdır. Adayda fark kalırsa filtre, sahne ve eşitlenmeden itibaren her karenin sayısı ayrıca yazılır.

Geçici test programı `Stage::network_motion().history` görüntüsünü salt okunur bağlar. Yeni filtre sonucu ile geçmiş arasındaki en büyük mutlak kanal farkı 0,035’e kadar olduğunda geçmiş ağırlığı varsayılan olarak %8’dir. Ağırlık 0,150’ye kadar yumuşak biçimde sıfıra iner. İki renk eşitse çıktı değişmez. Sıfırlamada geçmiş katkısı yoktur. Normal karede geçmişin gelmemesi hata sayılır.

Bu ağırlık deney için seçilmiştir. Eğitilmiş modelin gerçek geçmiş tepkisi bilinmiyor. Ölçümler oyun içindeki iz görünürlüğünü, kare üretimini veya performansı göstermez.
