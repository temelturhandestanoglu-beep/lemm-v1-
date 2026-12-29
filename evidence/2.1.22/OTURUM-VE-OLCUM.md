# 29 Aralık 2026 · Oturum, gösterge ve ölçüm denetimi

Karşı örnekler 569f9cf8 üzerinde ürün dosyaları değiştirilmeden çalıştırıldı. Aşağıdaki düzeltmeler ile kalıcı testleri bu belgenin eklendiği kayıtta birlikte izlenebilir. Kayıt numarası ve son koşular yayın doğrulamasında ayrıca sabitlenir.

## M9 · P1 · Yeniden başlatma beklerken canlı kılavuz

XeFG, açık Upscaler girişi ve son görüntü açıkken menüden son görüntüyü kapat. Kaydedilen sonraki oturumun tercihi değişmeli. Geçerli Vulkan, OpenGL, DX9 ve DX9-DX12 köprü oturumunda kullanılan kılavuzlar yeniden başlatmaya kadar korunmalı. Doğrudan DX12 karşı örneği bu koşula girmemeli.

`OpenFG_Route.h` içindeki EditPresent, açık giriş seçen XeFG oturumunun çözümlenen yolunu dikkate almıyordu. `menu_round222.py` ile beş profilde sekiz yanlış karar ölçüldü. Etkin çıkış XeFG ve yol ChildXe veya Dx9Xe olduğunda başlatılmış oturumun son görüntü isteği korunuyor. Aynı yerel testte sekiz hata sıfıra indi. Otomatik girişteki 20 düzenleme ve 320 ek disk turu da geçti.

## M10 · P2 · Üretilen kareler ile gerçek FPS ayrımı

`Effective222.h` içindeki gerçek FPS göstergesi yalnız NvngxFG girişini dikkate alıyor ve eski sağlayıcı değeriyle sıfır üretim durumunu karıştırabiliyordu. `status222.py` ile sıfır üretimde 74,5 değerinin kaldığı ve DLSSG girişinde geçerli değerin görünmediği doğrulandı. Etkin sağlayıcı, saptanmış pozitif üretim sayısı ve çalışan üretici artık birlikte aranıyor. İki girişte de göstergeyi Türkçe ve İngilizce gerçek ImGui çiziminde denetleyen yerel test geçti. Bu değişiklik ölçümün gösterimini etkiler. Üretim, bekleme veya kuyruk kararına yazmaz.

## Karşı örnekler ve sınırlar

- `timing_review217.py` iki dosyada sadece değişen parçaları tersine çevirir. Önceki içerik denetimi korunur. İlave tek karakterle yapılan olumsuz kontrolde iki dosya da reddedildi.
- `tests/lab222/fps/test_measure.py` 1.800 fırsatta 18 dağınık kayıp ile 19 kaybı, art arda iki kayıp ile üç kaybı ayırır. Yerel 14 test geçti. Gerçek kart performansı bu sentetik girdilerden çıkarılamaz.
- Hızlı tarama ayrı boş dizinde, üç kapsamlı tur kendi boş dizininde başlar. Mevcut ana ve izole işlerin zorunlu adımları korunur.
- [W3 tanı kaydı](W3.md) bağımsızdır. Yerel sonuçlar nihai Windows, Vulkan, arşiv veya yayın onayı vermez.

## T11 · P1 · Görüntü envanterinin önceki kayda dönüş sırası

[42af84dd test217 adım 10](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52517530232/job/162478409683) ilk kez yeni yönlendirme başlığında durdu. Zamanlama denetimindeki MENU222 düzeltmesi bağımsız görüntü denetiminin geri alma sırasına eklenmemişti. `visual220.py` artık bu kayıtlı farkı AUDIT222 öncesinde aynı satır ve dosya kimliği kontrolleriyle geri alıyor. Eski denetim yeni dosyayı reddetti. Düzeltilmiş sıra aynı girdiden d899434b121875cf600068127a9bc9ccda4d02bb nesnesini oluşturdu ve ilave tek karakteri reddetti. Korunan eski ağaç özeti ve listesi aynıdır.

## T12 · P2 · Etkin ayar bağlantıları

[42af84dd testler adım 9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52517530232/job/162478409112) kaynak ve ayar envanteri arasında fark saptadı. İki başlıkta envanterin kendi kod ayıklayıcısıyla önceki ve güncel yapılandırma başvuruları karşılaştırıldı. Aynı alanlar aynı sırada okunuyor. FGOutput bağlantısı 216'dan 219'a, eski ton ve renk panelinin dört bağlantısı 260 ve 261'den 262 ve 263'e taşındı. Envanter sınaması değişmedi.
