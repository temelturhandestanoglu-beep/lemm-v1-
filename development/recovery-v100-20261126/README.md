# Lemmylevni 1.0 özel kaynak kurtarma kaydı

26 Kasım 2026 kullanıcı kararıyla sürüm çizgisi 1.0 olarak yeniden başlar.
Bu kaynak, 2.3.8.2 üzerine geliştirilmiş F5/Daniel düzeltmelerini korur;
eski tarihsel 1.0 kaynağına dönmez. 2.3.8.3 yalnız yayımlanmamış aday adıdır.

`source.json` ürün commit'ini, Git ağacını, kanonik kaynak envanterini,
önceki doğrulanmış ürünü ve parçalı Git bundle'ın byte/hash kimliklerini
birlikte tanımlar. Ürün commit'i, bu dosyaları saklayan GitHub kontrol
commit'inden farklıdır. Bu kayıt bir oyun/GPU başarı beyanı değildir.

## Tam kaynak zinciri

Önce 2.3.8.2 kurtarma kontrolünü
`29ee8821483b6e8553e17c11ecb14e7f021746cd` commit'inden kullanarak ürün
`0971c53f3e23ab6bd5cbc286b2601902d38264e5` ve tam geçmişini geri kurun.
Önceki kontrolün `development/recovery-v2382/source.json` ve kendi
kurtarma adımları bu tabanı sabitler. Ardından bu dizinde:

```sh
python3 -B apply_delta.py --repo /absolute/recovered-source \
  --receipt /absolute/new-source-recovery-receipt.json
```

Araç yalnız temiz, tam kimliği eşleşen önceki üründen ilerler. Her
base64 parçasının kodlu ve çözülmüş byte/SHA-256 değerini, toplam bundle'ı,
ilan edilen commit'i, önkoşulları ve Git ağacını doğrular. Yeni ürünü
detached HEAD olarak açar ve bütün izlenen dosyaları tekrar doğrular.
Önceki dalın işaretçisi değişmez. Aynı hedef ürün zaten doğrulanmışsa
kimliği tekrar kontrol eder. Başka kaynak, kirli ağaç veya değiştirilmiş
parça reddedilir. Çıktı makbuzu kaynak ağacının dışında olmalıdır.

`common.py`, önceki kontrolün değiştirilmemiş genel Git, hash ve kaynak
kimliği yardımcılarını taşır. Eski sürüme özel `validate_spec` yordamı bu
araç tarafından çağrılmaz; yeni sürüm `apply_delta.py` tarafından denetlenir.

## Derleme ve kurulum kanıtı

Ürünün kendi `packaging/v100/build-product.sh` ve `package-product.sh`
tarifleri temiz kaynak, doğru sürüm, yedi Windows hedefli bileşen, güncel
CPU iş akışı ve tam kurucu matrisini bağlar. `run_local.py`, önceki
kontrolün genel `Runner`/`validate_build` yordamlarını yeni kaynak
spec'iyle kullanır. `--controls` önceki kontrol dizinini, `--spec` bu
kayda ait `source.json` dosyasını alır. Dondurulmuş eski ürün spec'i yeni
ürün gibi kullanılmaz. Yeni çıktılar için yeni boş dizinler gereklidir.

Kullanılmış gerçek `build-spec.json`, `build-status.json`,
`build-acceptance.json`, `source-recovery-receipt.json` ve teslim
makbuzları varsa kendi ölçüm kapsamlarını belirtir. Kaynak kurtarma,
çapraz derleme, CPU/yazılımsal Vulkan ve PowerShell kurucu çalıştırması
ayrı kanıtlardır. Fiziksel RX 9070 XT, Windows oyunu, gerçek Daniel
çıktısı ve FPS bu kaydın otomatik doğrulamasına dahil değildir.
