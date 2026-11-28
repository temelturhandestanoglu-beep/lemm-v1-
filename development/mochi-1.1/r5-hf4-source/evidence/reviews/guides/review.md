# HF4 Task 1 — bağımsız kaynak incelemesi

Karar: düzeltme gerekli. Taban e0419abf2e98fce63f99b32e9db349fe404280e2. Satırlar guide-input içindeki dondurulmuş dört üretim dosyasına aittir. SHA256SUMS aynı dizindeki girdi manifestidir.

## Critical

Bulgu yok.

## Important

1. PresentExperimental.h:403, 424, 429, 2838, 2864, 2909. Native-layout post geçişinde, snapshot ayrılamadığında veya liste ayrılmadığında gönderilen dokular özgün motion/depth olur. Post listesi bu ikisini COMMON'dan shader-read'e alır ve sonunda COMMON'a döndürür. Render, postNativeGuides etkin olduğunda post fence'ini beklemeden daha önceki ana tamamlanmayı kabul eder. Aynı kuyruk sonraki işleri sıralar ancak post listesinin COMMON dönüşünün CPU tarafından gözlemlendiğini kanıtlamaz. Bağımsız snapshot yoksa son post tamamlanmasını doğrulayın, snapshot varsa erken çıkışı koruyun. Son post fence pending, removed ve completed durumlarını her iki kaynak türünde deneyin.
2. PresentExperimental.h:2692–2712. Postscaled teslimde post.resource, çağıranın sunduğu motion adresinden yazılıp yine aynı adresle karşılaştırılıyor. Depth eşitliği postScaled durumunda bütünüyle atlanıyor. Bu nedenle tamamlanmış post fence yanlış iki doku için de geçerli görünür. PostUpscale tarafından gerçekten yazılan motion/depth ve o post işinin kimlik, serial, generation, queue/list/fence bilgilerini saklayıp ikisini doğrulayın. Aynı Render kilidi altındaki normal çağıran bugün legacyFsr.FullMotion/FullDepth kullanıyor. Deney, doğrulama sınırının yabancı kaynağı kabul ettiğini gösteriyor. Adayın mevcut gerçek FinishExport gövdesiyle oluşturulan fixture'da sunulan motion özgün unscaled motion, depth yabancı nesne olarak değiştirilince post-complete sonucu true. post-foreign.cpp ve post-foreign.log bu deneyin girdisi/çıktısı.

## Minor

3. PresentExperimental.h:705–712, 815, 2717, 3703. lastExportedMotion ve lastExportedDepth kayıtlarına sonraki başarılı export dışında müdahale edilmiyor. Bu yüzden tamamlanmış kaynak emekliliğinden sonra ayrılmış snapshot çifti bağlamın ömrü boyunca tutulabiliyor ve yeniden bağlanan kaynağın ilk başarılı export'una dek LastGuides eski çifti döndürüyor. 3840x2160 boyutunda iki 4 bayt/texel dokunun taban boyutu bağlam başına 63,3 MiB. SDK emekliliği ve çağıranın yerel referansları güvenceye alındıktan sonra eski çifti temizleyin. Quarantine ve canlı lease sırasında saklamayı sürdürün.

## İncelenen diğer yollar

- Texture, renk/derinlik için uygun iki ayrı 2D kaynak ve mevcut rehber boyutlarını kullanıyor. RecordGuideSnapshots gerçek üretici listesini kapatmadan önce iki kaynağı kopyalıyor. Hedeflerin COMMON ve orijinallerin NON_PIXEL_SHADER_RESOURCE son geçişleri listede kayıtlı.
- SubmitOwnLists erken fence'i producer Execute'dan hemen sonra ve NR enqueue'dan önce sinyalliyor. Sinyal hatası export'u engelliyor, F5 readback genel frame fence'ine bağlanıyor. Enqueue reddedildiğinde çalışabilen fallback consumer, NR kabulünden ayrı tutuluyor. Consumer kapanışı veya submit sonrası istisnada unconfirmed işareti kaynakların erken yeniden kullanılmasını engelliyor. Normal emeklilikte ana ve post fence denetimleri sürüyor.
- Ana export gözlemini kullanıyor. Pending gözlem daha sonraki poll ile Ready olamıyor. Başarılı producer örneğinde kimlik, epoch, serial, queue, fence, list ve motion/depth eşleşmesi doğrulanıyor. F5 geç gelen güven örneği pending gözlemi kabul ettiremiyor. Kaynak binding/Follow ve lease sahibi resource güzergâhının korumaları yürürlükte.

## Sınırlar

Fiziksel Windows/D3D12 sürücüsü, oyun, render kalitesi, gerçek zamanlama ve özel GPU kuyruklarının sürücü davranışı değerlendirilmedi. Nihai tümleşik kaynak ve dağıtım paketi bu dondurulmuş incelemenin dışındadır. Test raporundaki toplu çalışma bağımsız olarak yeniden yürütülmedi. Yalnız yabancı post çiftine ilişkin dar kapsamlı C++ deneyi çalıştırıldı.
