# Daniel MFG — paketteki yükleyici

`Ekler/NeuralHub_v0.10.0-pre.1.zip`, daha önce sağladığın NeuralHub yükleyicisinin değiştirilmemiş kopyasıdır. İçinde `NeuralHub_v0.10.0-pre.1_setup.exe` bulunur. Modun normal kurulum betiği bu yükleyiciyi çalıştırmaz ve oyun klasörüne kurmaz.

Mevcut Daniel kurulumun çalışıyorsa bu eki tekrar kurman gerekmez. Mod yükseltmesi mevcut Daniel hostunu, modelini, `index.ini` ve kişisel ayarlarını korur.

## Daniel henüz kurulmadıysa

1. Windows'ta ekteki ZIP'i aç ve NeuralHub yükleyicisini çalıştır.
2. NeuralHub'da kullanacağın FG modelini içe aktar. Hostun tek başına bulunması yeterli değildir; model dosyası ve `index.ini` içindeki `[fg]` kaydı birlikte gerekir.
3. Mod, mevcut NeuralHub kurulumunun kayıtlı yollarını ve çekirdeğin yanındaki `DanielMFG/runtime/neuralhub_host.dll` ile `DanielMFG/data/index.ini` konumlarını arar.
4. Özel klasör kullanıyorsan Daniel gelişmiş ayarlarında **RuntimePath** alanına hostun klasörünü, **DataPath** alanına `index.ini` dosyasının klasörünü yaz.
5. Daniel motorunu seç, ayarını kaydet ve oyunu yeniden başlat. Daniel'den başka motora geçişte de yeniden başlatma gerekir.

Ayrı NeuralHub menüsünün açık kalması gerekmez. Oyun içinde seçili sağlayıcı, yüklenmiş model ve çalıştığı gözlenen motor aynı şey değildir; Durum sekmesindeki hata veya bekleme nedenini kontrol et.

## Dosya kimliği

- Arşiv: `NeuralHub_v0.10.0-pre.1.zip`
- Boyut: 46.927.379 bayt
- SHA-256: `0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e`
- Beklenen 0.10 hostu: 15.724.544 bayt; SHA-256 `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`; ABI 1.
- Önceki `v0.9.0-pre3` host uyumluluğu korunur.

Bu ek bir kurulum dosyasıdır. Kullanıcıya ait FG modeli paketlenmez; yükleyicinin eklenmesi, hostun bu ortamda çalıştırıldığı veya oyunda görünür kare ürettiği anlamına gelmez. Kaynak arşivi modun entegrasyon kodunu içerir; vendorun kapalı host/model kaynağı bu arşivde değildir.
