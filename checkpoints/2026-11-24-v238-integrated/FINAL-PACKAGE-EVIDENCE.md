# 2.3.8 final paket ve kanıt kaydı

Ürün kaynağı `db4365a4acaaeae8f4da425e7565c6e4b5c79420`; bu checkpoint'in kaynak geri kurma zinciri aynı dizindeki
`README.md`, `manifest.json`, `restore.py` ve kaynak parçalarında bulunur.
Bu belge, tamamlanmış son paket kabulünü önceki ara adaydan ayırır.

## Son ürün

- ZIP: `Lemmylevni-2.3.8-NR-Dahil.zip`
- Boyut: 517519297 bayt
- SHA-256: `da5cd70e1fb049e04da53197907b759ca3a44232ebc45d9bb4d2ed8e86a1c4b2`
- 1.957 dosya; açılmış toplam 859.579.204 bayt
- Paket envanteri: `0e6544c84d06330818b2df3e53725d70d315973e58ff52f3bf0e8b9f296a92f1`
- Makine tarafından okunabilen kayıt: `delivery-receipt.json`
- Bağımsız inceleme: `final-archive-review.json` ve `.md`

Daniel NR ve MFG tek `KUR.bat` akışındadır. Kullanıcının sağladığı doğrulanmış
NeuralHub pre.1 kurucusu orijinal baytlarıyla özel dağıtım paketinde bulunur.
Vendor ikilileri bu kaynak/kanıt checkpoint'ine yeniden yüklenmemiştir.

## Kabul kapsamı

| Grup | Son kaynak/paket sonucu |
| --- | --- |
| Windows hedefli derleme | 7/7 bileşen; çapraz derleme |
| CPU iş akışı | 39/39 grup |
| Genel kurucu matrisi | 34 kayıt: 30 uygulanabilir, 4 aynı bayt nedeniyle uygulanamaz; 82 PowerShell komutu, 22 beklenen ret |
| Daniel yaşam döngüsü | x64 9, x86 5 komut; her mimaride 4 ek ayar/yeniden deneme aşaması |
| Son paket bütünleşik KUR | 12 komut; 47 dış doğrulama ve 36 odaklı iç kontrol; 2 beklenen yazım sonrası hata/kurtarma |
| ACO | 28/28 kontrollü vaka, son paket varlıklarıyla |
| Kaynak geri kurma | 9.015 dosya ve kip, 491.025.760 bayt, 236 commit tam geçmiş, bağımsız nesne deposu |

Gerçek dosya ve PowerShell işlemleri Linux'ta çalıştırıldı. Windows registry,
vendor setup ve host süreç sınırları kontrollü fixture ile sınandı.
Fiziksel GPU, oyun, monitöre ulaşan kareler ve gerçek gecikme ölçülmedi.
48.384 kombinasyon kaydı yapılandırma sınıflandırmasıdır; canlı oyun sayısı değildir.
Önceki shader/stres/latency kanıtları `prior-candidate-3072792/` içinde özgün
kimlikleriyle korunur. `review/source-binding.json` bunların son kaynakla bağını
açıklar. Bunlar yeni pakette yeniden çalıştırılmış gibi gösterilmez.

## Kanıt arşivini geri kurma

`final-evidence/` altındaki üç base64 parça, indeks ve içerik manifesti 266 metin
kaydını kayıpsız saklar. `final-evidence/restore-evidence.py --out YENI_DOSYA.tar.gz`
her parçayı, birleşik SHA-256'yı ve arşiv üyelerinin içeriklerini doğrular;
var olan dosyanın üzerine yazmaz ve ağ kullanmaz. Sonuç 194867 bayt,
SHA-256 `2caaf595f781e31f1d6421b8a8e049e9fcd2b8b0985108c813507cf01e3ecc8c`.

Bu kayıt özel checkpoint dalındadır. Varsayılan geliştirme dalı değiştirilmedi.
Ham özel oyun günlükleri bu yeni kanıt arşivine eklenmedi.
