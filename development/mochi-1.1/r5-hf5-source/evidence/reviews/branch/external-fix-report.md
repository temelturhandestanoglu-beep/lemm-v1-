# Harici yayın koruması — düzeltme raporu

**Durum** DONE. Bağımsız dal incelemesinin harici Important 1 bulgusu için odaklı tekrar inceleme hazır.

Değişen tek teslimat yardımcısı `notes/prepare-publication.py`. Dondurulmuş kaynak `59b6e3fafdfe567ba7519316fe1c5b5722b4ba91`, ağaç `0941c0d7971c916f56a59fdc5ffb1b3a1993839c`, taban `06222f809475575e7edabd990bdbf56f089eaabc`. Kaynak reposuna, indekse, kontrol sahibinin son inceleme dosyasına veya gerçek kaynak kontrol noktasına yazılmadı. Gerçek yayın yapılmadı.

## Uygulama

Yardımcı, `checkpoint.json` ve başarılı `verification.json` makbuzlarını okur. Teslimat manifestinin tabanı, head ve ağacı; doğrulama makbuzunun yeniden oluşturulan commit/ağaç kimlikleri, sıralı doğrulama sonucu ve commit sayısı eşleşmelidir. Her adımın sırası, adı, önceki parent kimliği, ham commit SHA-256 ve Git nesne kimliği, commit başlığındaki tek ağaç ve tek parent alanı denetlenir. Zincir manifestteki son commite ve ağaca ulaşmalıdır. Toplu yamanın boyutu ve SHA-256 değeri ile her adım yamasının SHA-256 değeri kontrol edilir.

Her yamanın baytları aynı parent/revision nesnelerinden salt okunur Git diff ile de karşılaştırılır. Bu denetim yama ve kayıtlı SHA-256 birlikte değiştirilse bile uyumsuzluğu yakalar. Komut salt okunur nesne karşılaştırması yapar, isteğe bağlı Git kilitlerini, harici diff ve textconv çalıştırmayı kapatır. Doğrulanan makbuz ve kontrol noktası baytları plan hash’leri hesaplanana kadar bellekte tutulur. Kaynak kontrol noktası klasöründeki rastgele dosyalar özel yayın içeriğine eklenmez. Yeniden üretim listesine yardımcının kendisi eklendi. Tek çekirdek DLL üyesi, mevcut özel depo, dal adlandırması, yayın parent/temel ağacı ve hedef dizin korundu.

## Deney

Test, giriş noktası olarak önce önceki sonra güncel gerçek yardımcıyı çalıştırdı. Yalnız sabit çalışma kökü her senaryonun ayrı geçici dizinine yönlendirildi. Geçerli kontrolde gerçek HF5 kontrol noktasının kopyası kullanıldı. Üç sıralı commit, toplu yama, üç adım yaması, üç ham commit ve iki makbuz içerir. Yabancı kontrol gerçek mühürlü HF4 klasörünün kopyasıdır. Nihai derleme henüz bu testin girdisi olmadığından, teslimat ve 48 adımlı CPU makbuzları bağlama deneyi için izole fikstürde oluşturuldu. Diğer kanıt dosyaları açıkça fixture olarak işaretlendi. Sonuçlar ikili derleme, oyun kabulü veya gerçek özel dalın yayın kanıtı değildir.

```sh
cd /workspace/library-files/lemmylevni-r5-hf5-20261129
python3 -B build/publication-guard/test-checkpoint.py reviews/branch/external-before/prepare-publication.py build/publication-guard/red.json > build/publication-guard/red.log
python3 -B build/publication-guard/test-checkpoint.py notes/prepare-publication.py build/publication-guard/green.json > build/publication-guard/green.log
```

İlk test komutu beklenen **1** ile çıktı. Eski yardımcı 17 geçersiz kontrolün tamamında çıkış 0 verdi ve plan oluşturdu. Geçerli kontrolde de plan oluştu ama yardımcının kendisi arşivlenmemişti. Düzeltme sonrası komut **0** ile çıktı, **18/18** beklenti geçti. Tek geçerli planda dokuz gerçek kontrol noktası girdisinin tüm SHA-256 değerleri, yardımcının SHA-256 değeri ve özel dal/dizin kapsamı doğrulandı. İzole planda 26 dosya vardı. Geçersiz 17 girdinin her biri çıkış 1 verdi ve hiçbiri plan yazmadı.

| Kontrol | Eski çıkış / plan | Yeni çıkış / plan | Yeni son satır |
|---|---|---|---|
| `valid` | 0 / var | 0 / var | Geçerli, yardımcı arşivlendi |
| `empty` | 0 / var | 1 / yok | AssertionError: missing or indirect checkpoint file: checkpoint.json |
| `foreign-hf4` | 0 / var | 1 / yok | AssertionError: checkpoint differs from delivery base, head or tree |
| `missing-record` | 0 / var | 1 / yok | AssertionError: missing or indirect checkpoint file: checkpoint.json |
| `missing-verification` | 0 / var | 1 / yok | AssertionError: missing or indirect checkpoint file: verification.json |
| `verification-failed` | 0 / var | 1 / yok | AssertionError: checkpoint reconstruction did not pass |
| `verification-foreign-tree` | 0 / var | 1 / yok | AssertionError: reconstruction receipt differs from delivery |
| `verification-count` | 0 / var | 1 / yok | AssertionError: reconstructed commit count differs from chain |
| `missing-combined` | 0 / var | 1 / yok | AssertionError: missing or indirect checkpoint file: r5-hf4-to-r5-hf5.patch |
| `missing-step` | 0 / var | 1 / yok | AssertionError: missing or indirect checkpoint file: step-00-06222f8-to-c27204e.patch |
| `missing-raw` | 0 / var | 1 / yok | AssertionError: missing or indirect checkpoint file: c27204e480e72d4b8caf2f8210e4312306f1fb45.commit |
| `changed-combined` | 0 / var | 1 / yok | AssertionError: patch digest mismatch: r5-hf4-to-r5-hf5.patch |
| `changed-step` | 0 / var | 1 / yok | AssertionError: patch digest mismatch: step-00-06222f8-to-c27204e.patch |
| `rehashed-step` | 0 / var | 1 / yok | AssertionError: patch differs from verified Git revisions: step-00-06222f8-to-c27204e.patch |
| `rehashed-raw` | 0 / var | 1 / yok | AssertionError: raw Git commit identity mismatch: c27204e480e72d4b8caf2f8210e4312306f1fb45 |
| `out-of-order-chain` | 0 / var | 1 / yok | AssertionError: broken parent chain at step 0 |
| `wrong-base` | 0 / var | 1 / yok | AssertionError: checkpoint differs from delivery base, head or tree |
| `false-intermediate-tree` | 0 / var | 1 / yok | AssertionError: raw commit tree mismatch: c27204e480e72d4b8caf2f8210e4312306f1fb45 |

## Kanıt kimlikleri

| Dosya | SHA-256 |
|---|---|
| `reviews/branch/external-before/prepare-publication.py` | `2b4612b743195ba7aab450982e5a155f9735f9a16d67561cc27779cc72ac4fd7` |
| `notes/prepare-publication.py` | `fcfc4c4a67eeaa937100dc98fdebc47c516829c972caf8dc2e6dd3a31211c4a7` |
| `build/publication-guard/test-checkpoint.py` | `b9fc17827020874648219f3e6b115ec7e95bf3c1144f368f8b794e3f4068385e` |
| `build/publication-guard/red.log` | `b320f5ee5e023f19960f7135c2fba7587d782f12da4bc510805a8ccb28d6ef34` |
| `build/publication-guard/red.json` | `b933f8aa68db683ccb777dcd8cd121e79960b38979525fc8febb455d44298eda` |
| `build/publication-guard/green.log` | `49f76bda4ddba400e40426afd1d1d496b525284953a0ba9d9aa01da3c18ce1a7` |
| `build/publication-guard/green.json` | `44b0ccca0dfa39213f482cdcf6aaa1beb08f808ff2b50de1652074d1dea60c1a` |
