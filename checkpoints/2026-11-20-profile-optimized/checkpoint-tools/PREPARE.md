# Profil Optimized tercihi için devam kaydı hazırlama

Yeni kaynak dondurulduktan, bağımsız inceleme tamamlandıktan ve `profile-optimized-validation/VALIDATION.json` oluşturulduktan sonra çalıştırın. Kaynak, `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c` revizyonunun devamıdır. Aşağıdaki yollar çalışma alanının köküne göre verilmiştir.

## Tam kapılar

`profile-optimized-validation/SOURCE-IDENTITY.json` temiz yeni commit, tree, takipli dosya sayısı ve kanonik kaynak manifestini önceden tanımlamalıdır. Ardından:

```bash
source build-tools/bootstrap-scripts/activate-pinned.sh
python3 -B profile-optimized-validation/delivery-tools/run-new-source-gates.py --revision TAM_YENI_COMMIT
python3 -B profile-optimized-validation/delivery-tools/record-validation.py --revision TAM_YENI_COMMIT
```

Driver ve collector mevcut çıktıyı ezmez. Dokuz kapı; 11 CPU adımı, altı temiz PE derlemesi, iç paket ve gerçek PowerShell kurucu matrisini kapsar. Collector eski profil RED sonucunun kaynak özetlerini yalnız eski `7cabb2f` Git nesnelerine bağlar. Yeni aynı probun GREEN sonucu, güncel üretim dosyaları, tam CPU testleri ve bağımsız inceleme ayrı doğrulanır. Kapatma yalnız sınanan profil tercihi hatası içindir.

## Beş adımlı kaynak kurtarma ve yükleme girdisi

```bash
set -euo pipefail
checkpoint_dir=continuation20/profile-checkpoint
recovery_tools=continuation20/checkpoint-recovery
source_repo=lemmylevni-profile-optimized
revision="$(git -C "$source_repo" rev-parse HEAD)"
tree="$(git -C "$source_repo" rev-parse 'HEAD^{tree}')"
python3 -B "$recovery_tools/create-checkpoint.py" \
  --repo "$source_repo" --revision "$revision" \
  --evidence profile-optimized-validation/SOURCE-IDENTITY.json \
  --out "$checkpoint_dir/source-checkpoint.json"

base_zip=library-v20-readback/Lemmylevni-2.0.0-Tam-Kaynak.zip
printf '%s  %s\n' 31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab "$base_zip" | sha256sum -c -
replay_root="$(mktemp -d "$PWD/$checkpoint_dir/replay-XXXXXXXX")"
unzip -q "$base_zip" -d "$replay_root"
python3 -B "$replay_root/Lemmylevni-2.0.0-Kaynak/restore.py" --out "$replay_root/repo"
read -r checkpoint_sha _ < <(sha256sum "$checkpoint_dir/source-checkpoint.json")
python3 -B "$recovery_tools/replay-checkpoint.py" \
  --repo "$replay_root/repo" --checkpoint "$checkpoint_dir/source-checkpoint.json" \
  --sha256 "$checkpoint_sha" --commit "$revision" --tree "$tree" \
  --record "$checkpoint_dir/REPLAY-RESULT.json"

python3 -B "$checkpoint_dir/build-upload.py" --revision "$revision"
```

Yeni kontrol, önceki `continuation20/optimized-checkpoint/source-checkpoint.json` içindeki dört adımın aynen korunduğunu ve beşinci adımın ebeveyninin `7cabb2f` olduğunu doğrular. Kurtarma betikleri `checkpoint-recovery/` altındadır; önceki checkpoint diziniyle karıştırılmamalıdır.

Son komut `upload/UPLOAD-PAYLOAD.json`, `upload/UPLOAD-META.json` ve `upload/UPLOAD-MANIFEST.json` dosyalarını üretir. Her giriş `checkpoints/2026-11-20-profile-optimized/` altında bir UTF-8 blob olur. Hedef özel depo `temelturhandestanoglu-beep/lemm-v1-`, hosting ebeveyni `1d9b227c7b579f9a74e404b23b7e47baac17bb8a`, taban tree `50f71e49df15908f1171a70f9abb432be53af9ba`.

Kaynak kimliği, geri kurulan takipli dosyalar, 11 CPU adımı, 79 kurucu fonksiyon vakası, altı derleme, 34 kurucu kaydı ve 82 gerçek PowerShell günlüğü eşleşmeden yükleme girdisi oluşturulmaz. Dört uygulanamaz kayıt, 30 uygulanabilir geçişten ayrı tutulur. Önceki 13 native/WARP vakası tekrar çalıştırılmış sayılmaz; yalnız değişmeyen beş üretim dosyasıyla bağlı tarihsel kanıttır.

Kayda eski profil RED dosyaları, aynı probun güncel GREEN raporu ve günlükleri, bağımsız inceleme, uygulama dosya özetleri ve güncel host testleri eklenir. Varsa reset karşılaştırmasının kaynak ve günlükleri de korunur. İkili dosya, model ağırlığı, özel host veya yeni ürün ZIP'i eklenmez. Betik yalnız yerel yükleme girdisi üretir; GitHub'a yazmak ayrı adımdır.
