# Araştırma kayıtları

Bu klasör ürün değildir. Pakete girmez. 2.1.x boyunca yapılan ölçümlerin betiklerini, verilerini ve sonuç notlarını tutar.

- `renk/`: Görüntü korumasının CPU karşılığı ve WARP karşılaştırmaları. `renk/warp_karsilastir.py` ile `renk/sahne/` ana iş akışında (`lemmylevni-2.yml`) her push'ta çalışır.
- `renk/pasif/`: 2.1.4'ün her zaman açık renk ölçümü (`OptiScaler/dlssnr/amd/PassiveSdr.h`). `check.py` ölçümü WARP'ta işlemci karşılığıyla sınar ve `renk-sahne` işinde çalışır. `review.py OptiScaler.log`, günlükteki `LemmySDR` satırlarını ayar grubuna göre özetler: `*_nr_minus_in` NR'nin kaynaktan sapması, `*_out_minus_nr` görüntü korumasının etkisi, `*_out_minus_in` ekrana giden karede kalan sapma.
- `akis/`: Ara kare ve hareket araştırması. `akis/smooth_probe.py`, F5 Smooth düzeltmesini `smooth.yml` içinde doğrular.
- `n3-hareket/`: Derinlikli ve derinliksiz kamera hareketi (N3) denemeleri.
- `oyun-testi/`: 2.1.3 test paketinin kör oyun testi kayıtlarını okuyan araç.
- `renk/seviye-esleme/`: seviye eşleme; 18 Aralık'ta yayımlanmadı, 2.1.16'da "Ton ve renk eşleme" olarak ürüne girdi (GPU karşılığı, WARP testi, 1440p ve hareket değerlendirmesi).
- `performans/`: 18 Aralık performans araştırması: zamanın nereye gittiği, görüntüyü değiştirmeyen ve değiştiren seçenekler, beklentiler.
- `yol-haritasi-2026-12-19.md`: bütün oyun günlükleri, renk ve performans araştırması ve OpenNR konuşması üzerinden bir sonraki adımda kayda değer olanlar.
- `mod-guncellemeleri-2026-12-19.md`: 12–19 Aralık'ta NR modlarında ve upstream OptiScaler'da çıkanlar, Lemmylevni'ye etkisi ve lisans durumu.

**2.1.3 ana sürümünde kaldırılanlar:** Deneysel hareket düzeltmeleri (H1, kenar ve ters dönüş), kör oyun testi, pasif SDR ölçümü ve kare kaydı sürümü üründen çıkarıldı. Pasif SDR ölçümü 2.1.4'te menüsüz ve ayarsız olarak geri geldi. Bu klasördeki bazı betikler o kodu derler ya da onun log satırlarını okur. Bu yüzden artık çalışmazlar; sonuçları kayıt olarak duruyor. Kaldırılan kodun son hâli `work/lemmylevni-2.1` dalında `a24fb9cd` commit'indedir.
