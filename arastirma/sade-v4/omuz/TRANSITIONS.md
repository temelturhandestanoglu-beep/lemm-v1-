# Hareketli koyu duvarın iki geçmişi

```bash
python3 -B transitions.py --candidate candidates.py --out evidence/transitions.json
```

`--smoke` ilk vekil işlem ve ilk başlangıç sırasını çalıştırır, dosya yazmaz. `--candidate` verilmezse yalnızca V3 denetimi çalışır. Betik `../bagimsiz/directional.py` ile `../koruma/quiet/quiet.py` dosyalarını kullanır. Adayın `batch(t)` işlevi yöntem adından RGB dizisine bir sözlük döndürür. Adayın girdisindeki dördüncü alan önce boştur, sonra sahte bir renk dizisiyle değiştirilir. İki sonuç tam eşleşmelidir. V3 karşılaştırması ayrı hesaplanır.

Kamera dokulu, koyu bir duvarın önünde hareket eder. Yüzey pürüzü ve derz çizgileri duvara bağlıdır. Hafif ortam ışığı değişimi tüm akış boyunca sürer. Bir kol yalnız bu değişimi görür. Diğer kolda sekiz kare süreyle ek bir olay vardır.

- `colour` sıcak tondan soğuk tona geçer. RGB8 yuvarlamasından önce eklenen rengin (R+2G+B)/4 katkısı sıfırdır.
- `overlap` yüzeyden geçen sıcak ve soğuk ışıkları üst üste bindirir.
- `shadow` duvarın renk ayrıntılarını koruyarak geçici bir gölge oluşturur.

Sağ ve sol kamera yollarında kare başına 5/8 piksel kayma vardır. Üçüncü yolda kamera yavaşlar, olay biterken yön değiştirir ve geri döner. Ölçüm her karede aynı 38 × 22 dünya noktasını bir kez doğrusal örnekler. `raw` kesirli RGB değerlerini, `rounded` ise her ekran pikselini önce RGB8'e yuvarladıktan sonraki değerleri kullanır. Her ikisi de 0–255 ölçeğindedir.

**Eş farkı.** `pair` iki kolun girdilerinin yeniden eşleştiği ilk altı karedeki çıktı farkını ölçer. Son eski ışığın yönü her dünya noktası için son farklı giriş çiftinden alınır. `old` bu yönde, `overshoot` ters yönde kalan miktardır. `age_rms` altı karenin her biri için ayrı ölçülür. İlk ortak kareye geçiş bu altı kare arasındaki beş değişime dahil değildir.

**Hedef farkı.** `target`, olaylı koldaki 8 + 6 karenin her birinde aynı girişe geçmişsiz uygulanan üç vekil geçişle çıktı arasındaki farkı ölçer. Olay bitişi dahil on üç değişim ölçülür. Bu ikinci kontrol önemlidir. Yalnızca güncel girişi gösteren bir yöntem eş farkını sıfıra indirir fakat görüntü etkisini tümden kaybedebilir.

`rms` kanal hatasının, `step` her ardışık hata farkının RMS değeridir. `color_step` R−G ve B−G, `luma_step` ise (R+2G+B)/4 üzerinden hesaplanır. İşaretli hata e için `away`, (|eₜ−eₜ₋₁| + |eₜ| − |eₜ₋₁|)/2 ortalamasıdır. `back` toplam mutlak değişimden ilk ve son değer arasındaki mutlak farkı çıkarıp ikiye ve geçiş sayısına böler. Tek yönde hızla azalan bir hatanın `step` değeri yüksek olsa bile `away` ve `back` sıfırdır. Sürekli kalan iz için ayrıca RMS gerekir.

İki vekil işlem, iki başlangıç sırası ve üç kamera yolunun her birinde üç olay aynı kontrolü paylaşır. Sonuçta 36 çift, 48 akış, altı hazırlık karesi dahil 960 adım vardır. Eş farkı 216 kare ve 180 geçişte, hedef farkı 504 kare ve 468 geçişte ölçülür. Tekrarlanabilirlik denetimleri sayılara dahil değildir. `mean`, `by_camera` ve `by_event` koşulları eşit ağırlıkla ortalar. `peak` en büyük hatayı korur. `cases` her koşulu ayrı saklar. Her sayısal dizide yöntem sırası `names` alanındadır.

Sahne sentetiktir. Tam geçmiş güveni ve sıfır yaş varsayılır. Ham katkıların dönüşümlü yenilenmesi sebebiyle son ortak karede iki kolun eşit olması beklenir. FP16, Look geçmişi, duvar onarımı, gerçek ağ, kare süresi veya giriş gecikmesi burada ölçülmez.
