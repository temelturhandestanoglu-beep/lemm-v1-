# R6 kaynak-sunumu kapsamı: arşivlenmiş başarılı koşu

- Ürün başlığı: candidate.4 commit ed158614d479f67b24c8f9bcde73ad9cef3f46fd (ayrı ürün geçmişidir).
- Denetim kaynak/workflow HEAD: 1a1335bb0d3e7889048d1d26cc2031e9b98526f0.
- Denetim PR #9: https://github.com/temelturhandestanoglu-beep/lemm-v1-/pull/9 (draft, birleştirilmedi).
- İlk CI: https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45028934700 / job 137227992300. Python denetimi geçti ama GitHub artifact storage quota dolduğu için upload-artifact failed. Ham log Actions tarafında saklı; tam başarı diye sayılmaz.
- İkinci CI: https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45029007020 / job 137228214770, completed/success, exit 0. Artifact yüklemesi çıkarıldı; stdout JSON ve SHA iş günlüğüne yazıldı.
- Dosya R6-STATIC-EVIDENCE.json: **CI stdout'undan aynen ayrıştırılmış 1999 UTF-8 bayt**, tam JSON SHA-256 5c40d127aa246d11870c2a16f695f731b32e9c43cc8a61792fb1916b830557d6 (CI sha256sum satırından).
- Dosya R6-WINDOWS-NO-UBUNTU-job.log: tam başarılı Ubuntu Actions job log içeriği. İsmi yanlış anlaşılmasın: R6 *Windows veya GPU koşusu değildir*, Ubuntu statik kaynak denetimidir.
- Başarılı denetim: 23 unified diff hunk, candidate4 header hash 85b174e26dda6530c8ead6a7dfa8c31c0c7bd257ea2a3993352aa884c684de2d, 5/5 kasıtlı sözleşme mutasyonu reddi. Sonuç **BLOCKED_PRODUCTION_COVERAGE_UNVERIFIED**; üretimde başarı ilan edilmedi.

Kapsam: OptiScaler/dlssnr/amd/Dx12SceneDepth.h (candidate.4 patch ile kaynak kimliği sabit), OptiScaler/hooks/D3D12_Hooks.cpp ve OptiScaler/dlssnr/submission/SubmissionHooks.h. Gerçek oyuna ait her command list için kullanım izni ya da son iş teslimi/fence atfı kanıtlanmadı. R3 yamasını veya R5 test protokolünü otomatik birleştirme. Fiziksel Windows 11, RX 9070 XT, değiştirilmemiş NeuralHub host/model ve ekranda gerçek ara kare kabulü hâlâ açık. Bu checkpoint yalnız metin denetim kanıtıdır; binary/model/kurucu yoktur.

İlgili fakat **ayrı aktif geliştirme dalına ait** 45020601165 Windows native depth denemesinde iki doğrulama FAIL gördü: D3D12 komut listesi fence ilerlememişken yeniden çalıştırılma debug hatası ve unknown selected-source miss sonrası eski tazelik. Bunlar 45019760279 önceki Windows başarısını geçersiz kılmak yerine aynı dalın yeni revizyonunda açık regresyon olarak ele alınmalıdır. Bu denetim o başka çalışma ağacına dokunmadı.
