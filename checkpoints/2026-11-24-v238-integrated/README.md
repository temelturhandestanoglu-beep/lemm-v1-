# Lemmylevni 2.3.8 kaynak checkpoint'i

Bu artımlı Git bundle, doğrulanmış 2.3.7 Daniel ayar düzeltmesi tabanını
tam 2.3.8 ürün kaynağına taşır. Ürün commit'i ile bu dosyaları saklayan
GitHub checkpoint commit'i ayrı kimliklerdir.

| Kimlik | Değer |
| --- | --- |
| Taban ürün commit'i | `fabf2633a28f2a3a88f929a0bf61e06428fe5a73` |
| 2.3.8 ürün commit'i | `db4365a4acaaeae8f4da425e7565c6e4b5c79420` |
| 2.3.8 tree | `77105c037b1635d4f6e1ef963a0e5aceb314b754` |
| İzlenen dosya | 9015 |
| İzlenen dosya baytları | 491025760 |
| Kanonik manifest SHA-256 | `ef3273b587d2314af21d0119411055e45477979df43282bf8d7573bc3e5d8081` |
| Erişilebilir commit | 236 |
| Geçmiş | Tam; shallow değil |
| Delta bundle baytları | 216669 |
| Delta bundle SHA-256 | `16e4a852a7274f98c664f94d1e34ab17796c2e91cb9b4de397fb502a81a1569c` |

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
