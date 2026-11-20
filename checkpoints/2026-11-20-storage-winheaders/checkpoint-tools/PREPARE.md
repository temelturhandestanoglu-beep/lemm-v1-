# Windows başlığı düzeltmesi için kaynak ve kanıt kaydı

Bu devam, donmuş `6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739` kaynağına tek dar başlık düzeltmesi ekler. Yeni kaynak `lemmylevni-storage-winheaders` içindeki `fa558cc1ae7ff4007118d5fe14b51a8e75c8d355`, tree `97f89f9af144b39587e6c40faa4f181b43fac191` olmalıdır. Önceki kaynak, test, checkpoint ve replay dosyalarının üzerine yazılmaz.

`MochizukiStorageRoots.h`, Windows başlığını alırken `NOMINMAX` durumunu yerel olarak korur. İşlev gövdeleri ve 13 adımlı CPU workflow değişmez. Kalıcı derleme regresyon kapısı, altı temiz PE derlemesi içindeki gerçek tam core derlemesidir. Ayrıca gerçek Windows SDK'sıyla eski başarısız üretim dosyası ve dört başlık sırası/makro durumu RED/GREEN olarak kaydedilmiştir; bağımsız inceleyici gerçek üretim dosyasını ayrıca derlemiştir.

## Kaynak ve inceleme şeması

`storage-winheaders-validation/SOURCE-IDENTITY.json` zorunlu alanları:

- `source_revision`, `source_tree`: temiz commit ve tree kimlikleri.
- `source_clean: true`, `source_files`: gerçek takipli dosya sayısı.
- `source_manifest_sha256`: mevcut kaynak baytlarının kanonik manifest özeti.

`storage-winheaders-validation/INTEGRATION-REVIEW.json`:

- `passed: true`, `reviewer: "/root"`, güncel `source_revision` ve `source_tree`.
- `source_base_revision: "6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739"`.
- `files: {göreli_kaynak_yolu: sha256}`: yalnız bu tabandan yeni HEAD'e değişen dosyaların tam kümesi.
- `diff_sha256`: aynı iki commit arasındaki `git diff --binary` baytlarının özeti.
- `prior_integration`: eski `storage-vulkan-validation/INTEGRATION-REVIEW.json` referansı; SHA-256 `89a5e660f432f7caed2a5dd18ce8d310370b46573627cdba86b9b3e2af76b1ff`.
- `independent_reviews`: önceki iki satır birebir korunarak sırasıyla `storage`, `vulkan`, `winheaders`. Her satır `approved`, `reviewer`, `implementer`, `source_base_revision`, `report`, `identity`, `files` taşır. İnceleyici uygulayıcıdan farklıdır.
- `workflow_merge`: güncel `final_sha256`, `previous_run_steps_preserved: true`, `run_steps: 13`. Workflow baytları Git `6a92b2c` ile aynı olmalıdır.

Her dosya referansı `{path, bytes, sha256}` biçimindedir; `path` çalışma alanı köküne göredir. Önceki iki bağımsız incelemenin kaynak haritaları Git `6a92b2c` baytlarına bağlanır. Orijinal bileşen workflow'ları farklı olduğundan birleşik workflow, eski root entegrasyon kaydıyla ayrıca doğrulanır. Önceki yükleyici GREEN kaydı da tarihsel `6a92b2c` kanıtıdır. Yeni kalıcı yükleyici ve bütün CPU testleri güncel kaynakta tekrar çalışmalıdır.

Üçüncü incelemenin canonical dosyaları `continuation20/storage-winheaders/FINAL-REVIEW.md` ve `FINAL-REVIEW-IDENTITY.json` olur. Kimlik dosyası `approved: true`, boş `findings`, taban `6a92b2c`, incelenen güncel dosya özetleri ve gerçek SDK kanıtlarını taşır. Yeni değişen dosya kümesini eksiksiz kapsamalıdır.

## Güncel tam kapılar

```bash
source build-tools/bootstrap-scripts/activate-pinned.sh
python3 -B storage-winheaders-validation/delivery-tools/run-new-source-gates.py \
  --revision fa558cc1ae7ff4007118d5fe14b51a8e75c8d355
```

Driver, geçmişte tam geçen `profile-optimized-validation` komut şablonlarını yeni kaynak ve çıktı dizinlerine uyarlar. HEAD'in tek ebeveyni `6a92b2c` olmalıdır. Önce 13 CPU adımı ve altı temiz PE derlemesi, hepsi geçerse iç paket ve PowerShell kurulum matrisi çalışır. Dokuz rolün tamamı, 79 kurucu model vakası, aynı kaynakla derlenen altı PE ve 34 kurucu kaydındaki 82 gerçek PowerShell komutu korunur. Mevcut çıktı dizinleri veya STOP dosyası varsa başlamaz.

Önceki `storage-vulkan-validation` koşumu başarısızdır: CPU 13/13 ve beş diğer PE geçti; core derlemesi durduğu için paket/kurucu başlamadı. Eski kaynak kimliği, kaynak freeze, GATE-RUN, yedi controller, CPU script/günlükleri ve gerçek başarısız derleme komutu/günlüğü dar bir dosya listesiyle saklanır. Bu kayıtlar güncel kapıların yerine kullanılamaz.

## Son Windows alt kümesi

Son native hazırlayıcı yalnız yeni temiz kaynak kimliğiyle kullanılmalıdır:

```bash
python3 -B continuation20/storage-native-prepared/build-payload.py \
  --repo "$PWD/lemmylevni-storage-winheaders" \
  --revision fa558cc1ae7ff4007118d5fe14b51a8e75c8d355 \
  --tree 97f89f9af144b39587e6c40faa4f181b43fac191 \
  --out "$PWD/continuation20/storage-native-prepared/frozen-upload"
```

Bu komut yalnız yerel CI girdisi hazırlar. Gerçek Windows koşumu, API run/job kaydı ve metin çıktılarının alınması ayrıca gereklidir. Önceki denemeler başka adlarla korunmuş olmalı; mevcut `frozen-upload` üzerine yazılmamalıdır.

`FINAL-NATIVE-REVIEW.json` şeması önceki kuralları korur: gerçek koşumdan sonra `passed`, `windows_executed`, `source_subset_only` true; güncel kaynak commit/tree; tek üretim başlığının tam SHA-256 değeri; `run_id`, `job_id`, `workflow_commit`, `run_url`. `full_product_executed`, `private_host_or_models_executed`, `physical_gpu_executed` false kalır. `results`, `source_manifest`, `run_receipt` ve yeni `pre_run_review` referanslarının tamamı benzersiz `evidence` listesinde bulunmalıdır.

`pre_run_review`, son denemenin açık root incelemesidir. Güncel `REVIEW-INPUT.json` referansını, incelenen dosyaları, kaynak commit/tree ve başlık özetini, sekiz uzak metin dosyası ve 20 beklenen vaka kapsamını taşır. İlk denemenin `PRE-RUN-REVIEW.json` dosyası sonraki denemelerin onayı olarak kullanılmaz. R2'nin `PRE-RUN-REVIEW-RETRY.json` dosyası ve R3'ün ayrı ön incelemesi kendi kaynak/harness baytlarıyla bağlanır.

Collector, 20 vaka adını donmuş PowerShell kaynağından çıkarır; raporu her JSONL final olayı ve stderr kaydıyla eşleştirir. Uzun EXE ve DLL vakalarında gerçek modül yolu 260 UTF-16 biriminden uzun, callback sayısı en az iki olmalıdır. `long-exe-path` ayrıca tekil `native_long_exe_launch` olayında `explicit_application_name: true` ve `application_utf16_units > 260`; tekil `native_long_exe_exit` olayında `wait_succeeded: true`, `child_exit_code: 0` gerektirir. Kaynak/harness özetleri, Windows toolchain ve başarılı API sonucu eşleşmeden kabul oluşmaz.

İlk iki başarısız deneme ayrı tutulur. R1 derlemeden önce girdi hash kontrolünde durdu; 24 eski hazırlık/payload dosyası korunur. R2 kaynak hash denetimini, derlemeyi ve ilk dört vakayı geçti; uzun EXE başlatma hatasıyla bütün koşum başarısız kaldı. R2'nin 35 eski girdisi, gerçek API kaydı ve dışarı alınan 20 metin kaydı korunur. ANSI içeren job günlükleri mevcut `RETRIEVED.json` içinden kayıpsız UTF-8 olarak temsil edilir. Bu tarihsel sonuçlar son 20/20 kabulünü sağlamaz.

## Collector

Güncel dokuz kapı ve gerçek son native kanıt tamamlandığında:

```bash
python3 -B storage-winheaders-validation/delivery-tools/record-validation.py \
  --revision fa558cc1ae7ff4007118d5fe14b51a8e75c8d355
```

Eksik kanıtı veya farklı kaynağı kabul etmez; mevcut `VALIDATION.json` üzerine yazmaz. Üç kapalı regresyonun kapsamı depolama davranışı, kontrollü Vulkan sorgusu ve Windows başlığı derlemesiyle sınırlıdır. Bütün ürün, özel host/model, fiziksel GPU, oyun, FPS/kalite ve kararlı sürüm kabulü alanları false kalır.

## Sekiz adımlı kaynak kurtarma

`PREPARATION.json`, exporter ve replay helper'larının özetlerini saklar. Replay helper öncekiyle aynı baytlardır. Exporter ayrıca yeni HEAD'in tek ebeveynini, ilk yedi adımın eski storage/Vulkan checkpoint'iyle ve ilk beş adımın profil checkpoint'iyle birebir aynı olduğunu doğrular. Çıktıları exclusive olarak açar.

Aşağıdaki komutlar yalnız ilgili çıktı dosyaları henüz yokken çalıştırılır. `replay-repo`, root tarafından bağımsız kaynak arşivinden geri kurulmuş temiz `1005060dda55b2422bcc6be60dca8e52fd9b04e8` tabanı olmalıdır. Mevcut replay veya kanıt dosyaları silinmez, taşınmaz, yeniden kurulmaz.

```bash
set -euo pipefail
checkpoint_dir=continuation20/storage-winheaders-checkpoint
source_repo=lemmylevni-storage-winheaders
revision="$(git -C "$source_repo" rev-parse HEAD)"
tree="$(git -C "$source_repo" rev-parse 'HEAD^{tree}')"
python3 -B "$checkpoint_dir/create-checkpoint.py" \
  --repo "$source_repo" --revision "$revision" \
  --evidence storage-winheaders-validation/SOURCE-IDENTITY.json \
  --out "$checkpoint_dir/source-checkpoint.json"
read -r checkpoint_sha _ < <(sha256sum "$checkpoint_dir/source-checkpoint.json")
python3 -B "$checkpoint_dir/replay-checkpoint.py" \
  --repo "$checkpoint_dir/replay-repo" \
  --checkpoint "$checkpoint_dir/source-checkpoint.json" \
  --sha256 "$checkpoint_sha" --commit "$revision" --tree "$tree" \
  --record "$checkpoint_dir/REPLAY-RESULT.json"
```

Kaynak replay sırasında ürün testleri tekrar çalıştırılmış sayılmaz. Eski yedi adımlı checkpoint SHA-256 `28ac11c9e66a71b9e6aa779de06c9af3e66ce7e6e3a44460d983a90419d172e8`; eski beş adımlı profil checkpoint SHA-256 `0a817974b819b0f52dc4aa6df2f7a95298f8dab61290c297baec3561736aa09e` sabittir.

## Özel kaynak checkpoint payload'ı

```bash
python3 -B continuation20/storage-winheaders-checkpoint/build-upload.py \
  --revision fa558cc1ae7ff4007118d5fe14b51a8e75c8d355
```

Yalnız kaynak, replay, güncel validation, üç inceleme, gerçek SDK RED/GREEN, eski başarısız kapılar ve native referanslar eşleşirse atomik `upload/` çıktısı oluşturur. Mevcut çıktının üzerine yazmaz. Hedef depo `temelturhandestanoglu-beep/lemm-v1-`, hosting ebeveyni `c06a6877da584a1acd3f3ed93d05d58bcd2ff6c7`, taban tree `47878235fc3b4b1b0ead8190bbb62110027dc71e`, prefix `checkpoints/2026-11-20-storage-winheaders/`.

Yalnız UTF-8 metin kaynaklar ve sınırlı kanıtlar seçilir. İş akışı kaynakları `.github` altında etkin dosya olarak yerleştirilmez. Kontrol karakteri ve kimlik bilgisi örüntüsü denetimleri korunur. COFF/PE çıktıları, test çalıştırılabilirleri, özel host/model, ağırlık ve ürün ZIP'i yüklenmez. Önceki 13 COM/WARP vakası değişmeyen kaynak alt kümesinin tarihsel kanıtıdır. Son komut GitHub'a yazmaz; root payload ve uzak blob doğrulamasını ayrıca yürütür.
