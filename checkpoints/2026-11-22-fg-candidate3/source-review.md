# Birleşik candidate.3 kaynak kabulü — workflow CLI kapanışı

**Sonuç:** Açık **Critical / Important / Minor = 0 / 0 / 0**. Güncel temiz kaynak dondurulabilir; bütün son derleme/CPU/paket kapıları bu yeni kimlikle yeniden çalışmalıdır.

- Güncel ürün revizyonu: `7b63c219e046db6ba07d78cfc6395f727526dff4`.
- Güncel Git ağacı: `8eb9e893bdf0369efb15f8cfcdcd17d24ae9121e`.
- Önceki kaynak incelemesi: `073472d7b46fad5d593c5cf96e0f8534060f1e49`; değişmeden korunan `rejected-freeze-073472d/source-review.json` ve `.md`.
- Ürün dosyaları değiştirilmedi. İnceleme başında/sonunda çalışma ağacı temiz; `git diff --check` başarılı.

## Reddedilen deneme

073 kaynağındaki gerçek CPU iş akışı 24 adımın tamamını bitirdi; **23 adım geçti, 18. adım exit 2 ile kaldı**. Workflow XeLL runner'ına `--repo .` gönderiyordu; runner yalnız `--source` kabul ediyor. `argparse` test senaryolarını çalıştırmadan hata verdi. Bu nedenle önceki standalone XeLL başarısı o workflow adımının başarısı sayılamaz; 073 teslim kabulü verilmedi.

Ham ret kayıtları `rejected-freeze-073472d/REJECTION.json`, `18.sh`, `18.log`, `cpu-results.json` altında. Eski altı PE ve kaynak restore başarıları `attempts/073472d-workflow-cli` içinde tarihsel denemeye bağlı tutuluyor; assembly başlamadı. Bu sonuçlar yeni kaynağın son kabulü olarak etiketlenmedi.

Korunan önceki kaynak incelemesi özetleri:

- JSON: `ddd592b5130d4f048dc55dc9018cca47d8332615b469a60221d26301e7c43a74`.
- Markdown: `4db9c2c90ed32aed097659d127f85076b252b0030dbe9fbef74a0d82ac618206`.

## Değişiklik ve üretim eşitliği

`073472d → 7b63c219` farkı yalnız workflow'daki **`--repo .` → `--source .`** çağrısı ve bu reddi açıklayan geliştirme kaydıdır. Yalnız 18. run adımı değişti; workflow 24 adım içeriyor.

**8.664 izlenen girdinin diğer 8.662'si dosya kipi ve Git blob kimliğiyle aynı.** OptiScaler üretim kodu, external bağımlılıklar, packaging tarifleri, tests ve tools alt ağaçlarının Git kimlikleri bütünüyle aynı. Önceki native ANR, XeLL ve Vulkan kaynak incelemeleri bu byte eşitliğiyle taşınabilir. Ayrıntılı yeni/önceki kimlikler eşlik eden JSON'dadır.

## Güncel kaynakta taze çalıştırılan kontrol

Mevcut workflow YAML'ından 18. adımın tam `run` gövdesi alındı; bu gövde **gerçek `bash`** ile güncel ürün dizininde çalıştırıldı. `set -euo pipefail`, `tee`, gerçek `RUNNER_TEMP`, `PYTHONDONTWRITEBYTECODE=1`, pipeline'ın sanitizer ortamı ve PowerShell PATH öneki korundu.

- Shell dönüşü: **0**.
- Gerçek XeLL runner sonucu: **20/20 senaryo**, **0 başarısızlık**.
- ASan + UBSan; bilinçli başarısız-retirement sahipliği için leak detector kapalı.
- Ürün kaynağı çalıştırma boyunca değişmedi.

Kanıt: `review-workflow-cli-7b63/execution.json`, tam `18.sh` / `18.log` ve aynı dizinin `runner-temp/release22/round3/xell/replay/result.json` kaydı.

Script SHA-256: `ad7ef54cfa68962eda38525e874a9591d85d06e784599ad0767f1df19a62377e`. Günlük SHA-256: `bcd2155c6af21bb92dff3135eac5ebd95a6c6ce2cfc8529d4c9959e1d88f0c13`.

## Kapsam sınırı

Bu takipte taze çalıştırılan kontrol yalnız düzeltilen 18. workflow adımıdır. Önceki Vulkan 16+11, no-child parent 12, visibility 2, diagnostics 46 ve GL 17 sonuçları **073 üzerinde yürütülmüş tarihsel kanıtlardır**; yeni kaynakta tekrar koşulmuş gibi sunulmaz. Bütün production/test bloblarının aynı olması, önceki dar kaynak kabulünün geçerliliğini korur; yeni tam workflow/derleme/installer kabulünün yerini tutmaz.

Yeni 24 adımlı CPU, altı PE, kaynak restore, paket assembly, gerçek candidate.2 → candidate.3 matrisi ve bağımsız artifact kabulü henüz bu kaydın sonucu değildir. Fiziksel Windows oyunu, GPU, özel SDK/host-model veya gecikme/görüntü ölçümü yapılmadı.
