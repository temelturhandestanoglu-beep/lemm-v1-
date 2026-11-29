# Daniel kurulum metaverisi düzeltmesi — kaynak checkpoint'i

Kaynak commit'i: `377a3c08527be9a83a327aab25e37ff74adbcfd9`. Kaynak ağacı: `376458873c67f0be7004335eaf927393aca5dfd0`.
Önkoşul commit: `d5368aa0348ffbf58882fddabf343a7df85720dd`. Dört değişiklik yalnız `packaging/daniel_carrier/` altındadır.

Bu kayıt küçük onarım ZIP'ini üreten kodu ve testleri saklar. Ürün ikilileri yeniden
derlenmez. Paket içindeki tarihsel Native kimliği `d5368aa0348ffbf58882fddabf343a7df85720dd` olarak kalır.
Fiziksel oyun başarısı veya 5060 DX9 olayının çözüldüğü iddia edilmez.

## Kurtarma

Önce aynı deponun `development/mochi-1.1/daniel-carrier-fix/` dizinindeki
`GITHUB-RESTORE.md` ve `RESTORE.md` adımlarını izleyerek önkoşul kaynak commit'ini
kurun. Önceki GitHub checkpoint commit'i
`258af33fa41b179234bd6ca4fe3d3d10701a3c59` API üzerinden doğrulanmıştır.

`source-daniel-installer.bundle.b64` dosyasını Base64 olarak çözerek
`source-daniel-installer.bundle` oluşturun. SHA256 ve boyutu `CHECKPOINT.json`
içindeki `bundle` kimliğiyle karşılaştırın. Ardından önkoşulu içeren kaynak
deposunda aşağıdaki komutları çalıştırın; `CHECKPOINT_DIR` mutlak dosya yoludur:

```sh
git bundle verify CHECKPOINT_DIR/source-daniel-installer.bundle
git fetch CHECKPOINT_DIR/source-daniel-installer.bundle HEAD:refs/heads/recovered-installer-fix
git rev-parse recovered-installer-fix recovered-installer-fix^{tree}
```

Commit ve ağaç yukarıdaki değerlerle eşleşmelidir. `source-changes.patch`, aynı
önkoşuldan yeni ağaca giden tam blob kimlikli inceleme/kurtarma farkıdır; kendi
başına özgün commit nesnesini taşımaz. Dosya SHA256 değerleri `CHECKPOINT.json`
içindedir. `SHA256SUMS`, yayımlanan metin kayıtlarını ayrıca bağlar.

GitHub'daki checkpoint commit'i ürün kaynak commit'inden ayrıdır. Gerçek kurucu
işlem sonuçları ayrı kaydedilir; bu kaynak checkpoint'i onların yerine geçmez.
