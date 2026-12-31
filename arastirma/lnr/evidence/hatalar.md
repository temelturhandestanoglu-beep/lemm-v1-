# Sorun günlüğü

* scene-visibility-01, veri. İlk ayrışma slate-2 kare 9, öncesi 8. [Tekrar ve düzeltme](../docs/veri.md).
* controls-00, ilk araç testinde tools.metrics henüz yoktu. Uygulama sonrası 11 temiz ve yapay kusur denetimleri [geçti](controls.json).
* guidance-01, model. Eğitimin ilk taslağında A4 ile A2 arasındaki tek fark kılavuz olması gerekirken güven kuralı da değişiyordu. `python -m unittest discover -s tests -p test_model.py` içindeki test_consistent_guidance_control üç kareli aynı temiz örnekte farklı piksel kaybı verdi (0,03446322 ve 0,03446024). İkinci karede geçmiş devreye giriyordu. Her iki eğitim aynı kapı ve rastgele örnekleme sırasına alındı. Aynı test, 7 adımlı kesinti ve boyut testi geçti. A2 düz karışımı yalnız çıkarım deneyi olarak ayrıldı.
