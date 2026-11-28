# HF4 Task 3 tanılama incelemesi

**Entegrasyona hazır mı? Hayır.** Kritik bulgu yok. Aşağıdaki satırlar, önerilen yamanın tam karşılığı olduğu byte düzeyinde doğrulanan evidence/diagnostics/tmp/patched.h dosyasına aittir. Taban e0419abf2e98fce63f99b32e9db349fe404280e2.

## Önemli

1. Render içinde boyut değişimi (2799) BeforeResize çağırıyor. 510–541 aralığında ReleaseBackBuffer içindeki WaitForFrame varsayılan 4000 ms bekleyebiliyor, ardından Resume/ResetSize çalışabiliyor. İz bütün bu sırada RenderBody gösterebilir. Boyut değişimi, bekleme ve kaynak serbest bırakma sınırlarını ayrı işaretleyin. Bekleme süresi veya GPU sahipliği bu tanılama düzeltmesinin kapsamı dışında.
2. Başarısız kayıt çıkışında GuideRecordingGuard (773) ResetGuideHistory çağırıyor. 724–749 aralığında FFX context destroy ve F5 readback sırasında FrameBody kalabiliyor. Başka bir HistoryGuard içindeki FrameFinalization, bu ayrı yıkıcıya uygulanmıyor. Geri alma ve FFX imha/F5 okuma sınırlarını gerçek çağrılarda belirtin.
3. Bölünmüş üretici/tüketici yolunda LmxxfBackend.cpp içindeki NrFinishConsumer kapsamı (1240–1242) detail değerini sıfırlıyor. HostProgress.h:172 içindeki koşul bu fazda iç içe ayrıntı girişini eliyor. Bu yüzden tüketici kapanırken patched.h:2142 ve 2164 üzerindeki ListClose görünmüyor. Etkin CoreGuides ağacını eski fazlardan geçerken koruyun veya çağrıyı faz ve ayrıntıyla açıkça etiketleyin. Bağımsız okuyucuyla NrFinishConsumer altındaki bloke Close için regresyon testi ekleyin.
4. PostUpscale içinde 370–416 aralığında allocator/list Reset, Close, FSR Record ve fence Signal aynı PostUpscale ayrıntısını bırakıyor. QueueExecute kendi ayrıntısını yayımlıyor. Benzer biçimde ana Frame içindeki FSR Record (1756) ve renk/stabilizasyon kaydı (2052, 2085) FrameBody altında kalabiliyor. Kullanılabilir isimleri yeniden kullanın ve post sinyalini doğru fence ailesiyle ayırın.

## Küçük

StatusPublish artık kilit çakışmasında iki alanı birlikte atlıyor. Son yayımlanan çift başka bir başarılı yayın yapılana kadar kalabiliyor. Bu, gösterim tazeliğine ilişkin tasarım sonucudur. status.cpp.in bu çakışmayı ve sonraki başarılı yenilemeyi kapsıyor.

## Doğrulama kapsamı

Shared boyutu 320, sürüm 1 ve eski detail konumu korunuyor. Yayımlama sabit büyüklüklü yığın nesneleri ve atomik journal kullanıyor. Bu özellik mevcut status metninin kopyasını kapsamıyor. Scope aynı mapping, session, generation, frame, render, present, viewport ve thread değerlerini kontrol ediyor. Publish ayrıca process ve writerThread sahipliğini doğruluyor. Scope çıkarken en son failure alanlarını koruyup ebeveynin ilk zamanını geri yüklüyor. Forwarded callback dönüşü/reference, istisna ve LastError için özellikle details.cpp sınaması var. Önceden kaydedilen red/green ve legacy çıktıları incelendi. Bu fixture üretimdeki tüm Present çağrı yerlerinin görünür olduğunu sınamıyor. Mevcut testleri tekrar koşmak yukarıdaki yapısal boşlukları sınamayacağından tekrarlanmadı.

## Hüküm verilmeyen noktalar

Fiziksel GPU zamanlaması, Windows kernel davranışı, gerçek oyundaki 187 ms gözleminin nedeni, aktif Task 1 kaynakları ve birleştirilmiş paket incelenmedi. Ayrılmış GuideSnapshotCopy/GuideSignal/GuideProof sınırlarının yeni yolda doğru yerlere bağlanması entegrasyon incelemesi gerektiriyor.
