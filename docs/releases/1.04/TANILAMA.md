# 1.04 ölçüm araçları

Tanılama isteğe bağlıdır. Normal oyunda dosya kaydı kendiliğinden açılmaz. Menünün Kare ve kaynak denetimi bölümünde sahip, nesil, frame ID, üretici fence ve dönüş nedeni görülebilir. GPU görünümleri oyun görüntüsünü değiştirir; performans kıyasına dahil edilmemelidir.

LEMMYLEVNI_STABILITY_TRACE=1 ortam değişkeni gerçek outer Present çağrıları için LEMMYLEVNI_FRAME103 JSON satırlarını açar. presentDurationUs hook'a giriş ile dönüş arasındadır. renderFrameId=0 ve exact=false gözlenmeyen kaynak kimliğidir. Tag/Present QPC, queue/fence ve kaynak nesli ayrı kaydedilir. generatedCompleted ve displayed alanları gerçek kanıt yokken null kalır.

capture-stability103.ps1 Windows üzerinde süreç başlangıcı, DRED modu, PresentMon ve günlük kimliklerini toplar. analyze-stability103.py yanında analyze-stability102.py bağımlılığı bulunur. stability103/README.md, run-matrix.py ve matrix.json gerçek laboratuvar koşullarını ve 102 hücreyi açıklar. Stability103.exe native harness doğrulama paketinde bulunur.

Bu paket oyunları veya sürücüyü kendi başına çalıştırdığını iddia etmez. Başlatıcıya verilen oyun/host yolları, sürüm ZIP hash'i, kurulu DLL eşleşmesi ve aynı ayarların karşılaştırılması doğrulanmalıdır. G12 pencere sürücü isteği, oyunun gerçekten o geçişi tamamladığına dair kanıt değildir.

1.04 ile STAGE103.firstUse alanı true/false/null taşır; ilk bilinen Daniel NR çağrısı ve sonraki çağrılar ayrı özetlenir. FRAME103.copyMemory süreçte gözlenen GPU kopyalarının tepe belleğini, başarılı yenileme ve ret sayaçlarını içerir. Toplam VRAM değildir.

G12, 600 saniyelik pencerede varsayılan 50 istek döngüsü kullanır. K12 için bağımsız completedActionCounts tanığında resize/format-only-resize/alt-tab/fullscreen sayılarının her biri en az 50 olmalıdır. İstek sayacı tamamlanma kanıtı değildir.
