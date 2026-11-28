# R5 → R5 HF1 kaynak kurtarma kaydı

Bu küçük kayıt, donmuş R5 kaynak commit’ine tam HF1 farkını uygular. DLL, model paketi veya tam kaynak kopyası içermez.

- R5 temel commit: `7cb87d4125354a22355b99505aa9195dd85d0245`
- R5 temel tree: `d9fa033134677bf0be58c463146d942a7e40e68d`
- HF1 commit: `000512c3ee8a0e8dc6db5a396562ace22b37136d`
- HF1 tree: `592eb14568cc9bfbb13b64ca4a3129f449c3bd68`
- Değişen yol: 7

## Dosyalar

- `r5-to-r5-hf1.patch`: doğrudan `git diff --binary --full-index` çıktısı; düzenlenmemiştir.
- `000512c3ee8a0e8dc6db5a396562ace22b37136d.commit`: `git cat-file commit` çıktısının birebir UTF-8 baytları. Satır sonlarını veya son newline’ı değiştirmeyin.
- `checkpoint.json`: eski/yeni blob kimlikleri, SHA-256 değerleri, byte sayıları ve temel kurtarma kaydı.
- `verification.json`: ayrı geçici index ve object diziniyle tree/commit tekrar üretme kanıtı.

## Kurtarma

Önce özel `temelturhandestanoglu-beep/lemm-v1-` deposundaki `dbaacae77839d14b68e6e13060543ba7ca77bfe8` commit’inin `development/mochi-1.1/r5-stability-source` kaydıyla R5 Git nesnelerini bağımsız bir kurtarma deposuna yükleyin. Aşağıdaki işlemleri yalnız o bağımsız depoda çalıştırın; mevcut çalışma ağacına uygulamayın. Dosyalar için gerçek mutlak checkpoint yolunu kullanın.

```sh
git cat-file -e 7cb87d4125354a22355b99505aa9195dd85d0245^{commit}
git checkout --detach 7cb87d4125354a22355b99505aa9195dd85d0245
git apply --index --binary /ABSOLUTE/CHECKPOINT/r5-to-r5-hf1.patch
git write-tree
# Beklenen: 592eb14568cc9bfbb13b64ca4a3129f449c3bd68
git hash-object -t commit -w /ABSOLUTE/CHECKPOINT/000512c3ee8a0e8dc6db5a396562ace22b37136d.commit
# Beklenen: 000512c3ee8a0e8dc6db5a396562ace22b37136d
git checkout --detach 000512c3ee8a0e8dc6db5a396562ace22b37136d
```

Git nesnelerini yazmadan önce dosya SHA-256 değerlerini `checkpoint.json` ile doğrulayın. Yeniden üretilen tree veya commit beklenen değerden farklıysa durun.

## Doğrulama kapsamı

Delta, gerçek kaynak index’i kullanılmadan `read-tree → apply --cached → write-tree` ile yeniden üretildi; tree HF1 ile birebir eşleşti. Ham commit’in `hash-object -t commit` sonucu HF1 kimliğiyle eşleşti. Gerçek index hash’i, HEAD ve incelenen değişmiş çalışma dosyaları işlem öncesi/sonrası aynı kaldı. Git nesne yazıları kaynak deposu yerine geçici dış dizine yönlendirildi. Derleme, oyun testi veya GitHub yazımı yapılmadı.
