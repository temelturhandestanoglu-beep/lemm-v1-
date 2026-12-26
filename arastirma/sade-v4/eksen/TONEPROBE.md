# Komşu rengi ve merkez parlaklığı

```bash
python3 -B toneprobe.py --candidate axis.py --out evidence/toneprobe.json
```

Betik eksen dışında çalıştırılıyorsa `--root` ile arastirma/sade-v4 dizinini belirt. Gereksinim NumPy.

## Tasarım

Merkezin (R + 2G + B) / 4 değerini 12’den 230’a kadar birer kod değiştiriyoruz. Bu sayı V4’ün geçiş katsayısında kullandığı düzeyi ifade eder. Her düzeyde gri ve üç ayrı renk tonu kullanılıyor. İlk iki katkıyı iki vekil modelle tek renkli 5 × 5 alanlarda hesaplıyoruz. Sonra bu katkıları bütün piksellerde sabit tutarak komşu girdisini değiştiriyoruz. Geçmiş durağan, hareket sıfır, ilk geçiş sırası etkin. Sonuç yalnız görüntüye uygulanan düzeltmenin duyarlılığını ölçüyor.

Tek komşuda sağdaki piksel, çift komşuda sağdaki ve alttaki pikseller değişiyor. Her yönde karşı taraftaki en az bir komşu merkezle aynı. Bu nedenle V3’ün karşılıklı parlaklıkları kullanan kenar kuralı her seferinde aynı sonucu vermeli. Betik V3’te bu eşitliği ham RGB verisinde bütün ölçümler için doğruluyor.

Dört renk çiftinin her birinde 2126 R + 7152 G + 722 B toplamları eşit. Renk değiştirilirken korunan bu ağırlıklı parlaklık, merkez düzeyini sınıflandıran yukarıdaki formülden farklı. Her komşu düzeni için toplam 219 düzey × 4 ton × 4 çift × 2 model = 7.008 renk karşılaştırması var. Ayrıca her iki rengi komşunun değişmediği düz yüzeyle ayrı ayrı karşılaştırıyoruz.

## Sonuçların anlamı

- `hue` eş parlaklıktaki iki renk arasında merkezde oluşan R−G ve B−G farkını ölçer. `empty` her rengin boş yüzeyden farkını ölçer. İkincisinde giriş parlaklığı da değişebilir.
- `raw` kesirli 8 bit kodları, `fp16_rgb8` FP16’dan geçip RGB8’e yuvarlanan sonucu verir. `rms` iki renk ekseni ve bütün denemeler üzerinden hesaplanır. `peak` iki eksendeki en büyük mutlak farktır. `changed` en az bir eksende farkın 10⁻¹⁰ kodu aştığı, `over1` bir kodu geçtiği karşılaştırma sayısıdır.
- `dark` 12–28, `transition` 29–63, `bright` 64–230 kod aralığıdır. `all` bu üç grubun toplamıdır.

İlk 16 adayda, 64 kod ve üstünde renk takası iki komşuyla 5.344 durumda 1.716 yuvarlanmış renk farkı üretti. Bunların 686’sı bir kodu aştı. Equal için merkez RGB (74, 73, 64) ve fine modelinde iki komşunun (152, 88, 66) ile (87, 105, 89) arasında değiştirilmesi R−G yönünde 5,73225 kodluk ham fark üretti. Koyu aralıkta Equal’ın iki komşu düzeninde de aynı test sıfır fark verdi.

Bu yapay deney komşu renginin tek başına merkezde fark üretebildiğini gösteriyor. Oyunda bunun görülme sıklığını, titremeyi, iz süresini veya FPS’yi ölçmüyor.
