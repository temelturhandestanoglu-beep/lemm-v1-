# Lemmylevni 2.0 — model seçimi devam kaydı

Bu klasör özel geliştirme kaydıdır. Ürün ZIP'i veya yayımlanmış sürüm değildir. Daniel/NeuralHub hostu ve model ağırlıkları içermez.

## Kaynak kimliği

| Alan | Değer |
|---|---|
| Tam üretim kaynak commit'i | `56dbca1a27116e3be0d56e6f946ab4a856028c3f` |
| Tam üretim kaynak tree'si | `337101eb173a6eff35ba2a1225e66c9a6f66d1ce` |
| Takipli dosya | 8.557 |
| Kanonik kaynak manifesti SHA256 | `98f313c665bdd6f10db211177a687800a07ba846bd84933f273788864bbf2eb5` |
| `source-checkpoint.json` SHA256 | `f04846eafe74273d74115bb2ae81a186604b240f782c099254cc964dee2ed72d` |

Bu kaydı barındıran GitHub commit'i ile yukarıdaki tam üretim commit'i farklıdır. Depodaki `ci/lemmylevni-20-native-20261120` dalı yalnız native test alt kümesini içerir. Tam üretim kaynağı aşağıdaki bağımsız tabandan ve üç kaynak yamasından geri kurulur. `source-checkpoint.json` içindeki `evidence` alanı kaynak dondurma kimliğidir; test başarıları ayrı `VALIDATION.json` dosyasındadır.

## Değişiklik

Kurucu hazırlığı, bileşen makbuzu ve oyun içi seçici, değiştirilmemiş Mochi runtime'ının gerçekten kullanacağı model için aynı gereksinimi arar. Paketin Classic varsayılanı, Classic hazır olduğunda gereksiz Small zorunluluğu yaratmaz. Classic yoksa mevcut Small yedeği korunur. Açık Small/Experimental tercihleri, Original ve etkin INT4 öncelikleri, bozuk model reddi ve kullanıcı INI'leri korunur.

Üç OptiScaler bayrağı için yalnız gerçek `true`/`false` değerlidir; `auto` ve geçersiz değerlerde Config varsayılanları geçerlidir. Network INI'sinin yorum kuralları ile OptiScaler INI'sinin kuralları ayrı tutulur. Seçici, tercih veya model yolunun türü değiştiğinde eski doğrulama sonucunu kaldırır; model payload'larını her karede hash'lemez.

## Eksiksiz geri kurma

Mevcut kaynak arşivi:

- Dosya: `Lemmylevni-2.0.0-Tam-Kaynak.zip`
- Dosya kimliği: `libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117`
- ZIP SHA256: `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab`
- Taban commit: `1005060dda55b2422bcc6be60dca8e52fd9b04e8`
- Taban tree: `9bfbc32d080ad2cbc09c301ff4ec387e88a9eee8`

[Mevcut kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal)

Arşivde bağımsız `source.bundle` ve kaynak baytlarını doğrulayan `restore.py` bulunur. ZIP kimliğini denetleyip yeni bir dizine açın; mevcut bir çalışma ağacının üzerine yazmayın. `restore.py --out YENI_KAYNAK_DIZINI` ile tam tabanı kurduktan sonra bu klasördeki `replay-checkpoint.py` çalıştırılır:

```bash
python3 -B replay-checkpoint.py \
  --repo YENI_KAYNAK_DIZINI \
  --checkpoint source-checkpoint.json \
  --sha256 f04846eafe74273d74115bb2ae81a186604b240f782c099254cc964dee2ed72d \
  --commit 56dbca1a27116e3be0d56e6f946ab4a856028c3f \
  --tree 337101eb173a6eff35ba2a1225e66c9a6f66d1ce \
  --record YENI_GERI_KURMA_RAPORU.json
```

Yamalar sırasıyla `864f540`, `59b2160`, `56dbca1` commit'lerini özgün ham commit nesneleriyle geri kurar. Her adımda tree ve commit kimliği, sonunda Git nesne bütünlüğü, dosya sayısı ve temiz checkout denetlenir. Bu işlem gerçek bir boş başlangıçtan uygulandı; `REPLAY-RESULT.json` kaydı aynı commit/tree ve 8.557 dosyayı doğrular. Testler geri kurma sırasında yeniden yürütülmedi.

## Kanıtın sınırları

`VALIDATION.json`, son kaynak revizyonunda gerçekten çalıştırılan CPU, derleme ve kurulum kontrollerini bağlar. Altındaki raporların kaynak kimlikleri ve SHA256 değerleri ayrıca kayıtlıdır. Model seçimi testlerinde gerçek PowerShell/C++ gövdeleri çalışır; model hash sınırı ve model çıkarma/dönüştürme süreçleri kontrollü test karşılıklarıdır. Gerçek ağırlık üretimi veya fiziksel GPU kabulü değildir.

Önceki 13 native Windows/WARP vakası `59b2160` üretim kaynağı ve GitHub Actions `44783169065` koşusuna aittir. Bu düzeltme sonrasında o testte derlenen dört tam üretim dosyası ile seçilmiş IsHostCaller işlevinin ana dosyasının baytları değişmemiştir. Eski koşu yeni revizyonda yeniden çalışmış gibi gösterilmez; tam ürün başlangıcı veya gerçek vendor host/model yürütümü de değildir.

## Devam sırası

1. En güncel Notion devam kaydını okuyun. Daha yeni bir kaynak revizyonu varsa eski checkpoint'i güncel sonuç diye kullanmayın. Aynı dosyalarda aktif başka bir işlem varken yazmayın.
2. Gerçek OptiScaler/Streamline factory → wrapper → doğal ilk Present → compute-ready → Evaluate zincirindeki dinamik kanıt açığını kapatın. Mevcut Bind/Present sınır testini tekrar etmek bu açığı kapatmaz. Kesin NeuralHub v0.10.0-pre.1 hostunun S11 statik incelemesi zaten yapıldı.
3. Mochi için gerçek pinli Classic veya desteklenen kaynak DLL elde edildiğinde gerçek extractor/converter ve çıktı kimliğini sınayın. Sentinelleri gerçek model doğrulaması diye saymayın.
4. Hedef Windows/GPU/oyun oturumunda gerçek motor kimliği, üretilmiş kare, kuyruk/fence, görünür çıktı, kalite ve performansı doğrulayın. Erişilemeyen girdiyi veya yürütme ortamını açık bir eksik olarak kaydedin.
5. RE Engine `_storage_` gibi DLL ve oyun verilerinin ayrıldığı yerleşim, bu düzeltmede genişletilmedi. Genel özellik kabulünde bu sınırı ayrıca değerlendirin. Aynı adlı model dosyasının içeriği değiştirildiğinde menüdeki manuel yeniden doğrulama yolu kullanılmaya devam eder.

İki günlük süre kabul koşullarını kaldırmaz. Gerçek model/oyun/GPU doğrulamaları tamamlanmadan yeni ürün ZIP'i veya GitHub sürümü paylaşılmaz. Kullanıcının özel Daniel host/model kurulumu değiştirilmez.

[Devam rehberi](https://app.notion.com/p/414ce7dda3a8816eb98df8986c870941) · [Çalışma günlüğü](https://app.notion.com/p/41ace7dda3a8817db1c7d5dc3291645d)
