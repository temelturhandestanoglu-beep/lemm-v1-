# Lemmylevni 2.3.1 — normal tam paket

**NORMAL TAM PAKET TESLİM EDİLDİ.** 22 Kasım 2026 tarihli 2.3.1 tam ürün, kaynak arşivi, doğrulama kayıtları, sürüm raporu, sürüm manifesti ve SHA-256 listesi kaydedildi. Bu kayıt özel depoda teslim ve kaynak kurtarma checkpoint'idir; GitHub Releases yayını veya etiketi oluşturmaz.

## Kaynak kimliği

- Kaynak commit: `53b9e562554b82da8e551e7a71b0ae05b99b976a`.
- Kaynak tree: `c26ee73dcf67b2d20de9356eb320fff51bc490fc`.
- Doğrudan kaynak ebeveyni: `a0674f5098cbf20cd5b397abcad5d9c543c1c973`.
- Önceki kaynak checkpoint'i: `a1b416d11b4a831ac8183fae0557df8a4171090e`.
- `source-after-23.bundle` önceki checkpoint ile aynı 74522 bayttır; SHA-256: `a4e486444ce00d027180c71fbcca106c2a56a02213d681bfadf3d4551e3804f5`.

## Teslim dosyaları

Aşağıdaki adlar ve bağlantılar `DELIVERY-RECEIPT.json` içindeki gerçek kayıtlarıdır. Altı dosyanın kayıt sürümü `0` ve metadata durumu başarılıdır. SHA listesinin depodaki adı `SHA256SUMS.txt`, kayıt sistemindeki otomatik adı ise aşağıdaki tabloda aynen korunmuştur.

| Dosya | Bayt | SHA-256 |
|---|---:|---|
| [Lemmylevni-2.3.1-final.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-d0cd1b73d10081918d01d34a728743b1_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 347284192 | `e64bfb5a10e6c6c5aae0b528ce7d4463093fa1a7b6ef02eda9e31f9fdc7d4dde` |
| [Lemmylevni-2.3.1-Surum-Raporu.md](https://chatgpt.com/library?file_id=libfile_fde3_f-daba371b4574819183036c7f055c43f2_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 12700 | `dfecbe3dedc31d42878e61b879cdec06c4d3eccfe1bb97c786bcda409dd3504e` |
| [Lemmylevni-2.3.1-final-Kaynak.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-5c726c875f6c8191a9f7fe5f6fc1d1ac_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 476652992 | `970e8122f9e89517f29fe9df33c76b93ab5b0aeca9d4722adcce80e4bc54e94c` |
| [Lemmylevni-2.3.1-Dogrulama-Kayitlari.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-a76d151ed6b08191a2f993681c8d6f73_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 5779004 | `25b94afd878c995e4bd66a13f99d90586da5d24ff9ecd940b4c23f3dc42cacd2` |
| [Lemmylevni-2.3.1-RELEASE-MANIFEST.json](https://chatgpt.com/library?file_id=libfile_fde3_f-5f6d6d09a06481919ccd5120b0bb323e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 6934 | `ccf42359afc6ad40fc4a5d52e397d3ec9c03c345c470facc93dff9c9a0de9d4d` |
| [SHA256SUMS(20261122-200304).txt](https://chatgpt.com/library?file_id=libfile_fde3_f-4324e4d0bc708191a2ed5778ee0e8908_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 504 | `32348f1167a0ad2289dfef8755599c3031fc565f46b809b159507efe1bce7e5c` |

## Tamamlanan doğrulamalar

| Alan | Sonuç ve kapsam |
|---|---|
| Windows hedefleri | 6/6 taze çapraz derleme; Linux üzerinde Windows PE çıktıları üretildi. |
| CPU iş akışı | 33/33 grup geçti. |
| Temizleme ve sahiplik vakaları | 16 buffer + 26 ProductRuntime = 42 benzersiz vaka; tekrar koşuları toplama eklenmedi. |
| Mutasyonlar | 6/6 hata yakalandı; 42 vaka sayısından ayrıdır. |
| 2.3.0 üstünden kurucu matrisi | 34 tanımlı, 30 uygulanabilir ve geçti, 4 uygulanamaz; 82 gerçek PowerShell komutu. |
| 2.2 candidate.4 üstünden kurucu matrisi | 34 tanımlı, 30 uygulanabilir ve geçti, 4 uygulanamaz; 82 gerçek PowerShell komutu. |
| Ürün arşivi | 2212 dosya; CRC, güvenli arşiv yolları ve mühürlü envanter doğrulandı. |
| Kaynak kurtarma | Bağımsız geri yüklemede 8776/8776 izlenen dosya, commit/tree ve temiz çalışma ağacı doğrulandı. |
| Son teslim doğrulaması | Manifest, SHA listesi, zorunlu kanıt kayıtları ve doğrulama ZIP'i geçti. |

Kurucu matrisleri Linux PowerShell 7 üzerinde gerçek paket dosyaları ve çalıştırılmamış sentetik oyun PE'leriyle yürütüldü. `physical_gpu_tested=false` ve `windows_game_tested=false`: bu kayıt fiziksel GPU, oyun içi Windows çalıştırması veya ölçülmüş FPS kazancı iddiası taşımaz. ASan/UBSan kapsamı NR buffer harness ve mevcut enstrümante gruplardır; ProductRuntime harness deterministik Vulkan sahiplik sayacı kullanır.

## Kanıtlar ve kurtarma

- `Lemmylevni-2.3.1-Surum-Raporu.md` ve `Lemmylevni-2.3.1-RELEASE-MANIFEST.json`: değişiklikler, paket ve test kapsamı.
- `DELIVERY-RECEIPT.json`: altı gerçek teslim bağlantısı, dosya adları, kimlikleri, boyutları ve özetleri.
- `assembly-phase.json`, `install-23/results.json`, `install-c4/results.json`, `final-audit/final-audit.json`, `final-deliverables-verification.json`: son paketleme, kurucu ve bağımsız dosya doğrulamaları.
- Önceden kaydedilen `build-phase.json`, `cpu-results.json`, `source-proof/source-verification.json`, `ancestry.json`, `RESTORE.md` ve kaynak bundle'ı korunmuştur.
- `SOURCE-CHECKPOINT.json` ile `REMOTE-BASE-VERIFICATION.json` önceki kaynak aşamasının tarihsel kayıtlarıdır; içlerindeki bekleyen teslim durumu bu son teslimi tanımlamaz. Güncel teslim durumu bu README ve son teslim kayıtlarındadır.

Bu ekcommit yalnız `development/2.3.1/final/` içindeki belgeleri ve doğrulama kayıtlarını günceller. Büyük ürün/model arşivleri yeniden depoya yüklenmez. İş akışı başlatılmadı; kaynak, ürün ve teslim dosyaları değiştirilmedi.
