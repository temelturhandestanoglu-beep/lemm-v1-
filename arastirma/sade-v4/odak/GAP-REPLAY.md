# 15. seri · Denetim ve tekrar

[Önceki denetim](NULL-REPLAY.md) ve [kurulum](MERKEZ-REPLAY.md) geçerli. Çevrimdışı HTML bağımsız açılır. Bütün betikler için aynı Git kaydındaki tam kaynak ağacını kullanın. Komutlar depo kökünden başlar. Optimizasyon bayrağıyla Python denetimlerini devre dışı bırakmayın.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/gapaudit.py"
python3 -B "$d/gapreport.py" Sade-V4-Tek-Katki.html
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
~~~

Beş grupta 5 + 10 + 9 + 120 + 8 = 152 test geçti. Ayrı çalıştırılan `gapaudit.py --require-clean` görüntü kayıpları ve eksik donanım doğrulaması nedeniyle 1 koduyla reddetti. Normal komutun sıfırla bitmesi kayıt denetimidir. 15 seride 59 adayın her birinde gerileme var. Çevrimdışı karşılaştırmanın 59 aday, iki kontrol ve yedi ölçüm grubu için 826 seçimi hem 375 hem 1.360 pikselde çalıştırıldı.

## Deneyleri yeniden üretme

DATA, dokuz sabit JPEG dosyasının bulunduğu dizin. V3DIR, korunan karşılaştırma için derlenmiş SPIR-V dizini. Her ikisi mutlak yol olmalı. Deneyler aynı adlı yerel kayıtları yeniler. Temiz kopyada çalıştırın. Yerel günlükleri CI günlüklerinden ayrı tutun.

~~~sh
set -eu
export LP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B gaptrace.py --rerun "$V3DIR"
  python3 -B gapfit.py "$DATA"
  python3 -B glint_scene.py
  python3 -B -m unittest test_gapfit test_glint_scene test_gap
  python3 -B stills.py "$DATA" --candidate gapmodel.py --out evidence/stills_gap.json
  python3 -B gapenergy.py "$DATA"
  python3 -B material.py "$DATA" --candidate gapmodel.py --out evidence/material_gap.json
  python3 -B blind.py --candidate gapmodel.py --out evidence/blind_gap.json
  python3 -B lines.py --candidate gapmodel.py --out evidence/lines_gap.json
  python3 -B gaptransfer.py
  python3 -B lines.py --candidate gaplines.py --out evidence/gaplines.json
  python3 -B gaplines.py
  python3 -B gaplong.py --rerun --jobs 1
  python3 -B gapprobe.py
  python3 -B test_gapprobe.py
  python3 -B glint.py
  python3 -B test_glint.py
)
python3 -B "$d/cost.py" gap
python3 -B "$d/gapparity.py"
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" gap; done
sha256sum "$out"/*.txt
~~~

[İlk tasarım ve saç sahnesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1f62e87), [dört program](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0f8b89acd9f7e5b55c6773e0221afbf055e0c6b0) ve [iki Vulkan işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52044971020). 691 satırlık iki dosyanın özeti iş çıktılarıyla karşılaştırıldı. Bütün serilerde 30 × 8.256 = 247.680 yazılımsal Vulkan karesi. Tekrarlanan kontroller dahil. 2.160 yerel tanı karesi, işlemci testleri ve ayrı sayısal kontroller hariç. Her işte dokuz bozuk kayıt, toplam 270 hata örneği reddedildi.

~~~text
1ee4d979e34f91dbf4f331ecda8900eca4f1843956aeb2755f933829672f1f37  evidence/gap-base.txt
0c394009c93b14970c1213d5b0af69a97832aea7b54045d05f7421ef7cc92574  evidence/gap-alt.txt
~~~

## Deney sırasında düzeltilen kontroller

- Yerel ışık ölçücüsünde özgün C++ örneğiyle aynı değişken adı kullanıldığı için ilk derleme durdu. Geçici tanı dizisi yeniden adlandırıldı. Ardından 2.160 kare tamamlandı.
- İlk bit karşılaştırmasında skaler kontrol parametreleri FP32 girdiyi FP64’e genişletiyordu. Her iki NumPy modeline aynı türde kontrol değerleri verildi. [İki duyarlılık ve iki aşamanın tamamı](GAPENERGY.md) aynı koşullarda karşılaştırıldı. Hata toleransı eklenmedi.
- Renk sınırı denetimi tek karelik komşuluk kaydında zaman adımı alanı arıyordu. Komşuluk için mevcut değişen piksel alanı, zamansal çizgiler için adım alanı kullanıldı. İki çalışmanın bütün ölçüleri birebir aynı. [Sınama](gaplines.py).
- Bölgesel RGB farkı ile sönme büyüklüğünü birbirinden ayırdık. Sönme tek başına bir hata göstergesi olarak kullanılmadı. İki kare arasındaki değişim, gözlem çiftlerinin sayısıyla ağırlıklandırıldı. Birikimli koşul, piksel ve faz kayıpları [ayrı tutuldu](evidence/gap_regressions.json).
