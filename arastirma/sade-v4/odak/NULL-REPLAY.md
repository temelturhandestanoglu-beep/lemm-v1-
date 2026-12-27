# 14. seri · Yeniden üretim ve kayıt bütünlüğü

[Kurulum](MERKEZ-REPLAY.md), [önceki seri](BAND-REPLAY.md) ve [yeni ölçümler](NULLSPACE.md). Betikler için tam kaynak ağacı gerekir. HTML tek başına çevrimdışı çalışır. Aşağıdaki komutları depo kökünden başlatın. Python optimizasyonu kapalı olmalı.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/nullaudit.py"
python3 -B "$d/nullreport.py" Sade-V4-Duyarlilik.html
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
~~~

14. seride beş grupta 5 + 10 + 9 + 92 + 8 = 124 test geçti. Dört adayın sonuçlarını yeniden hesaplamak her birinde en az bir kayıp olduğunu doğruladı. İlk 13 serideki 51 aday da geçememişti. Normal denetim kayıtların okunabildiğini ve türetilen sonuçların doğrulandığını gösterir. Ayrı çalıştırılan `nullaudit.py --require-clean` bu seriyi reddeder. Katı komut herhangi bir yeni adayı otomatik onaylamaz. Geçiş için donanım dahil ayrıca doğrulama gereklidir.

## Deneylerin yeniden çalıştırılması

DATA, mevcut dokuz referans JPEG’in bulunduğu dizin. V3DIR, korunmuş karşılaştırma SPIR-V dosyalarının dizini. İki yol da mutlak olmalı. Betikler aynı adlı kayıtları yenilediğinden deney için aynı kaydın temiz kopyasını kullanın. Eldeki ham CI günlükleri, sürücüsü farklı yerel ölçülerle değiştirilmemeli.

~~~sh
set -eu
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B sensitivity.py "$DATA"
  python3 -B sensitivity_end.py "$DATA"
  python3 -B stills.py "$DATA" --candidate nullmodel.py --out evidence/stills_nullspace.json
  python3 -B nullenergy.py "$DATA"
  python3 -B lines.py --candidate nullmodel.py --out evidence/lines_nullspace.json
  python3 -B blind.py --candidate nullmodel.py --out evidence/blind_nullspace.json
  python3 -B material.py "$DATA" --candidate nullmodel.py --out evidence/material_nullspace.json
  python3 -B nulltransfer.py
  python3 -B lines.py --candidate nullparts.py --out evidence/nullparts.json
  python3 -B nullparts.py
  python3 -B lines.py --candidate nullgap.py --out evidence/nullgap.json
  python3 -B nullgap.py
  python3 -B projectiontest.py "$DATA"
  python3 -B nulllong.py --rerun --jobs 2
  python3 -B test_nullprobe.py
  python3 -B nullprobe.py
  python3 -B nullveil.py
  python3 -B -m unittest test_nullveil
)
python3 -B "$d/cost.py" nullspace
python3 -B "$d/nullparity.py"
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" nullspace; done
sha256sum "$out"/*.txt
~~~

## Köken ve kapsam

[İlk dört program](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ffeb2d848aae3155ea30bd37735bfd457944aa6a) ve [iki yazılımsal Vulkan işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52042659030). Her dosya 691 satır. Bu iki işin 16.512 karesi, 14 seride 28 × 8.256 = 231.168 karelik toplama dahil. Aynı kontrol görüntüleri farklı işlerde yeniden çalıştı. Toplama işlemci simülasyonları, sayısal denetim ve yerel ek tanılar katılmadı. Denetim her iş için dokuz bozuk kopyayı, toplam 252 hatalı kaydı reddetti.

~~~text
ccce7bb62388a08907c5981305b5c7e9278170a09212ce372e1edb67d6d90834  evidence/nullspace-base.txt
46155d44e7d73afd75827b3448a0dc47d5d101d231daaa0d05f26706852f6cb5  evidence/nullspace-alt.txt
~~~

[İlk altı kareyi ayıran betik](nulllight.py), on ham kayıttan gelen 18 koşulu dokuz yöntem için karşılaştırır. `nullaudit.py` önce 28 kaydı okuyup hareket özetini yeniden oluşturur, ardından bağımsız altı kare denetimini [kayıtlı değerlerle](evidence/nulllight.json) karşılaştırır. Raporun 55 aday, 2 kontrol ve 7 ölçüm grubu için 770 seçimi hem 375 hem 1.360 piksel genişlikte sınandı.
