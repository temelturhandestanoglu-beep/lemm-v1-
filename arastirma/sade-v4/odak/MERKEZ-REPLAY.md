# 3,00 · Merkez ve renk tepkisi için tekrar

Yalnız `work/lemmylevni-2.1.19-sade-v4` araştırma dalı. [Önceki komutlar ve kaynaklar](REPLAY.md) geçerli. V3 dosyalarının korumasını ve ilk dokuz serinin denetimini yeniden çalıştırmadan yeni sonuçları kabul etmeyin.

## Arşivi denetleme

Tam kaynak ağacı üzerinde, depo kökünden Python 3.10+, NumPy, SciPy ve Pillow ile çalıştırın. Verilerde NumPy 2.3.5 kullanıldı. GPU veya JPEG olmadan kayıtların birbirine uygunluğu sınanabilir.

~~~sh
set -eu
d=arastirma/sade-v4/odak
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/localcheck.py"
python3 -B "$d/tonalaudit.py"
python3 -B "$d/jointreport.py" Sade-V4-Merkez.html
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
(cd "$d" && python3 -B -m unittest material_test)
~~~

`tonalaudit.py --require-clean` ret ile çıkmalı. Varsayılan çağrının başarısı yalnız deney kayıtlarının tutarlılığı içindir. Tonal işleminde varsayılan sayısal denetimin durması ayrıca test edilir. Hatalı adayları yalnız ret nedenleriyle birlikte rapora ekleyen yol ayrı çalışır. 0,0001 sınırı değişmedi.

## Tam deneyi yeniden üretme

[İlk dokuz seri](REPLAY.md) için kullanılan veri ve sürücü koşullarını sağlayın. DATA dokuz SHA-256 doğrulamalı görüntünün, V3DIR değişmez kontrol programlarının mutlak dizinidir. Linux yerel denetiminde Vulkan 1.3, doğrulama katmanları, llvmpipe, g++, glslangValidator ve spirv-val kullanıldı. Hesaplar aynı derleyiciye duyarlıdır. Aşağıdaki komutlar üretilen kayıtları yeniden yazar. Farkları karşılaştırmak için temiz ve ayrı bir kopya kullanın.

~~~sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=2
d=arastirma/sade-v4/odak
(
  cd "$d"
  python3 -B jointfit.py "$DATA"
  python3 -B jointsolve.py
  python3 -B tonaltrain.py "$DATA"
  python3 -B tonalsolve.py
  python3 -B tonalbound.py
  python3 -B tonalfit.py "$DATA"
  python3 -B tonalanchor.py "$DATA"
  for phase in jointfit tonal; do
    if [ "$phase" = jointfit ]; then model=joint; else model=tonal; fi
    python3 -B stills.py "$DATA" --candidate "${model}model.py" --out "evidence/stills_$phase.json"
    python3 -B lines.py --candidate "${model}model.py" --out "evidence/lines_$phase.json"
    python3 -B blind.py --candidate "${model}model.py" --out "evidence/blind_$phase.json"
    python3 -B "${model}transfer.py"
    python3 -B material.py "$DATA" --candidate "${model}model.py" --out "evidence/material_$phase.json"
  done
  python3 -B material.py "$DATA"
  python3 -B frontier.py "$DATA"
  python3 -B energy.py "$DATA"
  python3 -B tonalenergy.py "$DATA"
  python3 -B jointlong.py --rerun
  python3 -B surface.py
  python3 -B surface.py --candidate jointmodel.py --dependency jointfit.py echomodel.py evidence/jointweights.json evidence/weights.json evidence/gradweights.json --out evidence/surface_jointfit.json
  python3 -B surface_change.py
  python3 -B surface_check.py
  python3 -B unseen_scene.py
  python3 -B unseen.py
  python3 -B unseen_report.py --case different/88/fine/0/missing
  python3 -B synced.py
)
for phase in jointfit tonal; do python3 -B "$d/cost.py" "$phase"; done
python3 -B "$d/contact.py" "$V3DIR"
python3 -B "$d/jointdiag.py" "$V3DIR"
python3 -B "$d/jointparity.py"
if python3 -B "$d/tonalparity.py"; then exit 1; fi
python3 -B "$d/tonalarithmetic.py"
python3 -B "$d/tonalaudit.py"
~~~

[İlk ret ve işlem sırası deneyi](TONALPARITY.md) kaynak özetleri ve sayısal sonuçların tümünü karşılaştırır. Birinci yerel Tonal derleme girişinde bağıl başlık bulunamadı. Tam gölgelendiricinin kaynak dizinini glslangValidator için dahil etme yoluna ekleyerek dört program doğrulandı. Sayısal Merkez denetiminde geçmiş kapalıyken ilk CPU kontrolünün varsayılan skalerleri dizi girdisinin hassasiyetini değiştirdi. Kontrol, aynı FP32 girdilerde geçmişi güncel değere eşitleyerek sıfır yenilemeyi denetliyor. CPU ile Vulkan arasındaki üst sınır aynı.

## Yazılımsal Vulkan kayıtları

Her yeni satırda iki bağımsız iş kaydı var. Her işte V3 ve dört adayın kontroller dahil 8.256 karesi işlendi. Önceki 18 kayıtla birlikte 181.632 kare. 22 işin her birinde tam 691 satır var. Her kayıt için dokuz kusurlu kopyanın reddi ve özgün V3 eşitliği tekrar sınandı. Yerel alternatif sürücü çıktıları CI yerine geçirilmedi. Ek yerel Vulkan işaret ölçümleri ile CPU dizileri bu sayıya dahil değil.

| Seri | Dondurma | GitHub Actions | base SHA-256 | alt SHA-256 |
|---|---|---|---|---|
| Merkez | 6cad77a065b36c963f71342c44257642e0a263ba | [52035550936](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52035550936) | 0ca6673350a8733dcbd227196db78d987ce5fa0f7c8d4f46cda97d169ca74f3a | c552806001db5e6e354aa80fbe39fff9f949ba50dc526040ced76c725f9c52a0 |
| Renk tepkisi | c32b5a17656081300eb66307333fd354a7e65fb1 | [52037093404](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52037093404) | dbb4d668fe966b1a0f9c5e20d9f9d0fee17826b4b6d7550a0b6a2c93f643641f | e9b4672c751d89afba765ac98c300117a7b17250b005307a5e76901573c69bfd |

Yerel sürücü farklarını görmek için geçici bir çıktı dizini kullanın. CI girdileri ve oluşturma tarifi [iş akışında](../../../.github/workflows/sade-v4-odak.yml).

~~~sh
set -eu
d=arastirma/sade-v4/odak
out=$(mktemp -d)
for phase in jointfit tonal; do
  for net in base alt; do
    EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" "$phase"
  done
done
sha256sum "$out"/*.txt
~~~
