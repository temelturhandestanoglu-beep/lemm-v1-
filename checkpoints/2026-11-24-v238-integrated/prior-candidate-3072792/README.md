# Lemmylevni 2.3.8 kaynak checkpoint'i

Bu artımlı Git bundle, doğrulanmış 2.3.7 Daniel ayar düzeltmesi tabanını
tam 2.3.8 ürün kaynağına taşır. Ürün commit'i ile bu dosyaları saklayan
GitHub checkpoint commit'i ayrı kimliklerdir.

| Kimlik | Değer |
| --- | --- |
| Taban ürün commit'i | `fabf2633a28f2a3a88f929a0bf61e06428fe5a73` |
| 2.3.8 ürün commit'i | `3072792de3f665ee20d0474baef4022a019e1c75` |
| 2.3.8 tree | `737a1215abe67ffdf7b174316b276447721e44a8` |
| İzlenen dosya | 9003 |
| İzlenen dosya baytları | 490947574 |
| Kanonik manifest SHA-256 | `850d78269647b3399c5e6f15df2bcd1a1e8d475c94928c0c17d5c547ee950ad3` |
| Erişilebilir commit | 235 |
| Geçmiş | Tam; shallow değil |
| Delta bundle baytları | 182520 |
| Delta bundle SHA-256 | `b3ae035d637d552b0a810f67834ac508fa77b822e0e2b4e61756a1b9968fdd2b` |

## Geri kurma

Python 3.11 veya üzeri ve Git gerekir. Dosya kiplerini koruyan bir dosya
sisteminde, temiz ve tam geçmişli `fabf263` kaynak tabanıyla:

```bash
python3 -B /checkpoint/restore.py \
  --base-repo /recovery/source-daniel-settings \
  --out /recovery/source-v238 \
  > /recovery/source-v238-receipt.json
```

Hedef yeni ve boş olmalıdır. Araç taban dosyalarını Git blob ve kipleriyle,
her base64 parçayı ve birleşik bundle'ı SHA-256 ile doğrular. Yeni ve bağımsız
nesne deposunu oluşturur, tam hedef kimliğini ve `git fsck --full --strict`
sonucunu kontrol eder. Kaynak tabana yazmaz, ağ kullanmaz; alternates veya
tabana bağlı hard link bırakmaz. Tam geçmiş varsayılandır.

Taban da kayıpsa önce
[sabit 2.3.7 Daniel checkpoint'inin](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/666efc1808d8c1a0f0d197d17c2b869ca2f212dc/checkpoints/2026-11-24-v237-daniel-settings)
README'sindeki tam geçmiş zincirini uygulayın. O zincir 2.3.1 kaynak arşivi,
FPS bundle'ı ve sabit 2.3.7 bundle'ı üzerinden `fabf263` tabanını kurar.
Gerekli kalıcı dosyaların kimlikleri bu manifestte de bulunur.

Önceki checkpoint'in açıkça sınırlı geçmişli tabanı kullanılıyorsa
`--allow-shallow-base` seçeneği yalnız manifestteki sabit `53b9` sınırını
kabul eder. Dosya içeriği ve tree aynı kalır; eski geçmiş tamamlanmaz.
Makbuz bunu `full_history=false` olarak bildirir.

## Kanıtların kapsamı

`README.md`, `restore.py`, `manifest.json` ve bütün `part-*.b64` dosyaları
geri kurma için yeterli artımlı girdilerdir; önceki sabit taban zinciri ayrıca
gerekir. Parçaların uzak kopyaları tekrar indirilip boyut ve SHA-256 ile
karşılaştırılır. Geri kurma makbuzu, tüm izlenen baytlar/kipler, tam geçmiş
ve bağımsız nesne deposu denetimini kaydeder.

Bu kaynak checkpoint'i Windows ürün ZIP'i veya fiziksel GPU çalıştırma
kanıtı değildir. Derleme, CPU/yazılım GPU, kurucu ve teslim makbuzları ayrı
kaydedilir. Fiziksel RX 9070 XT üzerinde ek Fast GPU maliyeti ve gerçek iki
sinir ağı geçişiyle görüntü eşitliği bu ortamda ölçülmedi.
