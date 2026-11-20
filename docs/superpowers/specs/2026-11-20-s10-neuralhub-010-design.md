# S10 — NeuralHub v0.10.0-pre.1 uyumluluğu

## Amaç ve yetkilendirilmiş kapsam

Mustafa S9'dan devam edilmesini ve yüklediği yeni Daniel/NeuralHub sürümünün mevcut Lemmylevni DLSS MFG yoluna alınmasını istedi. Önceki onaylı tasarım yalnız Daniel DLSS MFG kullanır; Mochizuki NR, XeMFG ve ANR korunur. Bu kayıt, yeni bir grafik motoru tasarlamadan mevcut bootstrap sözleşmesini dar kapsamda günceller. Kullanıcının önceki devam/uygulama talebi geçerlidir.

Taban: cbc97eafd9a1f0536f1c5bd95ae5b29fa5274873; tree 9692b2de06c0a4b8d6891d141e6c6612519935bc. Yeni dal: stabilization/s10-neuralhub-010. S1–S9 yeniden uygulanmaz.

## Kanıt ve sorun

Üretim yükleyicisi yalnız v0.9.0-pre3 için 12.127.744 bayt ve SHA-256 5f807877e0a148a293fa6327c308de2ce198266004fe7bd6d5ed401ac37d3b2b kabul eder. HostStart sürüm argümanı ve export doğrulaması da bu sürüme sabittir. Yeni dosyanın başlatılmadan reddedileceği kaynakta görülmektedir.

Yeni kullanıcı ZIP'i SHA-256: 0c6f9a8a517fe3a09a9501333de046319a7ec9641eaabeaca5f827b0f6df170e.
Kurucudaki normal sıkıştırılmış yükten elde edilen x64 host: 15.724.544 bayt, SHA-256 2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89.
HostVersion: v0.10.0-pre.1; HostAbi: 1. Eşleşen stub ve host 80 bayt / yedi UTF-16 yol + iki ASCII loader alanı yerleşimini kullanır.
Veri yolu ve index.ini [fg] File/Sha256 sözleşmesi, özel FG ayarları ve sayısal ToggleKey=255 korunabilir. Bu statik ABI kanıtıdır; gerçek host/D3D12/GPU yürütümü değildir.

## Yaklaşım kararı

İncelenen seçenekler: tek pre3 sabitini yeni sürümle değiştirmek eski kurulum desteğini kaybettirir; sürüm/hash doğrulamasını kaldırmak incelenmemiş ABI'leri çalıştırır; iki kesin host profili her iki sürümü doğrulanmış kimliğiyle tutar. Uygulama kararı üçüncü seçenektir.

Üretim kodu dosya boyutundan yalnız aday profili seçer; CheckedAsset aynı dosyanın kesin boyutunu ve SHA-256'sını yazma/silme paylaşımı olmadan doğrulamadan hiçbir ayar yazımı veya host yükleme yapmaz. HostArgs.loaderVersion doğrulanan profilin sürümüdür. Host export sürümü bu argümanla tam eşleşmelidir. Bilinmeyen, değiştirilmiş, eski/yeni karışık veya eksik host reddedilir.

## Kısıtlar

- Yalnız OptiScaler/framegen/nvngx/DanielHostContract.h ve DanielRuntime.cpp üretim davranışı değişir; ilişkili Türkçe hata katalog girdileri güncellenebilir.
- Eski v0.9.0-pre3 davranışı ve başlangıcın tek yükleme hakkı korunur.
- Model File/Sha256 kontrolü, özel store, tuş filtresi, seçili sağlayıcı denetimi, özgün yükleyici/yönlendirme, modül sabitleme ve hata yolları korunur.
- Mochizuki NR, XeMFG, ANR, F5/S9 shader, modeller, kalite, çarpan ve varsayılanlar değişmez.
- Yeni host/kurucu/NVIDIA modelleri çıktılara yeniden paketlenmez. Kullanıcının kurulu NeuralHub runtime ve içe aktarılmış FG verisi kullanılır.
- S9 kaynak/CPU kabulü gerçek Windows/RX 9070 XT/oyun kabulü değildir. Bu sürüm de donanım kabulü olmadan stabil ilan edilmez.

## Başarı koşulları

Gerçek üretim bootstrap gövdesi, Win32/hash/vendor sınırları sahtelenerek yeni hostu doğru loaderVersion ile bir kez başlatır; yanlış hash/model/ABI/sürüm, eksik export, yabancı yüklü host ve yükleme hataları başlatma yapmaz. Eski sürüm testleri korunur. Gerçek yerel workflow ve hedefli Daniel testleri geçer. Yeni çekirdek mümkün olan mevcut çapraz derleyiciyle üretilir; yapılan/yapılamayan kapılar açık kaydedilir. Kaynak, testler ve derleme çıktısı geri getirilebilir biçimde saklanır.

