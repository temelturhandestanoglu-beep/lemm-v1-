# Kesirli tarama ve dur-kalk sınaması

CPU sınaması. Her karenin kaynağı analitik sabit çizgiler ve yumuşak desenler. Kamera 8 adım sağa, 8 durgun, 8 sola, 8 durgun. Ekran kenarlarından uzak merkezi 64 × 36 alan ölçülür. 8 hız, 2 sentetik işlev, 2 ilk sıra, 32 adım. 1.024 kare durumu, ilk 2 ısınma adımını çıkarınca 960 ölçüm ve 928 ardışık fark. Bütün yöntemler aynı geçişleri paylaşır. Her yeni adımda iki ham katkı önceki kareden yatay vektörle yeniden taşınır. Kesirli hızda doğrusal örnekleme kullanılır. Sonuç yalnız ekran için hesaplanır.

```sh
python -B slowpan.py --candidate ../model.py --out slowpan.json
```

Yöntem sırası v3, raw, both, center, blend. raw ikinci geçişte ölçülen ham katkıyı kullanır. Bu, bazı piksellerde A ve B görüntülerinin kırpılmış farkını kullanan quiet.py içindeki genel cross değerinden farklıdır. Bu taramada trust=1 ve age=0, dolayısıyla center ile raw aynı sonuç verir. Gerçek Sade yaş ve güven hesabı, öğrenilmiş model, Vulkan ve performans bu deneyde yoktur.

results her hız ve işlevin sonucunu ayrıca saklar. summary iki işlevin eşit ağırlıklı ortalaması. counts içindeki worse ve better sayıları hız × işlev düzeyinde, iki ilk sıra aynı RMS'de. Bir sonuç diğerini 10⁻⁸ koddan fazla aşarsa gerileme sayılır. Ölçülerin tümü 8 bit kod biriminde. rgb vekil üç geçişe karşı hata, temporal bu hatanın hizalanmış ardışık farkı, phase aynı anda zıt başlangıç sıralarının farkıdır. start_stop 9–10, 17–18 ve 25–26. adımları kapsar. transition ilk duraklama ve yeniden hareket anları olan 9, 17 ve 25. adımlar. brake 9 ve 25. adımlar, restart 17. adım. cruise ve rest bu altı geçiş karesi dışındaki hareketli ve durağan anlardır. peak_frame_error en yüksek tek karelik geçici RMS. Sonuçların aynı bilgisayarda tekrarı için sha256 alanında kaydedilen kaynaklar gerekir.

Hızlı harekette ekran dışından taşınan örnekler sonucu etkilemesin diye bütün hızlarda her iki yandan 12 sütun dışarıda tutuldu. Bu sebeple quiet.py ana taramasından farklı bir merkez alan kullanılıyor. 0,375 piksel/adım için aynı 64 × 36 alanla quiet.py içindeki bağımsız birikim karşılaştırıldı.
