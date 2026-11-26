# Lemmylevni 1.03 rc1 — teslim kaydı

**Sürüm: 1.03 / rc1 / candidate. Stabil final kabulü: NO_GO.** GPU kaynak ömrü, kare kimliği, NR geçişi, F5 hareket kanıtı ve tanılama üzerinde üretim değişiklikleri yapıldı. Özel FSR4 otomatik pozlamada açık bir normal-ilerleme sorunu, kapalı vendor sınırları ve çalıştırılmamış fiziksel kabul koşulları sürüyor.

## Teslim dosyaları

- [Lemmylevni-1.03-NR-Dahil.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e5bf19e108d48191ade8599a0bae7d61_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — KUR ve NR dahil ana dağıtım.
- [Lemmylevni-1.03-Dogrulama.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-8c3b3f89e8cc8191a36b6160a2259358_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — komutlar, makbuzlar, denetim, kaynak kurtarma ve kabul durumu.
- [Lemmylevni-1.03-Uygulama-ve-Test-Raporu.md](https://chatgpt.com/library?file_id=libfile_fde3_f-5e8ad1af61788191a6746a8fc30cffb5_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — değişiklikler, sonuçlar ve kalan işler.
- [Lemmylevni-1.03-SHA256.txt](https://chatgpt.com/library?file_id=libfile_fde3_f-f76ea39617d481919e6721f8dd3ea43a_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — teslim dosyalarının SHA-256 değerleri.

| ZIP | Bayt | SHA-256 |
|---|---:|---|
| Ana dağıtım | 517881610 | `f9c607f2e757451d92c5ea6fbab2a7d97617f838e9608b6c98de5f43b5a31090` |
| Doğrulama | 17232752 | `5f297cc0e1c445473a084d3ab07a6b3c95c401a2ec33ae88b6c7ec8083bb5907` |

## Sabit kaynak ve geri yükleme

| Alan | Değer |
|---|---|
| Kaynak commit’i | `82267b8a0402b99c930b62a4b70336cfeccb5040` |
| Git ağacı | `5efd6ef8bf1f2701c0c9345b718e6df9afd56c4c` |
| Kanonik kaynak SHA-256 | `e87797f4686d0fbf6e14250a4d5fc5513bd6fef7aaf45bf3d6ece7303470fdfa` |
| Kaynak kapsamı | 9586 dosya, 494096593 bayt, 329 tam geçmiş commit’i |
| Önceki teslim tabanı | 1.02 — `11e61de0e013d894f4ff7e43965a00a2bd48b2df` |

[GitHub kaynak kurtarma kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/5e16e1d0b8cd4b05ef18faae39e0e6ca77f849ac/development/recovery-v103-20261126), `checkpoint/lemmylevni-1.03-20261126-82267b8` dalındadır. Kontrol commit’i `5e16e1d0b8cd4b05ef18faae39e0e6ca77f849ac`, önceki 1.02 kontrol ve teslim ağacını korur.

97 dosya GitHub’dan geri okunup bayt/SHA-256/Git blob kimliğiyle doğrulandı. Yalnız bu uzak baytlardaki 81 parçalı delta, bağımsız tam 1.02 tabanına uygulandı. Hedefe ait 1034 yeni Git nesnesi uygulamadan önce yoktu; alternates kullanılmadı. Uygulama, tekrar uygulama, strict fsck ve geri yüklenen kaynağın build kanonik hesabı geçti. Kurtarma yardımcılarının 22 koruma testi de geçti.

## Çalıştırılmış doğrulama

| Alan | Sonuç | Kapsam |
|---|---|---|
| Son R2 derlemesi | **7/7 rol geçti** | Core, NR, host, DXGI, D3D9, OpenGL32, Daniel carrier; Linux üzerinde Windows PE üretimi. Windows’ta çalıştırma sonucu değildir. |
| Son CPU iş akışı | **44/44 grup geçti** | Gerçek güncel komutlar; grup sayısı tekil test sayısı değildir. Derleme/test boyunca kaynak kimliği değişmedi. |
| Kaynak kurtarma | **Geçti** | Gerçek GitHub geri okuması ve uzak baytlarla bağımsız geri yükleme. |
| Fiziksel oyun matrisi | **102/102 NOT_RUN** | Windows/RX 9070 XT; 1.0/1.02/1.03 karşılaştırması ve üç oyun çalıştırılmadı. |
| K01–K14 | **14/14 UNMEASURED; NO_GO** | Stabil final kapıları ölçülmedi. |

Derleme/CPU sonucu için doğrulama arşivindeki `controls/final-build-execution.json`, `build/cpu/results.json` ve yedi rolün `build-result.json` dosyaları; geri yükleme için `source-recovery/github-checkpoint.json` esas alınır. ASan/UBSan ve yazılım Vulkan sonuçları kendi kapsamındadır; fiziksel oyun kabulü oluşturmaz.

## Son paket ve bağımsız denetim

Aşağıdaki sonuçlar aynı kaynak pinine ve yukarıdaki nihai ZIP’e bağlı gerçek makbuzlardan alındı.

| Alan | Sonuç |
|---|---|
| Paketleme çalıştırma sonucu | PASS — exit 0, kaynak değişmedi; 1414.774 saniye |
| Paket kimliği | a6a1fb15861aed6a94e8a7569eb98641eb889477ebcecd809e7259865282edb1; 1979 dosya; 860560996 bayt |
| Kurucu matrisi | 34 senaryo / 86 komut |
| x64 / x86 yaşam döngüsü | 9 / 5 komut |
| INI, bağımsız NR profili, özel model yolu ve ayar koruması | PASS — x64 4 ve x86 4 komut; upgrade/retry/rollback kayıtları aynı dosya hash'lerine bağlı |
| Bağımsız son ZIP / PE / ABI denetimi | PASS — gerçek ZIP, yedi PE rolü, mimari/ABI ve dosya kimlikleri |
| Denetlenen ZIP dosyaları / runtime yolları | 1979 / 1182 |

Kanıtlar: `controls/final-package-execution.json`, `package/delivery/delivery-receipt.json`, `controls/artifact-verification103.json`. Önceki sürüm veya ara paket sayıları bu alanlara taşınmaz. 1.02 yükseltme, geri alma ve yeniden uygulama; mevcut kalite/model/çözünürlük/pass/Reset Warm-up/Fast ayarlarıyla kullanıcı dosyalarının korunması, ilgili son makbuz kapsamında değerlendirilir.

## Açık işler ve ölçülmeyen sonuçlar

- **R03 — özel FSR4 AE:** Tek temporal history/exposure kaynağı, iki/üç farklı ve hâlâ yeniden gönderilebilir oyun listesinde normal akışta işlem reddi oluşturabilir. Güvensiz yazma reddedildiğinde D3D12 NGX üst girişi `NVSDK_NGX_Result_Fail` döndürüyor. **Bu yol için doğrulanmış gerçek-kare fallback’i yok.** Gerçek queue/Execute/replay sırasını taşıyan temporal tasarım hâlâ gerekiyor; bu yalnız fiziksel test eksikliği değildir.
- **R11 — soğuk açılış:** Kontrolümüzdeki hazırlık asenkron; NeuralHub 0.10.0-pre.1’in bazı compute hazırlığı ilk gerçek Present içinde kalıyor. Desteklenen model-ready/pre-open API bulunmadı. İlk Present’in kısa kalacağı doğrulanmadı.
- **R14 — cache/VRAM:** İki kullanılmayan workspace / 96 MiB sınırı ve eski kopyalar için ayrı 64 kaynak / 512 MiB karantina, kapalı vendor model cache’inin bütçesini yönetmiyor. Toplam fiziksel VRAM davranışı ölçülmedi; bu sınırlar kullanıcı kalitesini veya aktif yüksek çözünürlüklü kaynakları küçültme gerekçesi değildir.
- **Kaynak sözleşmeleri:** Bütün legacy renk/UI/exposure yolları ve kapalı SDK descriptor/private-queue içleri ortak gözlenmiş kanıta dönüşmedi. Bilinmeyen tüketim tamamlandı sayılmıyor; kapasite baskısında ilgili işlem reddedilebilir. Her ret başarılı gerçek-kare fallback’i değildir.
- **Fiziksel kabul:** FPS/frametime kazancı, ghosting, beklenmeyen tek-kare oranı, displayed generated-frame sayısı, normal Present gecikmesi, resize/alt-tab/fullscreen, TDR ve oyun başına 60 dakika koşu sonucu ölçülmedi. Kaynak/CPU başarısı bu alanları PASS yapmaz.

Ayrıntılı kapsam: doğrulama arşivindeki `release-docs/RAPOR-KAPSAMI.md`, `release-docs/KNOWN-LIMITATIONS.md`; fiziksel durum: `acceptance/physical-matrix/matrix.json` ve `acceptance/physical-matrix/acceptance.json`.

Ek ayar koruma bağları: [bağımsız son inceleme](final-artifact-settings103.json). Bu ek inceleme doğrulama ZIP’i oluşturulduktan sonra kaydedildi; ZIP değiştirilmedi.
