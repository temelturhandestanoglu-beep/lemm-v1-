# 16. seri · Aynı V3 noktalarında yuvarlama

**FP16’yı kaldırmak 192 çizgi koşulunda renk sıçramalarını çözmedi.** Önceki [ana sınav](evidence/lines_spectrum.json) ham ve yuvarlanmış V3 için ayrı sabit noktalar seçiyor. Ham görüntüde Iris ve Topaz’da yeni adım görülmemesi, ekrandaki olayların hepsini son dönüşümün ürettiğini düşündürebilir. Bu çıkarım doğru değil.

[Yeni tanıda](spectrumround.py) V3’ün FP16 ardından RGB8 çıkışının R−G ve B−G farklarını değiştirmediği adımlar baştan sona aynı. Eksen’in iki renk ve boş yüzey örnekleri ayrı izlendi. RGB farkları, bir pikseldeki iki ayrı koşunun farkı üzerinden ölçülüyor. Her aşamada iki ardışık karede bu farkın iki bileşeninden en az birinin bir kodu aştığı konumlar sayıldı. Sırasıyla ham, yalnız FP16, doğrudan RGB8, FP16 ardından RGB8. Her olayın hangi aşamalarda görüldüğü [16 ayrı alt grupta](evidence/spectrumround.json) saklanıyor.

| İki renk | Ham | FP16 | Doğrudan RGB8 | FP16 → RGB8 | Eklenen | Kaybolan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 8 | 8 | 0 | 0 | 0 | 0 |
| Shield | 258 | 258 | 194 | 196 | 2 | 0 |
| Prizm | 262 | 262 | 270 | 266 | 2 | 6 |
| Amber | 266 | 266 | 270 | 266 | 0 | 4 |
| Iris | 16 | 16 | 72 | 70 | 2 | 4 |
| Topaz | 28 | 28 | 68 | 68 | 0 | 0 |

Son iki sütun doğrudan RGB8’den FP16 → RGB8’e geçerken eklenen ve kaybolan konumlar. Iris’te 70 olayın yalnız dördünde, Topaz’da 68’in 16’sında adayın ham adımı da bir kodu geçti. Her iki adayda da 24 olayın V3 kontrolü ham uzayda da tam sabitti. İki kodlamada aynı toplamın alınması tek başına aynı noktaları garanti etmiyor. Topaz’da iki yönde de değişim sıfır.

Boş yüzeyde Iris 98’den 94’e indi. Topaz 100’de kaldı, dört konumda yeni olay çıktı ve dört konum kayboldu. 2.304 koşullu [geniş sınavda](evidence/transfer_spectrum.json) standart çıkış sırasıyla 552 ve 670 renk adımı, 470 ve 822 boş yüzey adımı verdi. İki aday da sıfır koşulunu karşılamadı.

## Karşı deney

[Önceki ortak yuvarlama](QUANT.md) aynı görüntülerin renk farklarını tamsayıya taşıdığında Iris’te 70 olayın tamamı kalktı, ancak 32 başka konumda olay oluştu. Topaz’da 56 olay kalktı ve sekiz olay eklendi. Bu sayılar yalnız karşı deneydir. Ortak yuvarlamanın özgün kanal sınırlarını koruyacağı garanti edilmediği için aday çıktısına uygulanmadı.

~~~sh
python3 -B spectrumround.py --rerun
python3 -B spectrumround.py
~~~
