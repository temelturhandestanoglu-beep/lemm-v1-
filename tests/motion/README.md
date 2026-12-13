# F5 hareket motoru, WARP testi

`warp.cpp`, üründeki F5 hareket motorunu (`OptiScaler/dlssnr/amd/F5Flow.cpp` ve `legacy_motion`) Windows'un yazılım GPU'sunda (WARP) çalıştırır. `f5_warp.py` ona iki sahne verir:

- **Kayan doku:** Her karede 6 piksel sola kayan rastgele bir doku. F5'in geçerli saydığı karelerde, kenarlardan uzak bölgede hareketin ortancası 6 piksele 1 pikselden yakın, düşey hareket 1 pikselden küçük olmalıdır.
- **Duran doku:** Aynı kare tekrar eder. Geçerli karelerde hareketin ortancası 0,5 pikseli aşmamalıdır.

Ana iş akışında (`lemmylevni-2.yml`, `hareket` işi) her push'ta çalışır. Bu bir çalışma testidir, kalite ölçümü değildir. F5'in kaynakları ayrıca kilitlidir (`tests/lemmylevni2/fg-korunan.txt`, `smooth_lock.py`). `arastirma/akis/f5_probe.cpp`, `warp.cpp`'nin `main()` öncesindeki yardımcılarını kullanır.

**Oyunda doğrulanmadı.** WARP gerçek ekran kartı değildir. Bu düzenek XeFG ara karelerini ve ekrana çıkan görüntüyü ölçmez.

2.1.2–2.1.3 test paketlerindeki deneysel hareket düzeltmeleri (H1, kenar ve ters dönüş) ve onların testleri 2.1.3 ana sürümünde kaldırıldı. Ölçüm sonuçları `arastirma/akis/` altında, kodları git geçmişinde duruyor.
