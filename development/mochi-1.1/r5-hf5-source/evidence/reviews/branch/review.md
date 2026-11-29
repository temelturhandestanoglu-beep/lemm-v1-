# HF5 dalının bağımsız son incelemesi

`59b6e3fafdfe567ba7519316fe1c5b5722b4ba91` dondurularak temiz derleme ve tam iş akışı doğrulamasına alınabilir. Çekirdek dalında açık kod bulgusu yok. **Özel yayın betiği** eksik veya başka sürüme ait kaynak kontrol noktasını kabul ediyor. Bir Important bulgu açık.

Taban `06222f809475575e7edabd990bdbf56f089eaabc`, son ağaç `0941c0d7971c916f56a59fdc5ffb1b3a1993839c`. Üç commitlik inceleme paketindeki 18 dosyanın tamamı, görev planı, şartname, uygulayıcı raporu, ilerleme ve önceki iki inceleme okundu. Her dosyanın gerçek baytları son commitin Git blobuyla karşılaştırıldı. SHA-256 değerleri ve ayrı incelenen yedi harici dosya `evidence/independent-review.json` içinde.

## Strengths

- **Kalan zamanı kullanan tek bekleme.** Başlangıç, önceki karenin beklenmesini ve güncel kaydı kapsıyor. Bağımsız üretici çiti için önce sayaç okunuyor. Bekleyen güncel üreticinin sinyali doğrulanırsa olay kurulabiliyor. Süre hem ilk yoklamada hem olay kaydından sonra geçen nanosaniyeden hesaplanıyor. 15,9 ms geçmişse işletim sisteminden 0 ms, kurulumdan sonra 1,9 ms kalmışsa 1 ms isteniyor. Ana NR tüketicisi bu aşamada beklenmiyor. `OptiScaler/dlssnr/amd/PresentExperimental.h:207`, `:243`, `:1687`, `:2468`, `:2493`.
- **Olay ve sahiplik.** Context bir elle sıfırlanan olay tutuyor. Yeniden kayıttan önce eski seri için gerçek çit ilerlemesi ve eski bildirimin gelişi doğrulanıyor. Kod geçerli bir olay tanıtıcısı istiyor ve yalnız sonlu süreli bekleme çağrısı yapıyor. Zaman aşımı, erken uyanma, başarısız olay işlemi veya kaldırılmış aygıt kabul belgesi oluşturamıyor. Son çit değeri güncel sahne kesmesini, F5 kabulünü ve dışa aktarımı bağlıyor. `ValidateExport` kimlik, seri, nesil, kuyruk, liste ve çiti karşılaştırıyor. Boyut değişiminde ve postscaled kullanımda ana/post çitleri ve SDK ödüncü geçerli. `PresentExperimental.h:234`, `:252`, `:531`, `:622`, `:2498`, `:2511`, `:2841`, `OptiScaler/dlssnr/amd/MotionEvidence.h:44`.
- **Tanılama ve sürüm.** Önceki son kod `0x47000044` korunmuş. Yeni 38 ayrıntı hareket ve derinlik, geçiş yönü, kopya, UAV, temizleme ve soğuk F5 yapımı/Init çağrılarını ayırt ediyor. Render sahibi, sağlayıcının eski ve yeni değerlerini kaynak ve kareyle birlikte ilk Init öncesinde kaydediyor. Ayrı okuyucu gerçek 320 baytlık sürüm-1 günlükte bloklanan çağrıyı, üst kapsam yaşı ve kimliğini görüyor. Hata, dönüş ve çağrı sırası testlerde korunuyor. Değişen tek menü etiketi onaylanan Türkçe metin. Çekirdek etiketi `base-r5-hf5`, sürüm sözleşmesi `10.0.0.1 / 1.1.0.5`. HF4 runtime, köprü, profil ve host süre politikası dal farkında yok. `OptiScaler/diagnostics/CoreGuideDetails.h:77`, `PresentExperimental.h:1224`, `:1341`, `:1380`, `tests/host_progress_win_boundary/prepare.cpp.in:152`, `OptiScaler/resource.h:33`.
- **Odaklı test kanıtı.** Aynı HF4 başlığıyla derlenen ilk 24 durumdan 19'u davranış denetiminde düşmüş. Kesirli süre düzeltmesi öncesi üç yeni durum da derleme sonrasında beklenen denetimde düşmüş. Son başlık SHA-256 değeri `5987ec1ccf2a6982be25030d5c24b78317c6872af841f7b5bc777af44fdc3abe` ile bağlı kayıtlarda 27/27 yeni bekleme ve 50/50 mevcut Context senaryosu geçmiş. Yedi yeni PrepareGuides senaryosunun çıktıları da mevcut. Önceki görev incelemesindeki Important bulgu kapalı. Bu incelemede test takımları tekrarlanmadı.
- **Teslimatın diğer adımları.** Derleme ve iş akışı kaynak baytlarını commit ile karşılaştırıyor. İş akışı YAML içindeki her çalıştırılabilir grubun betiğini ve günlüğünün hash'ini kaydediyor. Teslimat doğrulayıcı 283 temiz birim, 48 grup, arayüz karşılaştırması, gözden geçirilen kaynak dosyaları ve tek ZIP üyesinin gerçek DLL hash'ini denetliyor. Mühürlü HF4 runtime dosyasının SHA-256 değeri doğrudan okundu ve beklenen `2126769905d75623e48ff7f77bae0f5c59c64743bd4aec021486855fe6e88154` ile eşleşti. Kaynak kontrol noktası üreticisi toplu yamayı ve her adımı ayrı indekste uygulayıp ağaç ve commit kimliklerini doğruluyor.

## Critical

0.

## Important

1. **Özel yayın planı kaynak kontrol noktasını teslimat kimliğine bağlamıyor.** `notes/prepare-publication.py:14` manifest ile CPU sonucunu karşılaştırıyor. `:17` kontrol noktası klasöründeki her dosyayı doğrudan alıyor. `:47` o anda okunan dosyaları hash'liyor. `:53` planı manifestteki son commit ve ağaçla etiketliyor. `notes/make-source-checkpoint.py:62` kontrol noktası kaydını, `:90` doğrulama kaydını yazıyor. İlk yazımdan sonra yarıda kalan üretim, eksik veya başka sürümden kopyalanan bir klasör özel yayına girebilir. Böyle bir yayın, arşivlenen kaynaklardan teslim edilen çekirdeği yeniden kurma güvencesini bozar.

   **Kontrollü tekrar üretim.** Yayın hazırlama betiğinde yalnız çalışacağı kök geçici dizine yönlendirildi. Mühürlü HF4 manifesti, iş akışı, derleme, inceleme ve ABI makbuzları sabit tutuldu. Sadece kontrol noktası değiştirildi. Doğru HF4 kontrol noktası (7 dosya) için 23 dosyalı plan üretildi. Boş klasör 16 dosyalı plan üretti. Gerçek HF3 kontrol noktası (5 dosya) HF4 kimlikli 21 dosyalı plan üretti. Üç işlemin de çıkış kodu 0. İkinci kontrolde sentetik HF5 manifesti ve iş akışı kimliğiyle boş dizin de gerçek HF4 kontrol noktası da HF5 etiketli plan üretti. Hiçbir plan yüklenmedi. Bu negatif kontroller derleme kanıtı değildir.

   **Düzeltme.** Yayın planı üretmeden önce `checkpoint.json`, başarılı `verification.json`, toplu yama, adım yamaları ve ham commitlerin tümünü zorunlu tutun. Tabanı, son commiti ve yeniden kurulan ağacı teslimat manifestiyle eşleştirin. Sıralı parent/commit zincirinin ve rekonstrüksiyon makbuzunun aynı sonuca gittiğini doğrulayın. Yüklenecek yama ve commit baytlarını kaydedilmiş hash'lerle karşılaştırın. Boş, kısmi, farklı sürüme ait ve baytları sonradan değişmiş girdiler yeni plan üretememeli. Ayrıca arşivlenen yeniden üretim betikleri listesi yayın hazırlama betiğinin kendisini içermiyor (`notes/prepare-publication.py:40`). Düzeltilmiş betiğin baytlarını da aynı özel kontrol noktasına ekleyin. Bu düzeltme harici teslimat yardımcılarına ait.

## Minor

0. Görev defterinde ertelenmiş küçük bulgu yok.

## Declined to judge

- Son kaynağın 48 grupluk iş akışı, 283 birimlik temiz Windows çapraz derlemesi, üretilen PE sürümü/arayüzü ve tek-DLL ZIP henüz çalıştırılmadı. Bunların kabulü kontrol sahibinin sonraki aşamasında.
- Fiziksel D3D12 bildirim gecikmesi, gerçek sürücü zamanlaması, kare üretim oranı ve oyun kararlılığı için HF5 çalıştırması yok. CPU modeli yalnız istenen zaman aşımı değerini ve kontrol akışını ölçüyor.
- HF4’teki 172 ms, üst GuidePrepare kapsamının yaşı. Belirli bir API çağrısı veya F5 seçimi bu kayıttan çıkartılamıyor.
- İki önceki odaklı çalıştırma ptrace ortamında LeakSanitizer kapanarak tamamlanmış. Bu çalıştırmalarda bellek sızıntısı taraması kanıtı yok.
- Özel GitHub yayını ve nihai kaynak zincirinin karşı taraftan geri okunması henüz gerçekleştirilmedi.

## Assessment

**Çekirdek kaynağı dondurulmuş doğrulamaya hazır.** Kaynakta 0 Critical / 0 Important / 0 Minor. Harici yayın koruması düzeltilmeli. Toplamda 0 Critical / 1 Important / 0 Minor. Açık bulgu DLL kaynak commitini değiştirmeyi gerektirmiyor.
