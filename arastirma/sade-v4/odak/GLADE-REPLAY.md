# 21. seri ve 22. seri tanılarını yeniden çalıştırma

Tam depo, Python 3, NumPy, SciPy ve Pillow kullanıldı. [Temel derleme](MERKEZ-REPLAY.md), [önceki deneyler](CROWN-REPLAY.md), [yerel Mesa ve LLVM sürümleri](LAVASTUDY.md). Komutlar depo kökünde başlar. Kayıt üretimi önceki ölçüm dosyalarını yazabileceği için tam tekrarı ayrı bir kopyada çalıştırın. Sabit görüntüler, derleyiciler ve oyun dosyaları arşivde bulunmuyor.

## Arşivin doğrulanması

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/gladeaudit.py"
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
python3 -B "$d/oraclebound.py" --check
for t in share gladefit gladepair forkfit gladeenergy gladeprobe gladelong gladeage gladejac arborfit arborstep sprigfit sprigstep sprigcell sprigcarry stylepair integerlock sprigjoint sprigscreen; do
  python3 -B "$d/$t.py"
done
python3 -B "$d/gladereport.py" Sade-V4-Ilk-Kare.html
~~~

Ayrı olarak `python3 -B arastirma/sade-v4/odak/gladeaudit.py --require-clean` kayıp bulunduğunda 1 ile çıkmalı ve gerekçeyi bildirmeli. Bu komut eski zinciri de baştan doğrular. Arşivden sınanan sayısal sonuçlar gerçek oyun ve giriş gecikmesi ölçümü sayılmaz. [Çok koşullu donanım kontrolü](CAMPAIGN.md) ayrı girdilerle çalışır.

## Yeniden ölçüm

`DATA` dokuz orijinal JPEG’nin olduğu dizinin, `V3DIR` dondurulmuş V3 derlemesinin mutlak yoludur. Kaynak dışındaki geçici çıktı dizini kullanılmalı. Kullanılan yazılımsal Vulkan aygıtı llvmpipe, LLVM 20.1.2, 256 bit. Önceki sürücü karşılaştırmalarını koruyun.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
d=arastirma/sade-v4/odak
out=$(mktemp -d)
(
  cd "$d"
  python3 -B gladefit.py "$DATA"
  python3 -B gladepair.py "$DATA"
  python3 -B forkfit.py "$DATA"
  python3 -B gladetrain.py "$DATA"
  python3 -B stills.py "$DATA" --candidate glademodel.py --out evidence/stills_glade.json
  python3 -B material.py "$DATA" --candidate glademodel.py --out evidence/material_glade.json
  python3 -B gladeenergy.py "$DATA"
  python3 -B blind.py --candidate glademodel.py --out evidence/blind_glade.json
  python3 -B lines.py --candidate glademodel.py --out evidence/lines_glade.json
  python3 -B gladesteps.py --check
  python3 -B gladetransfer.py
  python3 -B gladeprobe.py --rerun
  python3 -B gladeage.py --rerun
  python3 -B gladelong.py --rerun --jobs 1
  for p in chase glint driftwall fern ridge; do
    python3 -B gladepaired.py "$p" --rerun
  done
  python3 -B gladecanopy.py --rerun
  python3 -B prism.py --check
  taskset -c 1 python3 -B test_prism.py --case 28x21/24/fine/0/broken 28x21/24/fine/1/exact 28x21/36/fine/1/broken 32x24/24/fine/0/exact 32x24/36/wide/0/exact
  python3 -B gladejac.py --rerun
  python3 -B arborfit.py "$DATA"
  python3 -B arborstep.py --rerun
  python3 -B sprigfit.py "$DATA"
  python3 -B sprigstep.py --rerun
  python3 -B sprigcell.py "$DATA"
  python3 -B stylepair.py "$DATA"
  python3 -B sprigcarry.py "$DATA"
  python3 -B sprigjoint.py "$DATA"
  python3 -B sprigscreen.py --rerun
)
python3 -B "$d/cost.py" glade
python3 -B "$d/gladeparity.py" --phase glade
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" glade; done
for net in base alt; do cmp "$out/glade-$net.txt" "$d/evidence/glade-$net.txt"; done
python3 -B "$d/gladeaudit.py"
~~~

[Prism tekrarları](PRISM.md), [yerel 1.344 kare için Mesa sürümleri ve üretim sırası](GLADESURFACE.md), [ilk ölçüm pikselleri](ONSETTRACE.md) ve [stil denetimi](STYLEPAIR.md) ayrı anlatıldı. Yukarıdaki komutlar aynı sayısal ortamı varsayıyor. Paralel işlerde çekirdek sabitlemesi yalnız süreyi ve kaynak paylaşımını yönetmek için kullanıldı.

## Kayıt kimlikleri

Prism girdisi `3f50b0b`, eğitim kayıtları `552ff97`, sabit adaylar `18f257f91fceb6e371bd62f0e2a0c4ed00ce531b`. Prism sürücüsünün modele aktardığı nesne ilk ölçümden önce düzeltildi. Sahne ve dört aday değişmedi. Düzeltme ve ölçüm `63ea390` kaydında. [GitHub tekrarı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52064585406) iki işi de başarıyla bitirdi. [Base](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52064585406/job/160985152544) ve [alt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52064585406/job/160985152207) için ayrı ayrı 691 satırlık tam ölçüm dosyası GitHub’ın yazdırdığı SHA-256 özetiyle karşılaştırıldı.

~~~text
fc3e1b58bce936a4686d5161e112babf992b0005202a61f28c4e3c62291ed415  evidence/glade-base.txt
c4c924e1f99ceea832f77fc2a445ff3fa969540ac54b5ff3e63e64fb2a6be887  evidence/glade-alt.txt
~~~

CI toplamı 21 seride 42 iş ve kontroller dahil 346.752 kare. Ayrı yerel tanılar, piksel aritmetiği ve işlemci simülasyonları toplamın dışında.

## Tarihsel kaynaklar ve denetim sırası

İlk denetim çalıştığında Driftwall çıktısı henüz oluşmamıştı. Bütün eş sahneler tamamlandıktan sonra zincir yeniden çalıştırıldı. İlk birim sınamasında önceki 20 seriyi kaydeden sürücü deneyinin kaynak özeti yeni yöntem listesiyle uyuşmadı. Önceki ölçüm dosyasını koruduk. [Özgün toplayıcı](history20/lavastudy.py) ve [özgün liste](history20/series.py) 5e6e5b9 kaydından alındı. [Güncel dosyalar](evidence/lava_sources_21.json) ayrıca doğrulanır. [Üç test](test_lavahistory.py) her iki sürümdeki bozulmaları reddeder ve 20 eski çalıştırma betiğinin değişmediğini doğrular.

Denetim 42 ölçüm dosyasının her biri için dokuz bozulmuş girdi denedi. 378’i de reddedildi. Beş test grubunda 5 + 10 + 9 + 562 + 8 = 594 test geçti. Bu sayı Glade kayıt anına ait. Kaynağa ihtiyaç duyan ek denetimde Larch için yeniden üretilen dosya kullanıldı.

~~~sh
d=arastirma/sade-v4/odak
init=$(mktemp -d)
python3 -B "$d/gladeshader.py" "$init"
python3 -B "$d/test_occupancy.py" --source "$init/larch_clean.comp"
python3 -B "$d/test_energycurve.py"
~~~

[576 yerel Vulkan karesinin tekrarı](ENERGYCURVE.md) ayrı girdi dizinini ve önceki Glade ölçümünü gerektirir. Sonraki eğitim amaçlı [renk denemeleri](SPRIGJOINT.md) ve [yeni bağımsız girdi](LATTICEWALL-SCENE.md) 21. seri adaylarını ya da kararını değiştirmez.

## 22. seri için ek deneyler

[Geçerli geçmiş](STILLPAIR.md) ve [adım sınırı](PAIRLIMIT.md) iki ayrı 576 karelik yerel yazılımsal Vulkan tanısı. Her birinde V3 kontrolü var. Bunlar GitHub 21. seri kare toplamına dahil edilmedi. [Eğitim ve hesap](CROSSROOM.md), [tek adımlar](ROOMSTEP.md) ve [0–255 taraması](CODEWALK.md) ayrı çalışmalardır. Aşağıdaki komutlar Odak dizininde, arşivdeki kayıtlarla çalışır.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for test in stillpair pairlimit sprigphase slopebound slopefamily pigment crossleaf crossstep crossroom roomstep codewalk; do
  python3 -B "test_${test}.py"
done
for script in slopebound slopefamily pigment crossleaf crossstep crossroom roomstep codewalk; do
  python3 -B "$script.py"
done
~~~

Özgün dokuz görüntüden eğitim için aynı dizinde aşağıdaki işlem sırasını kullanın. Komutlar mevcut kayıtları tekrar üretir.

~~~sh
for script in sprigphase slopebound slopefamily pigment crossleaf; do
  python3 -B "$script.py" "$DATA"
done
out=$(mktemp -d)
for mode in base x splitx; do
  python3 -B crossroom.py "$DATA" "$mode" "$out/$mode.json"
done
python3 -B crossroom.py --join "$out"
~~~

Yeni model üretirken 20. seri toplayıcısı için `history20/` içeriğini, 21. seri için [yeni kaynak özetlerini](evidence/lava_sources_21.json) koruyun. Eski sürümde kullanılan dosyalarla yeni girişlerin eşliğini ayrıca denetleyin.

Ek deneyler dahil beş grubun son tam çalışması 5 + 10 + 9 + 608 + 8 = 640 test geçti. İlk 594 testlik sayı ek deneylerden önceki çalışmaya aittir.
