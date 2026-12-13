# Araştırma kayıtları

Bu klasör ürün değildir. Pakete girmez. 2.1.x boyunca yapılan ölçümlerin betiklerini, verilerini ve sonuç notlarını tutar.

- `renk/`: Görüntü korumasının CPU karşılığı ve WARP karşılaştırmaları. `renk/warp_karsilastir.py` ile `renk/sahne/` ana iş akışında (`lemmylevni-2.yml`) her push'ta çalışır.
- `akis/`: Ara kare ve hareket araştırması. `akis/smooth_probe.py`, F5 Smooth düzeltmesini `smooth.yml` içinde doğrular.
- `n3-hareket/`: Derinlikli ve derinliksiz kamera hareketi (N3) denemeleri.
- `oyun-testi/`: 2.1.3 test paketinin kör oyun testi kayıtlarını okuyan araç.

**2.1.3 ana sürümünde kaldırılanlar:** Deneysel hareket düzeltmeleri (H1, kenar ve ters dönüş), kör oyun testi, pasif SDR ölçümü ve kare kaydı sürümü üründen çıkarıldı. Bu klasördeki bazı betikler o kodu derler ya da onun log satırlarını okur. Bu yüzden artık çalışmazlar; sonuçları kayıt olarak duruyor. Kaldırılan kodun son hâli `work/lemmylevni-2.1` dalında `a24fb9cd` commit'indedir.
