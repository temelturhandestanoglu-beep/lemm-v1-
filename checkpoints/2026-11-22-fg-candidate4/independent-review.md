# Lemmylevni 2.2.0 candidate.4 bağımsız teslim incelemesi

**Aday paketin arşivleme öncesi kabulü geçti.** Kritik, önemli ve düşük öncelikli açık bulgu sayıları 0 / 0 / 0. Karar, `8a17fc88000f40c0cca19322b856a37b19a85f391a1eb2553b7a6dfd6cc12158` SHA-256 özetli nihai denetim kaydına bağlıdır.

## Kaynak ve derlemeler

Temiz kaynak revizyonu `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`, Git ağacı `d454aec155ef1e200e99d6bb75afc8e90ce25bb0`, 8.675 dosyalık kaynak envanteri `b3193f81318bb99620ed6e893ff52808445c22f7931135b4ecdb52947a47ef9c`. Her dosyanın özeti yeniden hesaplandı. Kaynak ZIP arşivinin 8.681 üyesi var. Arşivin bütün dosya özeti ve içindeki 8.675 izlenen dosya, çevrimdışı geri yüklenen ağaçla karşılaştırıldı. Geri yüklenen depo 145 erişilebilir commit içeriyordu ve uzak depo bağlantısı yoktu. Geri yükleme, kimlik, durum ve fsck için yedi ham günlük denetim kaydına bağlandı. Kaynak ZIP SHA-256 özeti `edf6544b200ceb280e19e35502a6a78798743d10b31f87d47115caa0f2d54cce`.

Altı PE dosyasının ham başlıkları, mimarileri, boyutları, SHA-256 özetleri ve dışa aktarım tabloları incelendi. Çekirdek, çalışma zamanı ve host x64, üç proxy x86. Gerçek rol makbuzları, kaynak girdileri, derleme tarifi ve her komuta karşılık gelen günlük kontrol edildi. Sırasıyla çekirdek, çalışma zamanı, host, DXGI, D3D9 ve OpenGL32 için 291, 14, 2, 9, 5 ve 5 komut kaydı vardı. Candidate.3 ile karşılaştırmada çekirdek ve çalışma zamanı DLL baytları değişti. Altı bileşenin dışa aktardığı adlar ve ordinal değerleri korundu. MochizukiNrReleaseIdle, candidate.3 ve candidate.4 içinde ordinal 8 olarak bulunur.

Dondurulmuş YAML içindeki 27 çalıştırılabilir adımın tamamı 0 çıkış kodu verdi. Çalıştırılan betik metinleri, 27 ham günlük, yürütme özeti ve paket içindeki kopyalar eşleşti. İş akışı 383,63 saniye sürdü. LeakSanitizer kapalıydı. Önceki kaynak incelemesinde belgelenen iki isteğe bağlı eski test düzeneğinde her iki adayda da aynı derleme hatası görülmüştü. Üretim başlığından çıkarılan HLSL baytları, derleyici, D3DCompiler DLL ve çalıştırıcı özetleri doğrulandı. DXBC içindeki program belirteci cs_5_0 ve çıktı 2.048 bayttır.

## Paket ve kurulum

2.198 manifest girdisi, iki mühür dosyası, 2.199 kritik envanter girdisi ve 1.180 çalışma zamanı hedefi bağımsız olarak karşılaştırıldı. Paket 2.200 dosya içeriyor. Üç bağımlılık kaydındaki beş paket dosyası ve ANR V.B20 dahilindeki 30 dosya ile iki bildirim kilitlerle eşleşti. 46.927.379 baytlık NeuralHub arşivi özgün ekle birebir aynı ve tek bir Windows kurucusu içeriyor. Otomatik kurulum kapalı. Özel host ve kullanıcı modeli ayrı gereksinimler.

Candidate.3 revizyonu `7b63c219e046db6ba07d78cfc6395f727526dff4`. Eski paket manifesti `0babff9951c2aa2cf91d6fb27956d8463ade13667764f1cc266fb0eb9e38cee8`, kritik envanteri `99abaf985ffe6897f60b4bb83b3823824e9e8b49a0ca6d40d3ab5ac4de110530`. Güncel manifest `bf76a2fdd61a55a2f225b42043994146139f54a42f552bd3a558dfc6eee5b69b`, kritik envanter `0ccce0e64bd78d92f9c0e54cff1b413bc900aab9bf70b408ed8c7ea8de1eb4aa`. Kurulum matrisinden sonra iki paket de mühürleri ve tam dosya envanterleriyle tekrar karşılaştırıldı.

| Kurulum matrisi | Sonuç |
| --- | ---: |
| Temiz kurulum veya yükseltme yaşam döngüsü | 8 geçti |
| Bozuk veya eksik dosya senaryosu | 20 beklenen ret |
| Candidate.3 çekirdeği veya çalışma zamanı ile karışık paket | 2 beklenen ret |
| Eski ve yeni baytları aynı olan host ve üç proxy | 4 uygulanamaz |
| Gerçek PowerShell işlemi | 60 başarılı, 22 beklenen ret |

Uygulanabilir 30 senaryonun tamamı geçti. 82 ayrı işlem günlüğünün SHA-256 değerleri ve sonuç metinleri kontrol edildi. Retler doğru dosya yolunda yazma öncesi bütünlük hatası verdi. Dört uygulanamaz senaryoda işlem başlatılmamıştı. Temiz kurulum, yükseltme, onarım, geri alma ve kaldırma kayıtlarında ayarlar, model dosyaları ve örnek Daniel yolları için koruma sonuçları incelendi.

11 işin komutu, gerçek makbuzu, sıfır çıkış kodu, temiz kaynak kontrolleri, zamanları ve konsol özeti nihai denetimle eşleşti. Paketlemeden önce altı PE, CPU, shader ve kaynak geri yükleme işleri tamamlanmıştı.

## Kabul sınırı

Arşivleme tarifi SHA-256 değeri `c2b7cc957ff5d03309b27b7a28b7295c4b369f4a7fa3591d0a24e27b86b6f017`. Tarif bağımsız kabule ve nihai denetim özetine bağlanıyor, ana ZIP üyelerini mühürlü paketle ve kanıt ZIP üyelerini kanıt envanteriyle karşılaştırıyor. İnceleme anında ana paket ve kanıt ZIP baytları henüz üretilmemişti. Bu iki arşivin üye düzeyinde doğrulanması sonraki teslim aşamasıdır.

Gerçek Windows oyunu, fiziksel GPU ve özel Daniel host/modeli çalıştırılmadı. FPS, %1 düşük kare hızı, giriş gecikmesi, ghosting ve görüntü kalitesi için ölçüm yok. Bu kabul yalnızca candidate.4 tesliminin belirtilen kapsamını kapsar. Evrensel oyun uyumluluğu ve kararlı sürüm kabulü açık kalır.
