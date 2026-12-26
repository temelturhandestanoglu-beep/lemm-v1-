# Geri çekilen nesne ve pozlama kontrolü

```bash
python3 -B exposure.py --candidate candidates.py --out evidence/exposure.json
```

`--smoke` tek vekil işlem ve tek başlangıç sırasıyla dosya yazmadan çalışır. `--candidate` verilmezse yalnız V3 denetlenir. Varsayılan kök bir üst dizindir. `--root` ile bagimsiz ve koruma dizinlerinin bulunduğu araştırma kökü seçilebilir. Test tasarımı yeni adaylara bakılmadan sabitlendi.

Sabit kamerada kehribar veya camgöbeği bir nesnenin sol kenarı her karede dokuz piksel sağa gider. Alttaki üç yüzey koyu kumaş, mozaik ve tel desenidir. Işık sabit kalır, kademeli artar, aniden artar veya aniden düşer. Aydınlanma değişimi kontrol ve nesneli akışta aynıdır. Dört hazırlık karesinin ardından yüzey üç kare örtülür. Dört sütun grubu birer kare arayla açılır. Her grubun kendi açılma anından itibaren aynı noktadaki altı kare ölçülür. Her noktada son örtülü kare ve sonrasındaki girdi eşitliği doğrulanır.

- İki vekil işlem, iki başlangıç sırası ve dört pozlamada kontrol ikişer nesneli akış arasında paylaşılır. 48 akış × 16 kare = 768 CPU adımı. 32 akış çifti × üç yüzey = 96 alt koşul. Her alt koşulda 216 nokta bulunur. Bu koşullar 96 bağımsız oyun sahnesi sayılmaz.
- `raw` kesirli 0–255, `rounded` her çıktıyı önce RGB8’e yuvarlayan ölçümdür. İki geçmişin farkında `rms` toplam hata, `color` R−G ve B−G farklarının RMS değeri, `step` ve `color_step` beş ardışık hata değişiminin RMS değeridir. `away` sıfırdan uzaklaşan hata miktarını ölçer. Yalnız hızlı sönme de yüksek `step` verebilir. `old` ve `overshoot` eski nesnenin son giriş rengi ile aynı andaki duvarın giriş rengi arasındaki yöne ve tersine düşen izlerdir.
- `edge` ilk açık karede nesneye en yakın iki sütunun, `interior` aynı dokuzlu grubun en uzak iki sütununun altı karelik RMS hatasıdır. İki grupta da 48 nokta vardır. Bu maske Vulkan’daki önceki kare maskesinden farklıdır. `target` nesneli akışın, kontrol yüzeyinde bağımsız üç vekil işlem uygulanarak hesaplanan hedefe uzaklığıdır. Nesnenin çevreye gerçek etkisini de içerebilir. `target_step` bu hatanın zaman içindeki değişimidir.
- `mean` alt koşul ölçümlerini eşit ağırlıkla ortalar. `worse` V3 değerini 10⁻¹⁰’dan fazla aşan koşulları sayar. Dizilerin sırası `names` alanındadır. `by_surface` her yüzeyi, `by_light` her pozlamayı ayrı verir. Tam güven ve sıfır yaşla çalışan CPU vekili gerçek oyun, duvar onarımı, FP16, NVIDIA hareket dizisi veya fiziksel GPU ölçümü içermez.
