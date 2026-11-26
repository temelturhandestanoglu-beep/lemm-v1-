# Lemmylevni 1.03 rc1 adayının kaynak kurtarma kontrolü

Bu kontrol, tam geçmişi korunmuş **1.02** ürün kaynağını
`11e61de0e013d894f4ff7e43965a00a2bd48b2df` commit'inden **1.03 rc1 candidate**
kaynağına, `82267b8a0402b99c930b62a4b70336cfeccb5040` commit'ine ilerletir.

Ürün kaynak commit'i ile kontrol dosyalarını saklayan GitHub commit'i ayrı
kimliklerdir. `source.json` içindeki `finalized: true`, kaynak kimliği ve
kurtarma girdilerinin dondurulduğunu belirtir. Ürünün kabul durumu
`candidate` olarak kalır.

## Sabit kaynak kimlikleri

| Alan | Önceki 1.02 | Hedef 1.03 rc1 |
| --- | --- | --- |
| Commit | `11e61de0e013d894f4ff7e43965a00a2bd48b2df` | `82267b8a0402b99c930b62a4b70336cfeccb5040` |
| Git ağacı | `d8719bb7e3c48ef01113f8f797af9cf32abc675f` | `5efd6ef8bf1f2701c0c9345b718e6df9afd56c4c` |
| İzlenen dosya | 9454 | 9586 |
| Kaynak baytı | 492876044 | 494096593 |
| Ulaşılabilir commit | 270 | 329 |
| Geçmiş | Tam | Tam |
| Kanonik SHA-256 | `35dd9f65d154e47480050dd92c48568d319269ecf173615b107a63b39a2c1231` | `e87797f4686d0fbf6e14250a4d5fc5513bd6fef7aaf45bf3d6ece7303470fdfa` |

Kanonik kimlik, bütün izlenen dosyaların gerçek baytlarını kendi Git blob
kimlikleriyle karşılaştırır. Yol, dosya kipi, dosya SHA-256 envanteri,
toplam bayt, commit ve Git ağacı da doğrulanır. Kurtarma helper'ının
`source_identity` hesabı ile ürün derlemesinin `source_snapshot` hesabı aynı
kanonik SHA-256 sonucunu vermiştir; kanıt `evidence/source-canonical-match.json`.

## Önkoşul ve korunacak önceki zincir

Önceki GitHub kontrol/delivery commit'i
**`17822994283d77b1f425cfe499529dea06c0a57e`**, Git ağacı
**`4ba26509952a8278a91713e698ffed6d36d04207`** olarak sabittir. Bu ağaç,
`c9334a9c33f9140161c22cc6ec2795f03cabb1bb` commit'indeki 1.02 kaynak
checkpoint'ini ve daha sonra eklenen 1.02 teslim kayıtlarını içerir.

Yeni kontrol yolu `development/recovery-v103-20261126` olur. Hedef GitHub dalı
`checkpoint/lemmylevni-1.03-20261126-82267b8` olarak sabittir. Kontrolü
yayımlayan işlem, yukarıdaki **tam parent ağacını** temel almalı ve önceki
yolları değiştirmeden yeni yolu eklemelidir. 1.02 için
`development/recovery-v102-20261126/README.md` içindeki geri yükleme zinciri
korunur. O zincir gerektiğinde 1.0 kontrolü
`2b11a144e4fb93d1cc354600b9c4c936eb713c0e` ve 2.3.8.2 kontrolü
`29ee8821483b6e8553e17c11ecb14e7f021746cd` üzerinden tam geçmişi kurar.

Uygulama öncesinde kaynak deposu temiz, tam geçmişli ve tablodaki **tam 1.02
kimliğiyle** eşleşmiş olmalıdır. `source.json.previous_product` bu zorunlu
kimliği içerir. Yalnız bir kaynak ZIP'i açmak veya sığ Git kopyası almak bu
önkoşulu sağlamaz. Bu delta önceki kaynak ve geçmişin tamamını yeniden taşımaz.

## Deltayı uygulama

Bu dizindeki `apply_delta.py`, `common.py`, `source.json` dosyalarını ve
`parts/` altındaki **81** base64 parçanın tamamını birlikte alın.
Kaynak deposu dışında, henüz bulunmayan bir makbuz yolu verin:

```sh
python3 -B apply_delta.py --repo /absolute/recovered-source \
  --receipt /absolute/new-v103-source-recovery-receipt.json
```

Toplam delta **658609 bayt**; SHA-256 değeri
`327e9cf66d376fc999d62af9f87803f3b4d8bea497641cb01090d7b367f08bef`. Her parça son parça dışında 8192 ham bayt içerir;
base64 dosyaları satır sonu eklenmeden yazılır. `source.json`, her parçanın
kodlu ve çözülmüş bayt sayısını ve iki ayrı SHA-256 değerini sabitler.

Betik önce kaynak kimliğini, dosya kiplerini ve tam geçmiş/commit sayısını
doğrular. Sonra bütün parçaları, bundle'ın toplam kimliğini, tek ilan edilmiş
HEAD'i ve Git önkoşullarını kontrol eder. Hedef commit'i dal işaretçilerini
değiştirmeden detached HEAD olarak açar; kullanıcı dosyalarını zorla üzerine
yazmaz. Git tarafından yok sayılan ve yeni kaynakla çakışan dosyaların
üzerine yazma da kapatılmıştır. Sonunda bütün kaynak kimliğini yeniden hesaplar
ve `git fsck --full --strict --no-reflogs` çalıştırır.

Yanlış taban, kirli kaynak, sığ/eksik geçmiş, bozuk/eksik parça, kaynak içine
yazılan makbuz, mevcut makbuz ve bağlantılı makbuz yolları reddedilir. Yeni
makbuz atomik olarak yayımlanır; eşzamanlı bir yazıcı aynı yolu önce aldıysa
onun dosyası korunur. Doğrulanmış hedefte tekrar çalıştırma da tüm parçaları
yeniden doğrular; tekrar için farklı, yeni bir makbuz yolu gerekir.

## Yerel geri yükleme ve koruma kanıtları

`evidence/base-independent-restore.json`, yalnız 1.02'ye ulaşılabilir
nesneleri içeren tam geçmiş bundle'ından kurulmuş bağımsız tabanı kaydeder.
Bu depoda alternatif/ortak Git nesne deposu kullanılmadı ve hedef 1.03 commit'i
delta uygulanmadan önce bulunmuyordu. Tabana göre yeni hedef nesnelerinin
tamamının bu depoda bulunmadığı ayrıca `git cat-file --batch-check` ile
doğrulandı; nesne sayısı ve kimlik listesinin SHA-256 değeri kanıttadır.

`source-recovery-receipt.json`, gerçek `apply_delta.py` uygulamasının
makbuzudur. `independent-restore-receipt.json`; hedefin önceden bulunmamasını,
delta sonrasındaki tam kaynak kimliğini, değişmeyen önceki dal işaretçisini,
aynı kanonik kimliği ve strict fsck sonucunu kaydeder.
`idempotent-recovery-receipt.json` hedefte tekrar doğrulamaya aittir.

```sh
python3 -B test_recovery_guards.py --report /absolute/new-recovery-guard-report.json
```

`evidence/recovery-guard-tests.json`, gerçek helper'lar üzerinde çalışan
parça bütünlüğü, sürüm/taban/hedef/parent/workflow pinleri, tam geçmiş, makbuz
yolu ve eşzamanlı makbuz yazımı kontrollerinin sonucudur. Bu CPU testlerinin
yanında gerçek Git delta uygulaması ayrıca kaydedilir.

`common.py`, 1.02 kontrolündeki dosyanın bayt düzeyinde aynı kopyasıdır.
İçindeki tarihsel `validate_spec` ve eski build sabitleri çağrılmaz.
1.03 sürüm/pin doğrulaması `apply_delta.py` içindedir. Uygulayıcı standart
Python modüllerini ve Git'i kullanır.

## Derleme ve ürün kabulünün sınırı

Kaynak `packaging/v103/build-product.sh` girişini, **44** çalışma gruplu
`.github/workflows/birim-testleri.yml` dosyasını ve **1.03 / rc1 / candidate**
sürüm kimliğini sabitler. `source.json`, bu girişlerin gerçek dosya hash'lerini
içerir. Kurtarma işlemi derleme veya CPU ürün iş akışını çalıştırmaz.

Bu kayıt kaynak kodu ve tam Git geçmişinin korunmasına ayrılmıştır. Yedi
Windows hedefli bileşenin derlenmesi, paket/kurucu kontrolleri, Windows oyunları,
RX 9070 XT üzerinde fiziksel GPU çalışması ve FPS/frametime ölçümleri kendi
makbuzlarına bağlıdır. Kaynak kurtarmasının başarılı olması bu sonuçların
başarılı olduğu anlamına gelmez; eksik fiziksel sonuçlar burada tamamlanmış
gösterilmez.

GitHub'a gönderilecek dosyalar `upload-manifest.json` içinde tek tek bayt,
SHA-256 ve Git blob kimlikleriyle listelenir. `local/` altındaki geçici tam
taban bundle'ı ve bağımsız depo bu yükleme listesine dahil edilmez. Uzak
kontrolün geri okunması ve o baytlarla yeniden geri yükleme sonraki ayrı
kanıttır; yerel makbuzların üzerine yazılmadan yeni makbuzlar oluşturulmalıdır.
