# Bant serisini yeniden yürütme

[Önceki kurulum ve veri kaynakları](FLOW-REPLAY.md) geçerlidir. Odak arşivindeki HTML tek başına çevrimdışı açılır. Betikler için aynı kayıttaki tam depo ve Python ortamı gereklidir. Aşağıdaki denetimler ham kayıtlar üzerinden çalışır. Günlüklerden veri çıkarabilmek bir başarı kararı değildir.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/bandaudit.py"
python3 -B "$d/bandreport.py" Sade-V4-Bant.html
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
~~~

Beş grupta 5 + 10 + 9 + 76 + 8 = 108 test geçti. Ayrı çalıştırılan `bandaudit.py --require-clean` geçişi reddetti. 13 seride 26 iş × 8.256 kare = 214.656 yazılımsal Vulkan karesi. Tekrarlanan kontrol kareleri dahil. CPU simülasyonları ve kısa ek tanılar hariç. Bozuk 234 kayıt örneği reddedildi. 51 aday, iki kontrol ve yedi ölçüm grubu için 714 arayüz birleşimi 375 ve 1.360 piksel genişlikte sınandı.

## Özgün deneyler

Sabit görüntü ve derleme için dokuz JPEG içeren DATA ve V3 SPIR-V konumunu belirten V3DIR mutlak yollar olmalıdır. Derleyiciler, sürücüler ve sürümleri için [Merkez](MERKEZ-REPLAY.md) ve [toplama deneyi](BANDORDER.md) kayıtlarına bakın. Kayıtları yeniden üretmek mevcut sonuçların üzerine yazar. Aynı kaydın ayrı temiz kopyasında çalıştırın.

~~~sh
set -eu
export LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B calibration.py "$DATA"
  python3 -B bandfit.py "$DATA"
  python3 -B stills.py "$DATA" --candidate bandmodel.py --out evidence/stills_band.json
  python3 -B bandenergy.py "$DATA"
  python3 -B lines.py --candidate bandmodel.py --out evidence/lines_band.json
  python3 -B blind.py --candidate bandmodel.py --out evidence/blind_band.json
  python3 -B material.py "$DATA" --candidate bandmodel.py --out evidence/material_band.json
  python3 -B bandtransfer.py
  python3 -B bandsteps.py "$DATA"
  python3 -B bandphase.py "$DATA"
  python3 -B bandlong.py --rerun --jobs 2
  python3 -B veil_scene.py
  python3 -B veil.py
  python3 -B -m unittest test_veil
)
python3 -B "$d/cost.py" band
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" band; done
sha256sum "$out"/*.txt
~~~

Özgün sayısal kontrol ilk sınır aşımını olduğu gibi korur. `python3 -B arastirma/sade-v4/odak/bandparity.py` sonucu yazar ve 0,0001 sınırı aşıldığı için bu ortamda hata koduyla biter. Aynı kaydı üreten ortamda `bandprecision.py` ile `bandorder.py` ayrıca çalıştırılabilir. Başka sürücü veya derleyiciyle aynı sonuç varsayılmamalıdır.

[Önceden ayrılmış sahne](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/08e4979), [adaylar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8b0e8a86d326323adbda22205acf3a4b2f613249) ve [iki GitHub Actions işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52040871624). Her kayıtta 691 satır var. Bunlar makineye özel yerel sonuçlarla değiştirilmedi. Betik `bandtail.py` on ham kayıttan seçilen dokuz yöntemin sekiz koşulunu okur. Önce hareket özeti yeniden oluşturulmalıdır. Denetim sırasında betiğin sonucu da kayıtla karşılaştırılır.

~~~text
2802ce0aea8a93a723da8deb5d9bd04703fc3216dc6dceaaee6b238f86c823b3  evidence/band-base.txt
7b9246efe80c7d598a66bbf6fc02b50169ae2b3292cc09e8a938144e721d31ec  evidence/band-alt.txt
~~~
