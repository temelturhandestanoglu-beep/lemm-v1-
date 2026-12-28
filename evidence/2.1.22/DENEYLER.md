# Üründen ayrı deneyler

Sabit kaynakların her dosyası `tests/lab222/source.tsv` içindeki SHA-256 ile kontrol edilir. İki deneye de yalnız geçici dizinde derlenen sınama hedeflerinden erişilir. Tam paket işine bağımlılık yoktur. Çıktıdaki süre WARP ve CPU duvar süresidir.

## Boiling Filter

[OpenNR 4865ca7](https://github.com/MatheusFerreiraS/OpenNR-OptiScaler/commit/4865ca776168f9d9ecab3a7151ba009a911f0a85) Prepare ve Filter çekirdekleriyle [ilk tamamlanan WARP deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52296415807/job/161732218907) 13 sahnede beş ayarı, her birinde on kareyi kapsıyor. Kapalı ve sıfır güç aynı. Sabit duvarda zamansal fark 0,0047953 iken 0,2 güçte 0,0037995, 0,5 güçte 0,0025630 ve tam güçte 0,0004779 oldu.

Tam güçte yeni açılan kenarda fark 0,010681, hareket başlangıcında 0,010376. Kesmede ilk iki karede en yüksek fark 0,010742. Tel deseninde kontrast farkı −0,0030082. Duvarın R ve G kanal ortalamaları −0,0001033 ve −0,0000980 kaydı. Eksik ve geçersiz harekette fark sıfır. Geçmişsiz ilk kare, kesme, sıfırlama ve boyut geçişi kontrolleri ayrı. Aktif yolda iki hesaplama gönderimi var. Küçük dokuların D3D12 tahsis gereksinimi 393.216 bayt. Altı aynı boyutlu dokunun nominal maliyeti piksel başına 44 bayt. Ölçülmüş fiziksel VRAM yok. Hareketli sahne farkı nedeniyle filtreyi ürüne almadık.

## Janblade #503 ve #502

[Önceki çekirdek](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/commit/b63a490f342d7bd915ac0ec1bea9b9ca7b9cee4c) ile [#503](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/commit/10308579f256f39e4fc735828cc4c8f4e40c5567) aynı karşılaştırma programını kullanır. İlk birleşik süreç 600 saniyeyi aştı. Bu bir doğruluk sonucu sayılmadı. Üst kaynağın sahneleri ve ek yol sahneleri ayrı süreçlere ayrıldı. İşaretli alan, hiç kapanmayan yüzeylerde hata ve hızla değişen iz sayımları için koşunun ayrı WARP günlükleri esas alınır. Derleme veya yürütme hatası kabul edilmez.

Silver yolunda `renodx-fast/il.comp` içindeki `lately` eşleşmiş veride önceki derinliğin şimdikinin 1,12 katını aşmasını arıyor. Eşit ve ters sırada bu koşul açılmayı kaçırabilir. `joined_late` komşuluğun kullanılabilirliğini ve geçmiş işareti taşır. Bu bağıntı Superior işaretleyicisinin aynı sonucu vereceğini kanıtlamaz. World at War gözlemindeki DXGI 0 için geçerli derinlik varsayılamaz. Silver görüntüsü ve gerçek oyun için sonuç çıkarılmadı. [#502 ayrı incelemesi](JANBLADE-502.md) üretime yaş eşiği değişikliği getirmez.

## XeFG sahne değişimi

[İsteğe bağlı hassasiyet araştırması](XEFG-SAHNE.md) sabitlenmiş Intel SDK'sı ve çağrı taklidiyle ayrı CPU işinde koşar. Ürün varsayılanı, sabit çarpanlar, dinamik seçim ve gecikme davranışından ayrıdır.
