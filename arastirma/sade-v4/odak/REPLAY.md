# 3,00 · Deneylerin tam tekrarı

Tam depo ve Python 3.10+ kullanın. V3 ve eski deneylere göre eşleşme doğrulanmadan sonuç kabul edilemez. Hesapları değiştirmeden arşivden yeniden üretmek için depo kökünde aşağıdaki komutlar yeterli.

```sh
set -eu
d=arastirma/sade-v4/odak
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$d/localcheck.py"
python3 -B "$d/audit.py"
python3 -B "$d/report.py" Sade-V4-Odak.html
for t in timing reference izlek/donanim odak; do
  (cd "arastirma/sade-v4/$t" && python3 -B -m unittest discover)
done
```

`audit.py --require-clean` eksik fiziksel ölçümü reddeder. 18 Vulkan kaydının her birinde 691 satır, 9 kasıtlı bozuk kopya ve arşiv V3 kontrolleri var. Önceki sekiz serinin tüm özetleri tekrar doğrulanır. Tam CPU testini yeniden yapmak istiyorsanız önce [ilk dört seri ve kurulum](HOW.md) adımlarını ayrı bir kopyada uygulayın. O belgedeki eski sürüm yalnız ilk dört serinin tarihsel karşılaştırması için. Ek çalışmalar için bu dosyayı içeren son kaydı kullanın. `DATA` dokuz özgün JPEG dosyasının bulunduğu mutlak dizin.

```sh
set -eu
cd arastirma/sade-v4/odak
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B residualtrain.py
python3 -B age.py
python3 -B scope.py
for k in echo residual recovery opening; do
  python3 -B stills.py "$DATA" --candidate "${k}model.py" --out "evidence/stills_$k.json"
  python3 -B lines.py --candidate "${k}model.py" --out "evidence/lines_$k.json"
  python3 -B blind.py --candidate "${k}model.py" --out "evidence/blind_$k.json"
  python3 -B "${k}transfer.py"
  python3 -B "${k}parity.py"
done
python3 -B echotransfer.py --novel
python3 -B lines.py --candidate pairmodel.py --out evidence/lines_pairs.json
python3 -B blind.py --candidate pairmodel.py --out evidence/blind_pairs.json
python3 -B longrun.py --jobs 2 --candidate echomodel.py
python3 -B longrun.py --jobs 2 --candidate residualmodel.py --out evidence/longrun_residual.json
python3 -B longrun.py --jobs 2 --candidate recoverymodel.py --out evidence/longrun_recovery.json
python3 -B foliage.py --candidate residualmodel.py
```

[İkinci yaprak koşusunu geçici dizinde yapın](RECOVERY-LONG.md). [İki nesneli dönüş sınavı](RETURNING.md) için kontrol özetini önce ayrı hesaplayın. Sonrasında [hareket özeti](LONG.md), [1.024 odak çifti](SCOPE.md) ve [48 açılmanın yaş ayrımı](RECOVERY.md) ayrı incelenebilir.

Vulkan komutları için depo kökünde derleyici ve sürücü ortamını [ilk dört seri](HOW.md) ile aynı şekilde hazırlayın. V3 örnek SPIR-V dizinini `V3DIR` ile belirtin. Her çalışma ayrı geçici kayda yazılır. Aşağıdaki adımlar yalnız yeni beş seri içindir.

```sh
set -eu
d=arastirma/sade-v4/odak
out=$(mktemp -d)
for k in echo residual recovery opening invariant; do
  python3 -B "$d/cost.py" "$k"
  for net in base alt; do
    EDIT="$net" OUT="$out" bash "$d/run.sh" "$V3DIR" "$k"
    cmp "$out/$k-$net.txt" "$d/evidence/$k-$net.txt"
  done
done
```

## Kaynak ve üretim bilgileri

| Seri | Sabit kod | GitHub Actions |
|---|---|---|
| Odak | 843c737 | [52026741288](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52026741288) |
| Uyum | 3a8793e | [52026617075](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52026617075) |
| Türev | fe0d0d0 | [52026983522](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52026983522) |
| Birleşim | b06c126 | [52027510587](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52027510587) |
| Yenileme | d3841fd | [52028997726](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52028997726) |
| Kestirim | 269fd9e | [52029571440](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52029571440) |
| Uyum kontrolü | fa6a504 | [52030227374](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52030227374) |
| Açılma | 33e774e | [52032060602](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52032060602) |
| Toplam | 87045fb | [52033477774](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52033477774) |

İlk dört seri, dal adı belirtilmeden önce oluşturulan `arastirma/sade-v4-izlek-devam` dalında çalıştı. Kayıtları c8218a6 üzerine aktaran ilk çalışma kaydı 4d3c7c1. Sonraki beş seri yalnız istenen `work/lemmylevni-2.1.19-sade-v4` dalında çalıştı. İş akışı yalnız bu dalda `odak/replay-series.txt` değiştiğinde tetiklenir. GitHub içeriğini yalnız okur, ürün derlemesi ve yayımlama yapmaz.

Ek eleme için `python3 -B arastirma/sade-v4/odak/paircheck.py` karşılıklı komşu deneylerini kontrol eder. [İkili işaretçi deneyi](GATE.md) için Vulkan ortamı hazırlanmış depo kökünde `python3 -B arastirma/sade-v4/odak/gate.py "$V3DIR"` çalıştırın. Her ikisi de ana karşılaştırmadan ayrıdır.

[Eğik nesne deneyi](DIAGONAL.md) için `python3 -B arastirma/sade-v4/odak/diagonal.py "$V3DIR"` ve ardından `python3 -B arastirma/sade-v4/odak/diacheck.py` çalıştırın. [En büyük yerel gerilemeleri](WORST.md) aynı konumda yeniden doğrulamak için `python3 -B arastirma/sade-v4/odak/worst.py --jobs 2` kullanın. Dışarı verilecek araştırma arşivi temiz bir çalışma kopyasında `python3 -B arastirma/sade-v4/odak/package.py /tmp/odak` ile hazırlanabilir.

[Son artışın giriş ve çıkış karşılaştırması](ATTRIBUTION.md) ve [toplamdan kestirim](INVARIANCE.md) için yazılımsal Vulkan ortamında depo kökünden başlayın. Arşivdeki CPU ve Vulkan ölçülerini yeniden hesaplama işlemlerini ayrı kopyada yapın.

```sh
set -eu
cd arastirma/sade-v4/odak
python3 -B attribution.py "$V3DIR"
python3 -B transitions.py
python3 -B invarianttrain.py "$DATA"
python3 -B stills.py "$DATA" --candidate invariantmodel.py --out evidence/stills_invariant.json
python3 -B lines.py --candidate invariantmodel.py --out evidence/lines_invariant.json
python3 -B blind.py --candidate invariantmodel.py --out evidence/blind_invariant.json
python3 -B invarianttransfer.py
python3 -B invariantparity.py --candidate invariantmodel.py --shader invariantshader.py --names netgain potential bend combined --out evidence/parity_invariant.json
python3 -B splitprobe.py
python3 -B limiter.py
(cd ../../.. && python3 -B arastirma/sade-v4/odak/cost.py invariant)
python3 -B repeatdiag.py "$V3DIR"
python3 -B repeatdiag.py
```
