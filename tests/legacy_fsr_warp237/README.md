# 2.3.7 Legacy FSR — native Windows/WARP kontrolü

Tam üretim `LegacyFsrStage`, runtime sahibi, SDK descriptor/context adaptörleri,
policy ve guard kaynakları değişmeden derlenir. Yalnız AMD SDK/DLL sınırı test
sağlayıcısıdır. Gerçek D3D12 kaynakları, command list, queue, fence, shader
derlemesi, çizim, guide ölçekleme, debug layer ve GPU readback kullanılır.
Bu kontrol AMD modelini veya gerçek oyunu çalıştırmaz; kalite/FPS kabulü değildir.

`prepare.py --repo ROOT --baseline COMMIT --out NEW_DIR`, özgün ve düzeltilmiş
kaynakları Git'ten çıkarır, güncel byte eşleşmesini kontrol eder ve SHA-256
manifestine bağlar. Aynı fixture her ikisine uygulanır. Özgün kaynakta yerel
çözünürlük kontrolü geçmeli, NR-first birleşik renk durumu kontrolü başarısız
olmalıdır. Düzeltilmiş kaynak bütün dokuz davranış kontrolünü geçmelidir.

Windows: `run.ps1 -SourceRoot NEW_DIR -OutDirectory NEW_EVIDENCE_DIR`.
Kaynak kimlikleri çalışmadan önce ve sonra doğrulanır. Hata kodu, stdout,
derleme ve executable SHA-256 saklanır. Normal kapanış bütün SDK context'lerini
ve modül sahiplerini bırakmalıdır; kasıtlı quarantine başarı diye gizlenmez.
