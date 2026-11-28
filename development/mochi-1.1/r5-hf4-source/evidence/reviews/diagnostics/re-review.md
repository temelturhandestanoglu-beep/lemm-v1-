# HF4 Task 3 entegrasyon incelemesi

Kritik 0, önemli 0, küçük 0. İncelenen tanılama kapsamı entegrasyona hazır.

- BeforeResize, ReleaseBackBuffer, ResetSize ve fence read/arm/wait sınırları gerçek çağrıların etrafında.
- Geri alma sırasında FFX imhası ve F5 readback/reset/imha açıkça yayımlanıyor.
- NrFinishConsumer artık ConsumerFinalize yayımlıyor. Üretimdeki acceptedWork ifadesini içeren fixture, callback dönmeden ve iç kapsam kapanmadan bağımsız okuyucuyla ListClose değerini okuyor. Bariyer iki olası thread sıralamasında da scope çıkışını engelliyor. Close sürücü çağrısı fixture içinde modellenmiş. Önceki kod gözlem assertion’ında kırmızı; güncel kod yeşil.
- Post list/allocator reset, Close, Signal, FSR ve ana consumer içindeki belirtilen efekt kayıtları ayrı kimlikler kullanıyor. Alias AmdPresentExperimental kapsamının içinde; backend tam nitelikli isim kullanıyor.
- Önceki SHA ile HostProgress wire/scope semantiğinde ek değişiklik görülmedi. HF4 ve legacy kanıtları önceki identity, hata, zaman, LastError ve dönüş davranışı sonuçlarını destekliyor.

Son kaynakta F5 CurrentSceneCut doğrudan F5Readback ile sarılmış (2395). GuideSnapshotCopy erken dönüşün ardından başlıyor (225–227), GuideRollback yalnız gerçek geri alma dalında yayımlanıyor (815). Fiziksel guide fence okuması (2389) kendine özgü GuideFenceRead (0x47000044) kimliğini kullanıyor. GuideProof CPU estimate kapsamına ait (1372). Son dört düzeltme kaynak üzerinden doğrulandı; test paketi bu dört düzeltmeden sonra yeniden çalıştırılmadı.

Fiziksel GPU, Windows ve 187 ms gözleminin kaynağı bu incelemede doğrulanmadı. Bu sonuçlar önceki dört bulgu ve yeni tanılama entegrasyonu kapsamındadır.
