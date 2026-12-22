# Tekrar çalıştırma

Başlangıç dizini bu klasörün üstü olan `isik-ayrimi`. Yalnızca yayımlanan sonuçları doğrulamak için Python standart kitaplığı yeterli.

```bash
python v2/stats.py --verify
python v2/audit_v2.py --verify
```

İkinci betik önceki Komşu'nun yayımlanmış sayıları ile aynı girdide tekrarlanan Sade ve Komşu ölçülerini de denetler. Ön kayıt kararı beş doğru/yanlış değerle döner. Betiğin başarılı çıkması adayın bütün eşikleri geçtiği anlamına gelmez.

## Ortam ve girişler

[İlk deneydeki kurulum](../TEKRAR.md) kullanıldı. Aynı 470134b9 tabanı, 2432a554 yamaları, eb1c321c öğretmeni, otomatik maskeli büyük Silver, yazılımsal Vulkan. Çalışma dizinini model ve önceki dev kayıtlarıyla hazırlayın. Sade'nin eski 40 numaralı nesneli koşusu, yeni toplayıcının ilk karşılaştırmasıdır. `v2/cache/` ve `v2/rows/` başlangıçta boş olmalıdır. Model, özel resimler, ara ekranlar ve ikililer yayımlanmadı.

```bash
source v2/env.sh
mkdir -p v2/cache v2/rows
python v2/unseen.py
python v2/motion_unseen.py
python v2/pilot.py > pilot-yeni.csv
python v2/pilot2.py > pilot2-yeni.csv
python v2/motion_stress.py > hareket-eski.csv
python v2/test_motion.py > hareket-yeni.csv
python v2/subpixel_test.py > hareket-onarim.csv
python v2/confirm_motion.py > hareket-ek.csv
for shard in 0 1
do
    python v2/capture_v2.py "$shard"
done
python v2/evaluate.py dev
python v2/evaluate.py test
python v2/evaluate.py stress
python v2/recheck.py
python v2/vk/verify.py > hareket-vk.csv
python v2/vk/color.py > renk-vk.csv
python v2/vk/full.py > v2/vk/full.csv
python v2/stats.py --collect
python -c 'from v2.stats import combine; combine("recover")'
python v2/audit_v2.py
```

Tekrarlamada kayıtlı sonuçları korumak için ayrı çalışma kopyası kullanın. `v2/evaluate.py` ve `v2/vk/full.py` hazır ağ kayıtları gelene kadar bekleyebilir. Yeni kayıt üretme aşamasıyla paralel de çalışabilir. İki işçinin her biri dört CPU çekirdeğinde çalıştı. Zamanlar oyun hızı olarak değerlendirilemez.

## Ölçü alanları

- `dev.csv` 20–29 ve 40–47 geliştirme sonuçları. `test.csv` 60–67 yeni ana sınav. `stress.csv` dört sahnede ağ dahil bozuk akış. `recover.csv` aynı bozuk akışlarda araştırma amaçlı ayrı ekran onarımı.
- `phase=0` ilk açılış B, `phase=1` ilk açılış A, `phase=-1` her karede birinci geçişi ölçen Ekstrapolasyon.
- `dir` eski nesne rengine doğru, `inv` ters yönde, `area` her yönde en az 2,3 Lab birimi farklı alan yüzdesidir. `strength` yönsüz max(0, ΔE − 1). Sayı eki 1–7. yaş, early 1–2, late 3–7, all 1–7. Ölçümler başlangıçta açılıp yedi kare boyunca rengi sabit ve görünür kalan aynı yüzey noktalarındadır. İkiz RGB t=3 ile eşitlenir. İlk açılışta hareketler farklı olabilir.
- `err, chroma, flick, edge` CSV'de kod² cinsinden iki referansa karşı hata çarpımları. Tabloya geçerken sıra ve sahne ortalamasından sonra karekök alınır. `edge` görünür sabit alandaki yatay ve dikey geçişler, `flick` hareketle hizalanmış hata ikinci farkı bölü dört. `local1, local2` yalnız sabit noktalardaki tam renk hatalarıdır.
- `power, cpower, intensity` nesneli/nesnesiz açılan şiddet, eş uzaklıkta hiç kapanmamış kontrol ve işaretli fark. `outside` kaynakta yaş etiketi sıfır olan yerde değişim sayısıdır. Etiket ışık olaylarını da kapsadığından gerçek yanlış alarm sayısı için hareket tablosu kullanılır.
- `motion_stress.csv, test_motion.csv, subpixel.csv, confirm_motion.csv` ağdan bağımsız konum sayımları. İdeal hareket tamsayı. ±0,75 gürültü, her pikselin x ve y bileşenlerine bağımsız düzgün dağılmış hata ekler. Yarı çözünürlük tam çözünürlük birimlerini koruyan 2×2 alan ortalaması ve çift doğrusal büyütme. Vektörler ağdan ve shader'dan önce FP16'ya yuvarlanır. Çalışma sınırlı sayıda sentetik hata türünü kapsar.
- `vk/full.csv` üç hesaplama shader'ı için zincirleme denetim. İlk aşamada filtrelenmiş vektörler, açılma ve yaş alanlarının, ikinci aşamada yerel önerinin birebir eşit olması gerekir. Ekran RGB'sinde yalnız etkin piksellerde en fazla bir bitişik FP16 adımına izin verilir. Ek Recover deneyi NumPy hesabıyla sınırlıdır.

## Kenar incelemesini tekrarlama

Bu bölüm ana sonuçlar görüldükten sonra eklendi. Aday seçimi yapılmadı.

```bash
source v2/env.sh
for shard in 0 1 2
do
    python v2/edge.py "$shard"
done
python v2/edge_report.py --collect
python v2/edge_report.py --verify
```

Sabit koşullar için ana kayıt [KURAL.md](KURAL.md), ayrı hareket deneyi için [EXTRA.md](EXTRA.md) dosyasıdır. `v2/inspect_dev.py` yalnız eski dizilerin renk düzeltmesini ayrıştırır. `v2/pilot.csv` ve `v2/pilot2.csv` ayar geliştirmede kullanılan seçenekleri saklar.
