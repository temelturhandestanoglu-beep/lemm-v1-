# Karanlık eşik ve ani aydınlanma

Yalnızca NumPy ile çalışan, iki vekil renk işlemini kullanan deney. V3, yerleşmiş durumda B+u gösterimidir. Gerçek ağ, oyun geçmişinin tamamı, güven onarımı, HDR dönüşümü ve GPU maliyeti burada yoktur.

```sh
python -B light.py --candidate reduced.py --names shade,chroma,lean --out light.json
python -B check_light.py light.json
```

bkontrol ve koruma yan yana olmalı. İsteğe bağlı `--candidate yol/model.py --names ad1,ad2` ek yöntemleri de aynı girdilerde ölçer. Her bir fonksiyonun girdileri mix.hybrid ile aynı sırada, çıkışı 0–1 aralığında RGB dizisidir. Çıktı sırası JSON içindeki methods alanında.

- **xgate** güncel X'in (R+2G+B)/4 değerini kullanır. Hybrid ekini ±2/255 ile sınırladıktan sonra `smoothstep(.06,.22,Y)` ile çarpar, B+u üzerine ekler ve sonucu 0–1'e sınırlar. Karanlıkta V3'e ve aydınlıkta hybrid'e dönmesi formülün sonucudur.
- **Veri** 88×46 düzlemde renkli doku, 76×36 ölçüm bölgesi. Luma verilen değere eşittir. wide ve fine işlemleri, iki başlangıç sırası ve A/B ham katkılarının dönüşümlü güncellenmesi koruma/quiet/quiet.py ile aynıdır. Ekran düzeltmesi geçmişe girmez. Güven 1 ve yaş 0.
- **Diziler** 11 sahne × 2 işlem × 2 sıra × 40 adım = 1.760. İlk sekiz adım ısınma, 1.408 adım ölçülür. dark, middle ve lit durgun düzlemdir. pan1 ve panSub ışığı malzemeye bağlı olarak 1 ve 0,375 piksel/adım taşır. sweep'te ışık dokuya göre ayrıca 1,25 piksel/adım ilerler. pulse ve blink sekiz adımın üçünde veya birinde parlaktır. low, mid ve high 0,06, 0,14 ve 0,22 çevresinde her adım ±2/255 yer değiştirir. Bu salınım özellikle A/B sırasıyla eşzamanlıdır. Son altı sahnede doku 0,375 piksel/adım ilerler.
- **Geçmiş çiftleri** 5 hedef × 2 işlem × 2 hız × 2 sıra = 40 çift. Sekiz adım boyunca bir kol 0,038, diğeri 0,288 aydınlıkta. Sonraki altı adımda iki kola birebir aynı giriş verilir. Toplam 40 × 2 × 14 = 1.120 adım ve 240 eş fark. six her koşulda altı adım ve iki sıra üzerinden RGB RMS'tir. fresh_A ve fresh_B yalnız ilk ortak adımı güncellenen katkıya göre ayırır. Fark iki güncelleme sonrasında kaybolur. Bu, kısa vekil belleğin özelliğidir.
- **Ölçek** 0–255 işlem kodu. temporal üç tam vekil geçiş hedefine göre hatanın önceki kareden hareketle taşınan hâliyle farkıdır. temporal2 iki geçişi hedef alır. phase iki başlangıç sırası arasındaki fark, added_step ise V3 üzerine gelen değişimin hareketle taşınan zamansal farkıdır. Kesirli taşıma doğrusal örnekleme hatasını da içerir. Her koşulda pikseller, kanallar ve adımlar birlikte RMS'e girer. mean_series ve mean_history koşul RMS'lerinin eşit ağırlıklı ortalamalarıdır. max_frame en yüksek tek adım RMS'i, peak en büyük kanal farkıdır.

## İlk üç yöntem

| Ölçüm | V3 | hybrid | xgate |
|---|---:|---:|---:|
| Karanlığa geçiş, six | 1,431 | 1,445 | 1,431 |
| Orta düzey, six | 2,342 | 2,498 | 2,421 |
| Aydınlığa geçiş, six | 2,502 | 2,665 | 2,665 |
| Kesirli kayma, temporal2 | 0,332 | 0,346 | 0,343 |
| Hareketli ışık, temporal2 | 0,721 | 0,818 | 0,863 |
| Üç adımlık ışık, temporal2 | 2,919 | 3,033 | 3,011 |
| Tek adımlık ışık, temporal2 | 2,848 | 2,693 | 2,568 |
| Üst eşik salınımı, temporal2 | 0,656 | 0,665 | 0,667 |

Durgun denetimlerde ve tam piksel kaymada üç yöntemin zamansal hatası sayısal tolerans içinde sıfır. Tek adımlık parlama iki hedefte de hafifliyor. Hareketli ışıkta xgate'in üç geçişe göre 0,869 değeri V3'ün 0,872 değerinden az farkla iyi görünse de iki geçişe göre hata büyüyor. Yalnızca üç geçiş hedefine bakmak bu gerilemeyi gizleyebilir.
