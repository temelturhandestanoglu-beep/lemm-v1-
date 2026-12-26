# Sade V4 · Eksen deneyini yeniden çalıştırma

Python 3.11 ve üzeri, NumPy ve Pillow gerekir. HTML üretimi için Pandoc ve lxml kullanıldı. Python doğrulama ifadeleri açık kalmalı. Arşivde tek başına kurulabilir bir oyun sürümü yok.

## Ölçülen verileri denetleme

Arşivi yeni bir dizine aç. İlk komutu arşivin kökünde çalıştır.

```bash
sha256sum --quiet -c SHA256SUMS
cd eksen
python3 -B replay.py
python3 -B verify.py
python3 -B decision.py
```

replay.py beş çalışmadaki ikişer kaydı okur. Her dosyada 691 doğrulama ve ölçüm satırı bulunur. K ve J işaretli hareket kayıtlarındaki adımlar büyüme, sönme ve işaret değişimine tam ayrılmalıdır. Önceki turda ölçülen V3 ile Glide kontrol değerleri yeniden karşılaştırılır. 16 kasıtlı bozuk kayıt ayrı bir geçici dizinde reddedilir.

verify.py fiziksel GPU süresi hakkında hüküm vermez. Hesapları, test boyutlarını, karşılaştırma yöntemlerini ve derleyici raporlarını denetler. decision.py sayısal gerilemeleri listeler. Aynı koşuldaki farklı hata türleri toplanmamalıdır. Tekil adım sayısı için payda tüm geçişlerdir. Yalnız V3 sabitken adayın bir kodu aştığı adımlar yeni sayılır. Düz veya dokulu yüzey tablosunda payda V3’ün sabit kaldığı adımlardır. decision.py --require-clean tüm seçeneklerde en az bir gerileme varken 1 döndürür. Bu sonuç arşivin bütünlük sınamasından ayrıdır.

## CPU deneyleri

Aynı ana dizinde, eksen içinde çalış. Önce uyum katsayılarını, sonra testleri üret. Kullanılan ana aday axis.py dosyasıdır. solo.py yalnız sabit yüzey karşı deneyi yapar.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 fit.py data
python3 joint.py data
python3 diagnostic.py --out evidence/diagnostic.json
for t in tiles filament transverse oblique rails exposure transitions
do
  bash trial.sh "$t" data
done
python3 toneprobe.py
python3 terrain.py
python3 solo.py data
for t in phase boundary extremes spectrum
do
  python3 "$t.py"
done
for t in noise colour streams realtex stream
do
  bash stress.sh "$t" textures
done
python3 verify.py
python3 decision.py
```

Dikey, yatay ve çapraz dosyalar aynı ölçü tanımını kullanır. Ayrıntılar omuz/FILAMENT.md, omuz/TRANSVERSE.md, eksen/OBLIQUE.md, eksen/DIAGNOSTIC.md ve eksen/TONEPROBE.md içinde. NumPy komşular için dizi kaydırma kullanır. Sabit görüntüde tüm komşular kesimden önce alınır ve altı piksellik kenar atılır. Hareket deneyleri iç bölgedeki noktaları izler. Tahmin modeli ile gerçek ağın aynı tepkiyi vereceği varsayılmaz.

## Shader ve Vulkan

Arşivdeki Python kodu ve kayıtlar sayısal tekrar için yeterlidir. Gerçek shader derlemesi için ilgili GitHub araştırma dalı, depodaki üçüncü taraf kaynaklar, Vulkan araçları ve derleyiciler gerekir. Depo kökünde çalış.

```bash
lab=arastirma/sade-v4/eksen
sha256sum -c arastirma/sade-v4/v3.sha256
GEN=shader bash "$lab/static.sh" glide onlya onlyx neither
GEN=center bash "$lab/static.sh" direct replica softcap flatcap
GEN=model bash "$lab/static.sh" grain texture balance steady
GEN=flex bash "$lab/static.sh" equal bound disagree reserve
GEN=ridge bash "$lab/static.sh" lightequal lightreserve prism shield
python3 -B "$lab/cost.py"
```

V3 SPIR-V klasörünü .github/workflows/sade-v4.yml ve tests/ci_vulkan218.sh ile hazırla. Ardından aşağıdaki döngü her ölçümü yeni bir dizine kaydeder. V3 dosyalarına veya kurulu oyuna yazmaz. Derleyici ve sürücü farkları sonuçları etkileyebilir.

```bash
set -euo pipefail
logs=$(mktemp -d)
for group in terms center model flex ridge
do
  for net in base alt
  do
    EDIT="$net" bash "$lab/run.sh" "$RUNNER_TEMP/v3" "$group" 2>&1 | tee "$logs/$group-$net.log"
    grep -E '^(MSTART|ASTART|[IPAKJ](ROW|DONE|LOCK)|[IK]ACTIVE|ICOLOR|RROW|AFIELDS|AAGE|[JK]PA(TH|RT)) ' "$logs/$group-$net.log" > "$logs/$group-$net.txt"
    cmp "$lab/evidence/$group-$net.txt" "$logs/$group-$net.txt"
  done
done
```

Her çalışmada aynı yalıtılmış test çağrısını kullandık. confirm/run.sh araştırma bağlantısı testler başlatıldıktan sonra eski içeriğine döndü.

## Raporu tekrar üretme

Arşivin eksen dizininde çalış.

```bash
mkdir -p ../out
python3 -B deliver.py data textures ../out
cmp ../Sade-V4-Eksen.html ../out/Sade-V4-Eksen.html
```

Rapor çizimleri ve tabloları doğrudan ölçümlerden üretilir. Güncel çalışma kayıtları yeniden üretilirse sürüm farklılıklarından kaynaklanan son basamak farkları olabilir.
