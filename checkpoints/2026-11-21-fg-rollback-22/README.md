# Lemmylevni 2.2 XeFG geri dönüş kaydı

Nihai kaynak `87b0117996af4d554af94d0f34100e7b149f07fc`, Git ağacı `0af5dbe7974e2de4829b6801996bbb666042caa4`. Tam CPU sonucu 19/19 iş akışı adımı geçti; CPU iş akışı süresi 340,370 saniye. Bu sayı ayrı test vakalarının değil, adımların sayısıdır. Kaynak manifesti koşu öncesinde ve sonrasında aynı. Temiz x64 çekirdek PE sonucu 279/279 derleme birimi temizden derlendi; 180,713 saniye. 35.872.768 bayt AMD64 PE32+ DLL. SHA-256: `60416390435779dd324153e16b63bacca385c745a08e4b9d656cb38791b10449`. Ürün çalıştırılmadı ve bu DLL dağıtılmadı. Bağımsız incelemede 87b0117 için bütün önemli bulgular kapandı. Koşullu kabulün CPU ve temiz çekirdek kapıları da aynı değişmemiş kaynakta geçti. Ayrıntılı kayıt [Lemmylevni-2.2-FG-Geri-Donus-Kanitlari.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-63e04f64f318819182d2ac25a6884bac_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal).

Bu çalışma, XeFG geçişinde kuyruk ve proxy sahipliğini, belirsiz SDK kapanışından sonra fabrika ve kaynak kabulünü ve geri alınan sağlayıcının etkinlik durumunu kapsar. Windows 11, fiziksel RX 9070 XT, gerçek oyun ve özel Daniel kabulü ayrı aşamalardır. Sızıntı taraması kapalıdır. Geçmiş W1 ve R12 koşuları kendi kaynakları için geçerlidir.

## Kaynağı yerelde yeniden kurma

Taban arşivini, `source-delta.bundle` dosyasını ve `source.patch` yamasını aynı dizine koy. Taban arşivi `Lemmylevni-2.2.0-candidate.1-Tam-Kaynak.zip` için SHA-256 `22bb2129e9c6ea81a56df1cf93b0cd6087d8bc9ac4088a2d00b03c1f67098fa7`. Yeni bundle için SHA-256 `90c9e366f14051c21338ccaefa85838b2b9574d50c54eb61fd5388a4b639df82`, yama için `679d32647ea50c2fb1e743b8d74d3ac4fa7a9b35b2f124c1f9d532cbf1067dfe`. [Taban kaynak ZIP'i](https://chatgpt.com/library?file_id=libfile_fde3_f-c56b1744ee8081919948dbe921eeb766_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal)

```bash
set -e
artifact_dir="$PWD"
restore_dir=$(mktemp -d)
restore_repo="$restore_dir/restore.git"
base=6746634143d6690866a6d5a352a854d1686fe65a
target=87b0117996af4d554af94d0f34100e7b149f07fc
tree=0af5dbe7974e2de4829b6801996bbb666042caa4

sha256sum -c <<'SHA256'
22bb2129e9c6ea81a56df1cf93b0cd6087d8bc9ac4088a2d00b03c1f67098fa7  Lemmylevni-2.2.0-candidate.1-Tam-Kaynak.zip
90c9e366f14051c21338ccaefa85838b2b9574d50c54eb61fd5388a4b639df82  source-delta.bundle
679d32647ea50c2fb1e743b8d74d3ac4fa7a9b35b2f124c1f9d532cbf1067dfe  source.patch
SHA256
unzip -p Lemmylevni-2.2.0-candidate.1-Tam-Kaynak.zip \
  Lemmylevni-2.2.0-candidate.1-Kaynak/history/source.bundle > "$restore_dir/base.bundle"
git clone --bare "$restore_dir/base.bundle" "$restore_repo"
test "$(git -C "$restore_repo" rev-parse "$base^{tree}")" = 11318b38a2c140f19cbde7fa7dc3504decd0be07
if git -C "$restore_repo" cat-file -e "$target^{commit}" 2>/dev/null; then
  exit 1
fi
git -C "$restore_repo" bundle verify "$artifact_dir/source-delta.bundle"
git -C "$restore_repo" fetch "$artifact_dir/source-delta.bundle" \
  refs/heads/stabilization/22-fg-rollback:refs/heads/restored-fg-rollback
test "$(git -C "$restore_repo" rev-parse refs/heads/restored-fg-rollback)" = "$target"
test "$(git -C "$restore_repo" rev-parse "$target^{tree}")" = "$tree"
git -C "$restore_repo" fsck --full --strict

export GIT_INDEX_FILE="$restore_dir/patch.index"
git -C "$restore_repo" read-tree "$base"
git -C "$restore_repo" apply --cached "$artifact_dir/source.patch"
test "$(git -C "$restore_repo" write-tree)" = "$tree"
unset GIT_INDEX_FILE
```

Son üç Git adımı aynı ağacı Git bundle dışında bağımsız olarak yamadan üretir. Kaynakları okumak için `git -C "$restore_repo" worktree add --detach "$restore_dir/source" "$target"` çalıştırılabilir. Bu dizin yalnız kaynak ve kanıt kontrol noktasıdır; kaynak commit kimliği, dıştaki GitHub kontrol noktası commit kimliğinden ayrıdır. Ürün ZIP'i, DLL dağıtımı, etiket veya release üretilmedi. `SOURCE.json` kaynak eşlemesini, `RESULTS.json` doğrulama ve kanıt bağlantılarını, `SHA256SUMS.txt` bu dizinin dosya özetlerini içerir. `REVIEW.md` son bağımsız kabul kaydıdır. Beş baseline fixture ZIP'i ilk başarısızlıkları yeniden üretmek için korunmuştur; başarısız kaynaklar nihai kabul değildir.


Ham kanıt ZIP SHA-256: `ef876910d2beb7ccbc50c4a498c749d5a93616d1e38de6472ea5b7860d7cf93c`. Arşivdeki `README.md` kabul edilen ve geçersiz kalan ara kaynakları ayırır. `DECISIONS.md` kronolojik karar kaydıdır; eski “pending” satırları o andaki durumu gösterir. Nihai sonuç `RESULTS.json` ve `REVIEW.md` içindedir.
