# Lemmylevni 2.2 kaynak kökeni

2.2.0 candidate.4, doğrulanmış candidate.3 (`7b63c219e046db6ba07d78cfc6395f727526dff4`) üzerine derinlik iş yükü, yeniden açılma, Daniel boşta kapanış ve FSR zamanlama ayarı düzeltmeleriyle geliştirilmiştir. Son kaynak kimliği `SOURCE_REVISION.txt` ve tam kaynak arşivinde kayıtlıdır. Candidate.3 arşivleri ve kanıtları değiştirilmez.

Önceki 2.2.0 candidate.3, doğrulanmış candidate.2 (`147dd9101bccd6fd0db750daa4756446e915b0e2`) üzerine ek Vulkan/XeLL hata düzeltmeleriyle geliştirilmiştir. Son kaynak kimliği `SOURCE_REVISION.txt` ve tam kaynak arşivinde kayıtlıdır. Candidate.2 arşivleri ve kanıtları değiştirilmez.

Önceki 2.2.0 candidate.2, candidate.1 (`6746634143d6690866a6d5a352a854d1686fe65a`) ve sonraki doğrulanmış motor geçişi düzeltmesi (`87b0117996af4d554af94d0f34100e7b149f07fc`) üzerine geliştirilmiştir. Böylece önceki XeFG geri alma ve ikincil pencere düzeltmeleri bu teslimde korunur. Son kaynak kimliği `SOURCE_REVISION.txt` ve kaynak arşivinin `SOURCE-IDENTITY.json` dosyasındadır.

2.2 serisi doğrulanmış `49b8f907420b9a9226ffa72c8ba481f60d01c7e3` Lemmylevni 2.1.0-recovery.1 kaynağından türemiştir. Bu, özgün özel 2.1 ağacının tamamının kurtarıldığı anlamına gelmez. Janblade v0.1.39 (`956bb7198e819da857710f7f9ace223790a7ba55`) davranışları yerel Mochizuki ve XeSS sahipliğine uyarlanmıştır.

Tam kaynak ZIP'i bu teslimin izlenen dosyalarını ve kendi başına geri yüklenebilir Git geçmişini içerir. Vendorun kapalı ANR/Intel/Daniel kaynak kodu bu projeye ait değildir. Kullanıcının önceki NeuralHub Windows yükleyicisi ana pakette değiştirilmemiş ek olarak yer alır; Git kaynak ağacına veya özel model verisine dönüştürülmez. Kaynak teslimi vendor kaynaklarının açık olduğunu iddia etmez.

Aşağıdaki tarihsel kayıt değiştirilmeden korunmuştur.

# Lemmylevni 2.1.0-recovery.1 kaynak kaydı

Bu teslim `0682aaf702b94386e37fbe94720b37cd69c7f7ad` tabanından, 2.1’in doğrulanmış Present düzeltmeleriyle yeniden oluşturuldu. Taban 13 özgün commit uygulanarak geri kuruldu. Git ağacı `f644d8640f68550d35feaeda20dc6502c3995261`, izlenen 8.572 dosya ve `git fsck --full --strict` doğrulandı.

Önceki 2.1 çalışmasının üretim revizyonu `eb013cee3ed9aafc044c56f6ae94d079b497654b`, ağacı `14af5e7e3b209d8a16b6ae061f963ce84d26ab6b` ve bildirilen dosya sayısı 8.594’tür. Git nesnelerinin son bölümü ve tam dosya envanteri erişilebilir olmadığından özgün 2.1 ağacı geri kurulamadı. Bu teslim kendi kaynak manifestindeki revizyona bağlıdır.

- `OptiScaler/wrapped/wrapped_swapchain.cpp` ve `OptiScaler/hooks/FG_Hooks.cpp` dosyalarının tamamı 2.1 CI’da kaydedilen Git blob ve SHA-256 kimlikleriyle eşleşti. Diğer 20 pinli üretim dosyası tabanda aynı kimliğe sahipti.
- 2.1 CI’da korunan yedi test dosyası özgün yollarına alındı. Kimlik ve kökenleri `recovered-tests-SOURCE-PINS.json` içinde. CI belgelerinde yer alan özgün `tests/native_pending_gpu21/test_prepare.py` dosyası bulunamadı.
- Kurtarılan Present kaynaklarından üretilen test kodu, önceki Windows WARP CI’daki kaynakla aynı SHA-256 değerini verdi. Linux’ta 86/86 vaka AddressSanitizer ve UndefinedBehaviorSanitizer ile geçti. Pending-GPU exporter beş üretim gövdesinin kimliğini yeniden üretti. Oracle 3/3 sentetik doğrulama testini geçti.
- Mochizuki’nin Vulkan oluşturma yolu tabanda instance ve device handle’larını önce yerel değişkende tutuyor, başarılı `VkCheck` sonrasında sahipleniyor ve temizlemede yalnız sahiplenilen handle’ları yok ediyor. Bu gözlem `MochizukiNrRuntime.cpp` taban blob’u `793f7c68ab2ee9b971d8005ca3b5dcd0028497f7` ile doğrulanır. Dosya 2.1 CI’nın 22 üretim pini arasında yer almadığı için iki sürüm arasındaki olası ek Vulkan değişikliği karşılaştırılamadı.
- Önceki Windows WARP testi yazılımsal D3D12 ve sınırlı tanı girdileriyle çalıştı. Recovery derlemesinin gerçek oyun, fiziksel RX 9070 XT ve özel Daniel host/model kabulü bu kaynak kaydıyla doğrulanmaz.

[2.0 Git kontrol noktası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/0ced50df704535893b79f69662dcd7cbc8154a9d/checkpoints/2026-11-21-fsr-native-models/README.md) · [2.1 CI kaynak kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/04b351f98ee364794c8da1cac46591272a5ea392/ci/native21/README.md) · [Önceki Windows WARP çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44910097155)
