# PRISM37 · Bağımsız C++ denetimi

[Ön kayıt](PRISM37-PLAN.md) · [Yakalama](prismrun37.py) · [Birincil Python puanı](prismscore37.py) · [C++](prismcheck37.cpp) · [Denetim](prismcheck37.py)

Puanlayıcının dünya adreslerini ekran konumuna dönüştürme kodunu ve toplama işlevlerini paylaşmayan bir okuma. Açılma merkezi listesini aynı dondurulmuş üreticiden alır. Açılma tanımının doğruluğu bu ikinci okumadan bağımsız bir varsayımdır. Denetim için yeni ağ çağrısı yapılmaz.

* İki ağda, iki hızda, sekiz durumda ve üç yöntemde tam kare RGB8 arşivinden başla. Yöntemi ve durumu bayt konumuyla seç. Dünya sütunundan o kareye ait kamera kaymasını çıkar. Ayna durumunda ekran adresini yansıt. Hareket zamanını, dizinin hızını ve satır sırasını denetle.
* Altı yaştaki ekran adreslerinin ve olay/temiz çiftinin SHA-256 sonuçları Python puanlayıcıyla aynı olmalı. Ham arşivi okuma öncesi ve sonrası yeniden doğrula.
* Piksel bazında işaretli farkları, iz, renk ve hareket toplamlarını, uzaklaşma, yakınlaşma, sıfırı geçme, toplam değişim, ortak RGB hareketi, sabit renkte yeni adımlar, aynı açılma zamanına sahip 3×3 komşulukta taşma işaretleri ve en yüksek piksel enerjisini ayrı hesapla. Adım sütunlarında ilk yaşın karşılığı yok. C++ günlüğündeki ilk sıfır yalnız bu sütunlarda işarettir.
* Tamsayılar birebir aynı olmalı. MAE, RGB RMS, karşıt renk RMS, hareket RMS ve uzaklaşma ortalamaları için farkın mutlak değeri 10⁻¹⁰ altında olmalı. Her ağ/hız/durum/yöntem için bağımsız günlük satırını sakla. Bir uyuşmazlık bile kararı geçersiz kılar. 5×5 pencereler, yön/kılavuz eşleri ve ayrıntı denetimleri ayrıca Python puanlayıcısına aittir.

```sh
source /workspace/scratch/env.sh
python3 -B -m unittest test_prismcheck37
```

Beş yapay sınamada yalnız uydurma 38×19 matrisler kullanılır. İlk tam görüntüden önce denetleyicinin üç kaynağı da yakalama kilidine girer. İlk tam ölçümde iki Python puanı eşleşince, kayıt zincirinden alınan bağımsız SHA-256 değerleriyle çalıştırılır.

```sh
python3 -B prismcheck37.py "$ROOT" "$PREP" "$RECORD" "$SCORE_FILE" "$SCORE_SHA" "$OUT/check.json"
```
