# 19. seri ve 20. serideki ön deneyleri tekrarlama

[Önceki seri](LOCK-REPLAY.md) ve [derleme ortamı](MERKEZ-REPLAY.md) geçerli. Komutlar aynı kaydın tam deposunda kök dizinden başlar. Arşivde dokuz özgün JPEG, oyun dosyaları ve bağımlılıklar yok. Aşağıdaki kayıt denetimleri JPEG kullanmaz. Python doğrulamalarını açık tutun. Çalıştırma bazı özetleri yeniden üretir.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/groveaudit.py"
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
python3 -B "$d/oraclebound.py" --check
for p in share groveenergy grovelong groveprobe chromagate chromaloss rotbound tangentfit tangentsolve tangentbox radialfit occupancy returnaudit returnreplay sectorprobe component; do
  python3 -B "$d/$p.py"
done
python3 -B "$d/grovereport.py" Sade-V4-Tasinan-Renk.html
~~~

`groveaudit.py --require-clean` sürüm kabulünde beklenen 1 koduyla çıktı. Dört adayda da kayıplar doğrulandı. 19 seri, 38 iş, 342 bozuk kopya reddi. İlk toplu çalışmada Eksen ve Odak aynı kısa dosya adını kullandığı için Python yanlış Ridge kaynağını aradı. Doğrulayıcı artık testin açık dosya yoluyla yüklediği Odak kaynağını alıyor. Hesap veya veri değişmedi. Web raporu 1360 ve 375 pikselde ayrı ayrı 75 × 2 × 7 = 1.050 seçimle sınandı. Arşiv oluşturmak için temiz kaynak ağacında `python3 -B "$d/package.py" --tasima "$OUTPUT"` komutuna depo dışında bir çıkış dizini verin.

## Yeniden hesaplama

DATA sabit dokuz görüntüyü, V3DIR özgün SPIR-V denetim dosyalarını içeren mutlak dizinler. Aşağıdaki komutlar kayıtları yeniler. Değişmeyen koruma özetleri için önceki derleyici ve kitaplık sürümlerini kullanın. Hareketli sahneler CPU’da uzun sürebilir.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B grovetrain.py "$DATA"
  python3 -B stills.py "$DATA" --candidate grovemodel.py --out evidence/stills_grove.json
  python3 -B groveenergy.py "$DATA"
  python3 -B material.py "$DATA" --candidate grovemodel.py --out evidence/material_grove.json
  python3 -B blind.py --candidate grovemodel.py --out evidence/blind_grove.json
  python3 -B lines.py --candidate grovemodel.py --out evidence/lines_grove.json
  python3 -B grovesteps.py --check
  python3 -B grovetransfer.py
  python3 -B groveprobe.py --rerun
  python3 -B grovelong.py --rerun --jobs 1
  for p in chase glint driftwall fern; do python3 -B grovepaired.py "$p" --rerun; done
  python3 -B ridge.py
  python3 -B test_ridge.py
  python3 -B test_ridge.py --case 48x30/32/fine/1/broken 48x30/48/wide/0/exact
  for p in chromagate chromaloss rotbound tangentfit tangentsolve tangentbox radialfit; do
    python3 -B "$p.py" "$DATA"
  done
  python3 -B rotbound.py --check "$DATA"
  python3 -B tangentbox.py --check "$DATA"
  python3 -B sectorprobe.py --check "$DATA"
  python3 -B component.py "$DATA"
  python3 -B sumshift.py
  python3 -B -m unittest test_canopy_scene
)
python3 -B "$d/cost.py" grove
python3 -B "$d/groveparity.py" --phase grove
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" grove; done
sha256sum "$out"/*.txt
python3 -B "$d/groveshader.py" "$out/src"
python3 -B "$d/test_occupancy.py" --source "$out/src/larch_clean.comp"
# Aşağıdaki iki kıyasta GitHub ile eşitlik reddedilebilir. Geçici günlükleri koruyun.
python3 -B "$d/fitreturn.py" "$V3DIR" "$out/src/larch_clean.comp" > "$out/main.log" || cat "$out/main.log"
python3 -B "$d/returnflat.py" "$V3DIR" "$out/src/larch_clean.comp" > "$out/flat.log" || cat "$out/flat.log"
main=$(head -1 "$out/main.log")
extra=$(head -1 "$out/flat.log")
python3 -B "$d/returnaudit.py" "$V3DIR" "$main" "$extra"
python3 -B "$d/returnreplay.py" "$main" "$V3DIR"
python3 -B "$d/fitreturn_report.py" --local
# Yerel arşivde bu son komut 1 ile reddeder.
python3 -B "$d/returnaudit.py" --require-identical
~~~

[Ön tasarım](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/97d680e) · [Adaylar ve Ridge](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/afc8a36) · [İki GitHub Actions işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52055451425) · [Birinci ağ](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52055451425/job/160956092645) · [İkinci ağ](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52055451425/job/160956092899)

İki dosyada 691’er satır ve 8.256’şar kare koşusu var. Önceki seriler ve tekrarlanan kontrollerle birlikte toplam 313.728 CI karesi var. [İç değişken gözlemleri](OCCUPANCY.md) ve dal etkisi için yerel denemeler bu toplama eklenmedi. Özgün ölçüm özetleri aşağıda.

~~~text
e16bca421f71f4415ffbf1e765609e4ff3a8b9a73cad2581f5951a67e2864916  evidence/grove-base.txt
a2e40d094bb61114ef3131a5f19fd5e8901a70837846ddcbbc17c5740302860d  evidence/grove-alt.txt
~~~


[Erken dönüş tanısı](FITRETURN.md) için iki makinede 57 satır farkı var. Önceki kayıtları ezmemek için yukarıdaki hesapları ayrı bir çalışma kopyasında yürütün. Yerel günlüklerin ilk satırı geçici klasör yolunu verir. Her iki ağın da bitip dosyaları oluşturduğu durumlarda arşivleyici ham kayıtlardan ölçü satırlarını ve makine farklarını toplar. Olağan doğrulama yalnız kaydın kendi tutarlılığını inceler. Çapraz ortam eşitliği ayrıca zorunlu tutulur. Fiziksel GPU kullanımı veya ürün geçişi bu komutların hiçbirinde yok.

## Test kapsamı

Son çalışmada 419 test geçti (5 + 10 + 9 + 387 + 8). Odak keşfinde `test_occupancy.SOURCE` için üretilmiş Larch dosyasının mutlak yolu verildi. Tek başına standart keşif kaynak yoluna bağlı bir testi atlar. Yukarıdaki `test_occupancy.py --source` adımı bu ek kontrolü de çalıştırır. Aynı 387 testi doğrudan çalıştırmak için aşağıda temiz kaynağın yolunu kullanın.

~~~sh
(cd "$d" && LARCH="$out/src/larch_clean.comp" python3 -B -c 'import os,unittest,test_occupancy;from pathlib import Path;test_occupancy.SOURCE=Path(os.environ["LARCH"]);unittest.main(module=None,argv=["unittest","discover"])')
~~~
