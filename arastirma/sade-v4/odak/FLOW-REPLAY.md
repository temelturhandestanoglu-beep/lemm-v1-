# 12. seri · Yerel kestirim deneyini yeniden yürütme

Önce [11. seri kurulum ve veri kaynakları](MERKEZ-REPLAY.md). Kaydedilmiş verilerle denetim, tüm depo kopyası üzerinde GPU olmadan yapılabilir. Arşivde yalnız Odak araştırması, deney kayıtları, iş akışı ve çevrimdışı rapor yer alır. Kayıtların sağlıklı okunması başarı şartlarının karşılandığı anlamına gelmez.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/flowaudit.py"
python3 -B "$d/flowreport.py" Sade-V4-Akis.html
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
~~~

`flowaudit.py --require-clean` geçişi reddetmelidir. İki eski adayın sayısal hatasını, yeni adayların görüntü kayıplarını ve fiziksel doğrulamanın eksikliğini korur. İlk 11 serinin kontrol alanları ve toplamları önceki kayıtlarla birebir eşleşmelidir.

## Tam koşu

Orijinal 96 eğitim bölgesiyle başlayın. Eğitim içinde kararlaştırılmış stili veya bölge grubunu dışarıda tutan denetim 288 görüntü bölgesinden ayrıdır. Donanım ve yazılım bağımlılıkları [önceki çalışmayla](MERKEZ-REPLAY.md) aynıdır. Aşağıdaki komutlar kayıt dosyalarını yeniden üretir. DATA ve V3DIR için mutlak yollar kullanın.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B transportfit.py "$DATA"
  python3 -B agreementfit.py "$DATA"
  python3 -B transfercv.py "$DATA"
  python3 -B transfercv.py
  python3 -B stills.py "$DATA" --candidate flowmodel.py --out evidence/stills_flow.json
  python3 -B lines.py --candidate flowmodel.py --out evidence/lines_flow.json
  python3 -B blind.py --candidate flowmodel.py --out evidence/blind_flow.json
  python3 -B material.py "$DATA" --candidate flowmodel.py --out evidence/material_flow.json
  python3 -B flowenergy.py "$DATA"
  python3 -B flowtransfer.py
  python3 -B flowrepeat.py --jobs 2
  python3 -B lattice_scene.py
  python3 -B lattice.py --run
  python3 -B lattice_end.py
  python3 -B lattice_terms.py
)
python3 -B "$d/cost.py" flow
python3 -B "$d/flowparity.py"
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" flow; done
sha256sum "$out"/*.txt
~~~

Yerel farklı sürücü kayıtları GitHub Actions sonuçları yerine kullanılmadı. Derleyici farkları için [yerel kontrol](localcheck.py) ayrıca tutulur. [Adaylar 8b1b199 ile sabitlendi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8b1b1996a28a49fc369fa277d0fa9e44eb72375a). [Koşu 52039046989](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52039046989) yalnız bu kayda aittir.

## Kayıt doğrulama

İki yeni işin her biri 691 satır. SHA-256 özetleri aşağıda.

~~~text
d3c00ab3ba78789e7e26a654be68df8d04d6f93c45b4e352536186bfb497b480  evidence/flow-base.txt
b3aaf42ede3bdf6c305edb452b582a655537667a332668aa668f2a8f6cd2f9bf  evidence/flow-alt.txt
~~~

İlk 12 seride 24 iş × 8.256 kare = 198.144 yazılımsal Vulkan karesi bulunuyor. Bu sayıya yinelenen kontroller dahil. Ek tanılar, CPU simülasyonları ve sayısal karşılaştırmalar hariç. 24 işin her birinde dokuz bozuk kopya reddedildi. Dört dizinde ve materyal denetiminde toplam 93 birim testi geçti. Çevrimdışı HTML raporunda 47 aday, iki karşılaştırma seçeneği ve yedi ölçüm grubu için 658 birleşim hem 375 hem 1.360 piksel genişlikte sınandı.
