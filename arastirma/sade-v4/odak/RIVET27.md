# Aynı merkezin artımlarını eşleme · 3,00

[Ön kayıt](RIVET27-PLAN.md) · [Kod](rivet27.py) · [Üç grubun karşılaştırması](evidence/rb27a_matrix.json) · [Adrese göre olaylar](evidence/rivetsteps27.json) · [Statik sayım](evidence/rivet27cost.json)

Eski 36 koşulun hepsi geliştirme için kullanıldı. Her aday tek GLSL kaynağından iki SPIR-V ile ölçüldü. Her yeni adayda iz, dalga ve renk ortalamaları 36 koşulun tamamında V3'ten düşük. Tüm yeni modellerde en yüksek tek adım kareleri toplamı eski sekiz koşulda 245, kamera grubunda 722, çift saçakta 1445 kod². Filament'in bu uç değeri düzelmedi. Sonuçlar dondurulmuş [Filament sınavından](FENER27.md) ayrı.

|Aday|Filament'e göre üç ortalamada da daha iyi|Ham çift aynı|V3 sabitken >1 renk adımı|Taşma işareti|Matematik komutu|
|---|---:|---:|---:|---:|---:|
|Filament|0|36|10500|2111|11266|
|Rivet|20|16|9586|2078|11275|
|Latch|28|5|9487|2077|11275|
|Tenon|28|8|9494|2077|11269|

Latch'in toplamı Tenon'dan yedi olay daha düşük. Ancak Latch base/dark/walk30, alt/flat/walk30 ve alt/dark/walk30 üzerinde Filament'e göre renk RMS kaybetti. İkisinde iz, birinde dalga arttı. Tenon üç ölçümde de Filament'i hiçbir koşulda geriye götürmedi. Yeni renk sıçramaları yine sıfırdan çok yüksek. Statik komut sayımı oyun FPS'ini vermez.

## Hangi sıçramalar kayboldu?

İki saçak girdisinde V3'ün rengi aynıyken bir kodu aşan geçişler. Sütunlar altı açık yaştaki beş ardışık adımı gösteriyor. [Betik](rivetsteps27.py) burada sıçrama bitlerini aynı merkez ve aynı yaş üzerinden karşılaştırır.

|Yöntem|1→2|2→3|3→4|4→5|5→6|Toplam|
|---|---:|---:|---:|---:|---:|---:|
|Filament|1995|1018|485|345|4|3847|
|Rivet|1995|914|58|24|4|2995|
|Latch|1995|902|22|4|4|2927|
|Tenon|1995|905|22|4|4|2930|

Filament'teki 3847 adresten Rivet'te 852, Latch'te 920, Tenon'da 917 olay kayboldu. Yalnız bu 16 koşulda ve yalnız bu olay tanımında, Filament'te bulunmayan yeni olay sayısı her üçü için sıfır. Tel merkezlerinde ilk 1218 olayın hepsi kaldı. İkinci aralıkta 874'ten 770'e indi. Üçüncü ve dördüncü aralıktaki 427 ve 321 olay artık yok. Beşinci aralıkta iki ölçümde de tel üzerinde olay yok. Yeni hedef ilk iki açık yaşta henüz merkezden artım çifti oluşmamışken yanlış rengi büyütmemek.
