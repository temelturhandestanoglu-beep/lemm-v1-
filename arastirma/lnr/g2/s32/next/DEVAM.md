# R42’yi doğrulama ve araştırmaya devam

Geçerli oyun paketi R42. [Aday özeti](candidate.json) ve [son otomatik karar](state.json) aynı ağırlığa bağlıdır. [R32](evidence/candidate32.json) ve [o aşamadaki sonuç](evidence/state32.json) saklandı. [Deney dizini](evidence/survey.json) her ağırlığın girdilerini ve durumunu gösterir. İndirme ve kurulum gerektirmeyen ilk kontroller Linux’ta Python 3.12 ile çalışır. Eğitim ve sayısal testler için CPU PyTorch, NumPy, Pillow, C++17 ve [sabit bağımlılıklar](../../../requirements.txt) gerekir. Kullanılan Python 3.12.14, NumPy 2.3.5 ve PyTorch 2.8.0+cpu. Komutların dizini `arastirma/lnr/g2`.

```sh
python3 s32/next/lnr.py doctor
python3 s32/next/lnr.py verify
python3 s32/next/lnr.py report
python3 s32/next/lnr.py test
python3 s32/next/lnr.py continue
```

Son komut önce R49–R52 eğitim kayıtlarını doğrular. .work/lumen/factor/ altında geçerli, tamamlanmamış bir eğitim varsa model, Adam durumu ve örnekleme sırasıyla sürdürür. Tam sonuçları ve yalnız depoda bulunan arşiv kayıtlarını yeniden eğitmez. [İki ayrı 400. adım kaydından devam deneyi](factor/README.md). Ardından sınırlı R40–R41 ışık deneylerinin kuyruğundaki eksik işleri sürdürür. 391, 947 ve 2027 için altı iş tamamlandığında `queue exhausted` döner. Biten araştırma adayları ve başarısızlıklar yeniden eğitilmez. Komut kendi kendine çalışan kalıcı görev oluşturmaz. Bu makinede altı iş bitmiştir. Yeni bir arşivde `continue --one` art arda iki kez R40-391 ve R41-391’i çalıştırır. Yerelde çalışma ortamı etkin değilse burada kullanılan yorumlayıcı `../.work/fresh/bin/python3` idi.

Kuyruk tek yazıcı kilidini kullanır. Eğitim sırasında ölçüm başlatmayın. .work/lumen/paired içinde kaynak ve ebeveyn özetine bağlı tarif, veri, optimizer, model, rastgele durum ve tamamlanma özetleri saklanır. Kesinti sırasında yalnız tam yazılmış kayıt seçilir. Özet değiştiyse veya kayıt bozuksa işlem durur. [37’den 60’a eşlik](evidence/continuity.json), [önceki temiz kopya](evidence/clean.json) ve [sürüm 14 okuyucusuyla yinelenen altı iş](evidence/retrain14.json). Sürüm 14 desteği eklenince yükleyicinin özeti değişti. Bu yüzden aynı tohumlar ayrı tarifte kontrol edildi. Altı sonuç da eski ağırlıklara bayt düzeyinde eşit çıktı. Eski arşiv kaydı 142 testi kapsar. Son ağaçtaki test sayısı test komutunun kendi çıktısındadır.

## R42’yi temiz kopyada tekrar üretme

Tüm `arastirma/lnr` ağacı gereklidir. Git kopyasında yalnız temiz `arastirma/lnr` dalı kabul edilir. Yerel Git geçmişine gereksinim duymayan ayrı yöntem, aynı commit’ten `git archive HEAD arastirma/lnr` ile alınmış temiz arşivdir. Eski dosyaları, ağırlıkları, izinleri ve yeni kontrol toplamlarını koruyun. Git dizini olmayan anlık kopya uzak dal kanıtı sunmaz.

Aşağıdaki üretim adımları boş çalışma alanında sınandı. Mevcut sonuç dizinlerini yeniden kullanmayın. Girdi önbelleğini özetleriyle doğrulayın. R17 ve R25 daha önce eğitilmiş, küçük sabit başlangıç ağırlıklarıdır. R32 ölçeri, ardından R39 düşük pozlama uzmanı yeniden eğitilir. R42 aynı katsayıları yeni destek hesabıyla dışa aktarır. [Doğrulanmış girdiler ve sonuçlar](evidence/reproduce42.json).

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p .work/lumen
export TMPDIR="$PWD/.work"
python3 -P - <<'PY'
from train import RAY,LIGHT
import scene2,light32
for split in ('train','dev'):
    for gen,root in ((scene2,RAY),(light32,LIGHT)):
        folder=root/split
        if not (folder/'manifest.json').is_file():gen.generate(split,folder)
        print(split,gen.__name__,len(gen.verify(split,folder)))
PY
python3 -P -m domain.fit .work/lumen/replay-domain
cmp .work/lumen/replay-domain/r32/model.lnr s32/next/models/r32.lnr
python3 -P -m lowlight
cmp .work/lumen/lowlight/r39.lnr s32/next/models/r39.lnr
python3 -P -m chart
cmp .work/lumen/projection/r42.lnr s32/next/models/r42.lnr
python3 s32/next/win/package_windows.py s32/next/models/r42.lnr .work/rebuilt42.zip
cmp .work/rebuilt42.zip s32/next/delivery/r42-win-source.zip
```

R32’de 391 tohumu, 768 özgün karo sahnesi ve 2.400 Adam adımı kullanıldı. R39'da R17'nin doğrudan kolu ve R32'nin ölçeri korunur. Film kolu 1.000 adımda düşük pozlamada eşli veriyle güncellenir. R42’de mimari sürümü 14 yapılır. Kaydedilmiş 2.683 katsayı R39’la aynıdır. Aynı veri ortamında yeni malzeme, ölçer ve dolgu ışığı denemelerini ayrı ayrı tekrarlamak için `python3 -P -m balance`, `python3 -P -m mixture` ve `python3 -P -m fill` kullanılır. Sonuçları .work/lumen/projection içinde tutun. Kaynak ağacına kopyalama otomatik değildir.

## Ölçümler

```sh
M=s32/next/models/r42.lnr
python3 -m controls.score .work/field42.json.gz --candidate "$M"
python3 -m controls.compare .work/field42.json.gz s32/next/controls/development.json.gz .work/pairs42.json.gz
python3 s32/next/geometry/evaluate.py --model "$M" --out .work/shape42.json.gz
python3 s32/next/temporal/evaluate.py --model "$M" --alpha 1 --out .work/trails42.json.gz
python3 s32/next/temporal/frame_study.py --model "$M" --out .work/frame42.json
python3 s32/next/exposure.py .work/exposure42.json.gz
python3 -m field.native_check .work/native42
```

Önceden görülmüş ray2 ve Light32 gerileme kümelerinin özgün üreticileri kullanılır. Bunlar yeni sınav değildir. Aşağıdaki kod, eksik olan eski girdileri aynı tariften üretir. `benefit.base.legacy` bilinen manifesti denetler.

```sh
python3 -P - <<'PY'
from benefit import base
for name,gen,path in [('ray2',base.scene2,base.RAY/'exam'),('light32',base.light32,base.LIGHT)]:
    if not (path/'manifest.json').is_file():gen.generate('exam',path)
    base.legacy(name)
PY
python3 -m benefit.compare "$M" .work/benefit42.json.gz
```

Linux oyun denemesinde ayrı SDK, doğrulanmış Neverball kaynakları, Xvfb ve xdotool gerekir. İlk hazırlama `python3 -c 'import client as c; c.install(c.HERE/"models/r42.lnr",offline=False)'` ile yerel .work/lumen/game alanına yapılabilir. Bu işlem ağ erişimi gerektirir. Özel Xvfb açabilen bir oturum kullanın. Doğrulanmış Vulkan başlıkları ve yükleyici yolları LNR_VK_HEADERS ve LNR_VK_LIB ortam değişkenleriyle sağlanır. Burada yazılım Vulkan sürücüsü kullanıldı.

```sh
python3 s32/next/parity.py "$M"
python3 s32/next/live.py "$M" .work/cycle42.json all
python3 s32/next/live.py "$M" .work/negative42.json negative
python3 -m taa.replay "$M" .work/taa42.json
python3 s32/next/light42game/compare42.py .work/lighting42.json
python3 s32/next/silver/viewer.py --model "$M" --check
python3 s32/next/silver/paired.py compare --model "$M"
```

Yüksek çözünürlük için [ayrı rotaları](high/R42.md) izleyin. Linux deneme kopyasını ayrıca kaldırmak için aşağıdaki kilitli komutu kullanın.

```sh
python3 - <<'PY'
import client as c
with c.exclusive():
    print(c.rollback(c.HERE/'models/r42.lnr'))
PY
```

## Haricî kanıt

[Ayrı Windows ölçüm kayıtları](audit/KULLANIM.md) için `report --speed PLAN ROOT INDEPENDENT_SHA --long PLAN ROOT INDEPENDENT_SHA` kullanılır. Her seçenek kendi planını, kökünü ve önceden bağımsız sabitlenmiş özeti alır. [Silver eşleme ve kilit](silver/README.md) için aynı komuta aile başına bir `--silver DIZIN` ile tek `--silver-lock KILIT` eklenir. Sınav kilidi tek kullanımlıktır. Gerçek kayıt olmadan sınav açmayın. Bu çalışmada yalnız eksik giriş ve yapay doğrulayıcı kontrolleri yürütüldü. Rapor bilinen gerilemelerden olumsuz karar çıkarabilir. Yeni bağımsız kalite sınavı ve gerçek Windows kurulum kanıtı gelmeden olumlu kabul üretmez. Yalnız donanım ve Silver verisi eklemek R42’nin kalite kusurlarını gidermez.
