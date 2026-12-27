# İki renk ekseni · 23. seriyi tekrarlama

Komutlar tam depo kökünden başlar. Python 3, NumPy, SciPy ve Pillow gereklidir. [Temel kurulum](MERKEZ-REPLAY.md), [önceki deneyler](BOUGH-REPLAY.md), [Mesa ve LLVM](LAVASTUDY.md). İndirilebilir arşivde araştırma betikleri ve kanıtlar var. Dokuz NVIDIA JPEG dosyası, derleyiciler ve oyun dosyaları ayrıca sağlanır. Yeniden ölçüm kayıt yazabildiği için tekrarları ayrı çalışma kopyasında yürütün.

## Kayıt denetimi

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/orchardaudit.py"
python3 -B "$d/orchardreport.py" Sade-V4-Iki-Eksen.html
python3 -B "$d/oraclebound.py" --check
python3 -B "$d/share.py"
init=$(mktemp -d)
python3 -B "$d/orchardshader.py" "$init"
export LARCH_SOURCE="$init/larch_clean.comp"
for t in timing reference izlek/donanim; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(
  cd "$d"
  python3 -B -c 'import os,unittest,test_occupancy; from pathlib import Path; test_occupancy.SOURCE=Path(os.environ["LARCH_SOURCE"]); unittest.main(module=None,argv=["unittest","discover"])'
  python3 -B -m unittest material_test
)
~~~

Ek olarak `python3 -B arastirma/sade-v4/odak/orchardaudit.py --require-clean` çalıştırıldığında tüm eski denetimler de çalışır. Sonuçta dört adayın her birinde kayıtlı görüntü kaybı olduğu için durum kodu 1 beklenir. Salt durum kodu yeterli değil. Son satırda dört adayın reddedilme açıklaması bulunmalı. Eksik ölçüm veya bozuk dosya hatası bu sonuç yerine geçmez.

## Görüntülerden ve test dizilerinden tekrar

`DATA` dizininde orijinal dokuz görüntü, `V3DIR` içinde dondurulmuş V3 derlemesi olmalıdır. İki değişkeni de mutlak yol ile ayarlayın. Aşağıdaki `out` geçici çıktı içindir. Gerçek oyun ölçümü yapılmaz.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
d=arastirma/sade-v4/odak
out=$(mktemp -d)
(
  cd "$d"
  python3 -B regiontail.py "$DATA"
  python3 -B stills.py "$DATA" --candidate orchardmodel.py --out evidence/stills_orchard.json
  python3 -B material.py "$DATA" --candidate orchardmodel.py --out evidence/material_orchard.json
  python3 -B orchardenergy.py "$DATA"
  python3 -B blind.py --candidate orchardmodel.py --out evidence/blind_orchard.json
  python3 -B lines.py --candidate orchardmodel.py --out evidence/lines_orchard.json
  python3 -B orchardsteps.py --check
  python3 -B orchardtransfer.py
  python3 -B orchardprobe.py --rerun
  python3 -B orchardage.py --rerun
  python3 -B orchardjac.py --rerun --check
  python3 -B orchardlong.py --rerun --jobs 1
  for p in chase glint driftwall fern ridge; do
    python3 -B orchardpaired.py "$p" --rerun
  done
  python3 -B orchardcanopy.py --rerun
  python3 -B orchardprism.py --check
  python3 -B orchardlattice.py --check
  python3 -B loopshade.py --check
  python3 -B pairerror.py --rerun
  python3 -B endspan.py
  python3 -B orbitfit.py "$DATA"
  python3 -B prismfield.py
  python3 -B fieldscore.py --rerun
  python3 -B orbitguard.py "$DATA"
  python3 -B heldfield.py --rerun
  python3 -B guardprobe.py --rerun
  python3 -B guardprobe.py --check
)
python3 -B "$d/cost.py" orchard
python3 -B "$d/orchardparity.py" --phase orchard
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" orchard; done
for net in base alt; do cmp "$out/orchard-$net.txt" "$d/evidence/orchard-$net.txt"; done
python3 -B "$d/orchardaudit.py"
~~~

Orchardparity çıktı hesabının sayısal eşliğini sınar. Tam hattın [yüzey tekrarı](ORCHARDSURFACE.md) için önceki yerel yakalamalar gerekir. [Fastpair](FASTPAIR.md) kaynak dosyası için aynı Mesa ortamında ve depodan üretilen `$init/plum_clean.comp` ile `python3 -B "$d/fastpair.py" "$init/plum_clean.comp"` çalıştırılabilir. Birincil kayıtlarda orijinal Plum kullanıldı. Bu varyant yalnız sonraki geliştirme tanısıdır.

Görüntüleri ve GPU kayıtlarını gerektirmeyen denetimler yukarıdaki ilk gruptadır. Tam ölçümü baştan almak mevcut dosyaları yeniden yazabilir. Karşılaştırma için temiz bir kopya kullanın. Sürüm, GPU sürücüsü ve derleyici farklılıkları son bitleri değiştirebilir. Eşleşme yoksa bu durum başarılı ölçüm sayılmaz.

## Deney sırası ve kimlikler

- [Girdiler](LOOPSHADE-SCENE.md) a35f932, sabit [adaylar](ORCHARD-PLAN.md) 3caa5abf45b1ee66977f7f2f68386b47a60a39b2. [İki CI işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52076094567) a827432f06f17ebe7b1f01a062ab0a369339516e üzerinden çalıştı. İlk ağın iş numarası 161021723242, ikincinin 161021723500. Her biri 691 ölçüm satırı. İndirilen metinler zaman damgalarından ayrılıp CI’ın hesapladığı dosya özetiyle eşlendi.
- [Hata ayrıştırması](PAIRERROR-PLAN.md) c06085c ve [tam kod yolu](ENDSPAN-PLAN.md) 36c9e54 ile önceden kaydedildi. [Ton hesabı](FASTPAIR-PLAN.md) c028205 üzerinden ayrı ölçüldü.
- [Üçüncü katkı yaklaşımı](ORBITFIT-PLAN.md) 82c61fe, ilk ağırlıklar 6a64f4d, bağımsız [dört aile](PRISMFIELD.md) 3f99ee3. [Yeni kısıtlar](ORBITGUARD-PLAN.md) ae980b4, çözüm 0ed1ca5, ikinci [bağımsız sınav](HELDFIELD-PLAN.md) bfa5330. [Returnlight](RETURNLIGHT-SCENE.md) 9701c3d ile kaydedildi. Bu son sahne yalnız sonraki hareket sınavının girdisidir.

~~~text
a3d8167a3b9848fa18fa1096e87e13dabdc8d5d3c487b7d4dd75d15cc70f93a8  evidence/orchard-base.txt
c63187cc7a4041efb98152be0f66c58c1f2f9038a8c91d6e1d49bbdb3d0cc69c  evidence/orchard-alt.txt
~~~

23 seride 46 CI işi, tekrarlanan kontroller dahil 379.776 yazılımsal Vulkan karesi. Bu serinin payı 16.512 kare. Yerel Vulkan tekrarları, CPU benzetimleri ve tek piksel bankaları bu sayıya eklenmedi. Arşivdeki ilk 22 seri [önceki dosyalar](history22/series.py) ve [özetleri](evidence/lava_sources_22.json) ile denetlenir. [Güncel dosyaların özeti](evidence/lava_sources_23.json) ayrıdır.

23. seriyi tamamlarken toplu sınamada zamanlama 5, referans 10, İzlek donanım betikleri 9, Odak 841, materyal 8 olmak üzere 873 yazılım testi geçti. Bu sayı ileri araştırma için sonradan eklenen testleri içermez. Denetim 414 hatalı kopyayı reddetti. Tam ölçümün her aday için kalite reddi vermesi beklenir.
