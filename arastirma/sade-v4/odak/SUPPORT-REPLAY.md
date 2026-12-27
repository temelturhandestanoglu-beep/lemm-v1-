# 17. seri ve 18. seri ön çalışmaları · Tekrar

[Önceki kurulum](SPECTRUM-REPLAY.md) ve [derleme ortamı](MERKEZ-REPLAY.md) geçerli. Aynı kayıttaki tam depoda çalışın. Deney arşivine oyun dosyaları, JPEG’ler ve bağımlılıklar dahil edilmedi. İlk bölüm bunları kullanmadan kayıtları kontrol eder. Doğrulama yöntemleri bazı özetleri yeniden üretir. Python doğrulamalarının açık olması gerekir.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/supportaudit.py"
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
python3 -B "$d/oraclebound.py" --check
python3 -B "$d/share.py"
python3 -B "$d/axisfit.py"
python3 -B "$d/confidence.py"
python3 -B "$d/quantguard.py"
python3 -B "$d/quantenergy.py"
python3 -B "$d/supportreport.py" Sade-V4-Karsi-Katki.html
~~~

253 test geçti (5 + 10 + 9 + 221 + 8). Ayrı olarak `supportaudit.py --require-clean` 1 ile çıkıp dört yöntemin her birindeki gerilemeyi bildirdi. Normal denetimin geçmesi kayıtların tutarlılığını doğrular. 67 adayın tümü karşılaştırmada gerileme içeriyor. Çevrimdışı raporda 67 aday, iki kontrol ve yedi ölçüm grubu için 938 seçimin tümü 1.360 ve 375 piksel genişliklerde ayrı denendi. Çıktıları temiz kaynak ağacının dışında paketlemek için `python3 -B "$d/package.py" --destek "$OUTPUT"` kullanılır.

## Yeni hesapları üretme

DATA dokuz sabit JPEG’in dizini, V3DIR özgün V3 SPIR-V dizini. İkisi de mutlak yol olmalı. Yeni ölçüm kayıtları oluşacağından aşağıdaki komutlar için aynı sürümün temiz bir kopyasını kullanın. Geçmiş ölçümleri saklayın. Önce bütün 17. seri hesapları tamamlanmalı, ardından 18. seri tanıları yürütülmeli. Bir verinin SHA-256 özeti çalışırken değişirse ona bağlı hesap tekrarlanır.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=2
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B supportfit.py "$DATA"
  python3 -B -m unittest test_supportfit test_support test_driftwall_scene
  python3 -B stills.py "$DATA" --candidate supportmodel.py --out evidence/stills_support.json
  python3 -B supportenergy.py "$DATA"
  python3 -B material.py "$DATA" --candidate supportmodel.py --out evidence/material_support.json
  python3 -B blind.py --candidate supportmodel.py --out evidence/blind_support.json
  python3 -B lines.py --candidate supportmodel.py --out evidence/lines_support.json
  python3 -B supporttransfer.py
  python3 -B supportprobe.py --rerun
  python3 -B supportlong.py --rerun --jobs 1
  python3 -B supportpaired.py glint --rerun
  python3 -B supportpaired.py chase --rerun
  python3 -B driftwall.py
  python3 -B test_driftwall.py
  python3 -B test_driftwall.py --case 32x24/32/fine/0/late 44x33/32/fine/1/exact 44x33/56/fine/1/exact
  python3 -B confidence.py --record
  python3 -B axisfit.py "$DATA"
  python3 -B quantguard.py --record
  python3 -B quantenergy.py "$DATA"
  python3 -B -m unittest test_fern_scene
)
python3 -B "$d/cost.py" support
python3 -B "$d/supportparity.py" --phase support
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" support; done
sha256sum "$out"/*.txt
~~~

[Ön tasarım](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1c66f96) · [Katsayılar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/adfefba) · [Dondurulan sınavlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/81bbb6c) · [Dört shader](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/028577ca956afb07a83007f137945a717c6ea933) · [İki yazılımsal Vulkan işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52049354358)

Her işten 691 kayıt satırı ayrıldı. Özetler iş günlüğündeki imzalarla eşleşti. Son iki iş 16.512 kare. Önceki seri ve tekrarlanan kontroller dahil 34 × 8.256 = 280.704 yazılımsal Vulkan karesi. Her işte dokuz, toplam 306 bozuk kontrol kopyası reddedildi. İşlemci sahneleri ve parite denemeleri bu toplama eklenmedi. Fiziksel GPU ölçümü yok.

~~~text
b0cece59e3979555691842d3b1d3a9bcdee481efd3be43e29baa2ae02d4d414f  evidence/support-base.txt
a780ad656fcd179749fbaed477845c9d9954e1cda97f74259fd2720343db851b  evidence/support-alt.txt
~~~

## Denetim sırasında bulunan sorunlar

İlk toplu testte, başka bir birim testi `supportmodel` yüklediği için hesap arayüzünün bağımsızlık kontrolü başarısız oldu. Arayüzün tamamı temiz alt süreçte, yüklemeden önce ve sonra denetlendi. Eğitim ve değerlendirmedeki 384 bölge üç stilde yeniden hesaplandı. Eski ve yeni kayıtta yalnız test dosyasının SHA-256 özeti değişti. Tüm ölçüm alanları birebir eşleşti.

İlk renk tanısının giriş kontrolü bu yenilemeyle çakıştığında sonuç kabul edilmedi. Yeni özet sabitlendikten sonra hesap baştan yürütüldü. Kabul değerleri ve değerlendirme maskeleri değiştirilmedi.
