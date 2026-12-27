# 16. seri · Denetim ve tekrar

[Önceki kurulum](GAP-REPLAY.md) ve [temel derleme ortamı](MERKEZ-REPLAY.md) geçerli. Komutlar depo kökünde başlar. Denetim için aynı Git kaydındaki tam ağacı kullanın. JPEG dosyaları, Vulkan bağımlılıkları ve ikili oyun dosyaları arşive eklenmedi.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/spectrumaudit.py"
python3 -B "$d/spectrumreport.py" Sade-V4-Kanal-Kontrasti.html
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
python3 -B "$d/oraclebound.py" --check
python3 -B "$d/share.py"
~~~

16. seri ve 17. serinin iki matematik tanısıyla birlikte 5 + 10 + 9 + 172 + 8 = 204 test geçti. Normal doğrulama kayıt tutarlılığını sınar. Ayrı yürütülen `spectrumaudit.py --require-clean` 1 koduyla dört adayı da reddetti. Çevrimdışı HTML’de 63 aday, iki referans ve yedi ölçüm grubu için 882 seçimin tamamı hem 1.360 hem de 375 piksel genişlikte denendi.

## Deneyleri yeniden üretme

DATA dokuz sabit JPEG’in dizini, V3DIR karşılaştırma için derlenmiş SPIR-V dizini. Her ikisi mutlak yol. Deney betikleri kayıtları yenilediği için temiz bir kopya kullanın. Yerel ham GPU günlüklerini CI dosyalarından ayrı tutun.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=2
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B stylebound.py "$DATA"
  python3 -B stylejoint.py --rerun
  python3 -B spectrumfit.py "$DATA"
  python3 -B -m unittest test_spectrumfit test_spectrum test_chase_scene
  python3 -B stills.py "$DATA" --candidate spectrummodel.py --out evidence/stills_spectrum.json
  python3 -B spectrumenergy.py "$DATA"
  python3 -B material.py "$DATA" --candidate spectrummodel.py --out evidence/material_spectrum.json
  python3 -B blind.py --candidate spectrummodel.py --out evidence/blind_spectrum.json
  python3 -B lines.py --candidate spectrummodel.py --out evidence/lines_spectrum.json
  python3 -B spectrumround.py --rerun
  python3 -B spectrumtransfer.py
  python3 -B spectrumprobe.py --rerun
  python3 -B spectrumlong.py --rerun --jobs 1
  python3 -B spectrumglint.py --rerun
  python3 -B chase.py
  python3 -B test_chase.py
  python3 -B oraclebound.py
  python3 -B share.py "$DATA"
)
python3 -B "$d/cost.py" spectrum
python3 -B "$d/spectrumparity.py" --phase spectrum
out=$(mktemp -d)
for net in base alt; do EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" spectrum; done
sha256sum "$out"/*.txt
~~~

[Ön tasarım](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5075245) · [Gölge ve hareket sınavının sabitlenmesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/55fe108) · [Dört program](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e9016dda4ef342170a84d38bcf12e4da17439bed) · [İki yazılımsal Vulkan işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52047276821)

İki 691 satırlık kaydın özetleri iş günlükleriyle eşleşti. Yeni 16.512 kare dahil, tekrarlanan kontrollerle birlikte 32 × 8.256 = 264.192 yazılımsal Vulkan karesi. CPU akışları ile sayısal parite denemeleri bu toplamın dışında. Her işte dokuz bozuk kayıt, toplam 288 hata örneği reddedildi.

~~~text
5a3e1d683bc3277f098a2de60184fc01dfbfd87a478083054763be0aa0e9c832  evidence/spectrum-base.txt
5156809591997a660e945b161ac92ed3bc07308185b69323dc0dcc822243e60f  evidence/spectrum-alt.txt
~~~

## Denetim düzeltmeleri

İlk tam test çalışmasında bağımsızlık kontrolü, başka bir testin daha önce yüklediği model nedeniyle başarısız oldu. Denetim temiz bir alt süreçte, hem ölçüm modülünü yüklemeden önce hem de yükledikten sonra çalıştırıldı. 384 bölge baştan ölçüldü. Yalnız test dosyasının SHA-256 kaydı değişti. Bütün ölçüm alanları birebir aynı kaldı.

Yuvarlama tanısının ilk başlatılmasında önceki araştırmadan aynı adı taşıyan bir Python modülü yüklendi. Yerel özet modülü önce yüklenerek çakışma giderildi. Yeniden çalışmada olayların sayısı, ham ve yuvarlanmış kontrol kesişimleri ve ham eşik aşımları özgün çizgi sınavıyla eşleşti.
