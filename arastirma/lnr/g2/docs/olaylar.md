# Tek olaylı koruma deneyleri

`stress2.sweep(fn)` geçmişsiz ve arayüz işleme kapalı bir uzamsal dönüşüm bekler. Sekiz karede bir sabit zemin, tek olay ve aynı zemine dönüş vardır. 13 sıra bir toplu çağrıda, 40×48 pikselde işlenir. Her sırada yalnız bir etken değişir. Düz koyu duvar, hareketli tel, parlak pencere, duman, flaş, patlama, yaralanma rengi, hareket bulanıklığı, nişangâh, silah, harita, altyazı ve yarı saydam menü temsilleri kullanılır. Bunlar bağımsız oyun örnekleri değildir.

Bu testte hedef X'in korunmasıdır. RGB mutlak farkı ve ek kırpılan kanal oranı olayın etkin alanında ölçülür. `excess_delta` olaydan etkilenen ardışık örneklerin girişi aşan değişiminin mutlak büyüklüğüdür. `return_mae`, olay bittiğinde ilk çıktıyla aynı girişin yeniden işlenmesindeki farktır. Durumsuz ağda sıfır beklenir. Komşu bir piksellik halkada olay başı ile o anın çıktısı karşılaştırılır. Boş alanlarda sonuç null'dır.

Arayüz için tam maske ile X'e dönmek ve beyaza yakın piksel sezgisini çalıştırmak iki ayrı sonuçtur. Otomatik testte en küçük kanal 0,93'ü aşmalı ve aralık 0,005'ten dar olmalıdır. Silah korunacak arayüz sayılmaz. Parlak pencere otomatik maskenin yanlış pozitif alanını gösterir.

[İlk ölçüm](../evidence/isolated-events.json) koşusu `stress2-static-pilot01` içindeki nişangâh bölgesinde 87 etkin örnek vardı. Maskesiz hata donmuş A1 için 0,060000 ve G2-S pilot için 0,012734 oldu. Komşu halkanın farkı sırasıyla 0,001246 ve 0,002884 oldu. Koyu zemin hatası da 0,000294'ten 0,000400'e çıktı. Bu sonuç tek başına oyun kalitesi veya kararlılık kabulü sağlamaz.

```bash
python -m unittest discover -s tests -p test_stress2.py -v
python - <<'PY'
from pathlib import Path
import json, torch
import phase2, stress2, spatial
torch.set_num_threads(1)
pilot = spatial.decode(Path("models/pilot.g2").read_bytes())
print(json.dumps({"A1":stress2.sweep(phase2.a1),
                  "pilot":stress2.sweep(lambda x:spatial.predict(pilot,x)),
                  "identity":stress2.sweep(lambda x:x)}, allow_nan=False))
PY
```

İlk kurulumda testler `ModuleNotFoundError: No module named 'stress2'` ile durdu. İşleyici eklendikten sonra kimlik ve bilinen +0,08 RGB düzeltmesinde iki test geçti.
