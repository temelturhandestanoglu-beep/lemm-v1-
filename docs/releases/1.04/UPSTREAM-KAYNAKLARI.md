# 1.04 upstream kaynak denetimi

| Kaynak | Commit / kapsam | Yerel karar |
| --- | --- | --- |
| OptiScaler | b7b07d2d19ba1b19fab07f6189d239dd49ea4552 — XeFG partial initialization cleanup | Mevcut failed-destroy retention korunarak eksik acquire sahipliği ve null create denetimi düzeltildi. |
| OptiScaler | 6b4933f940d9a3330fcd6b9d208c6563f1e0e2f9 — proxy/native owned COM transfer | Mevcut doğru IFG helper korundu; factory ve swapchain çağrı yerleri tamamlandı. |
| OptiScaler | 880c796abedb0ac3ae14d7346c7e3f8f97d71042 — XeLL fake-success rejection | Başarısız create dönüşünün yerelde doğru olduğu doğrulandı; retained module/export readiness eksikleri kapatıldı. |
| OptiScaler | 14f8e39ad706a0bac865744a0a7174718d42b7e4 — ReShade original device | Yayınlanmış unwrap IID ve owned QI ömrü yerel XeLL yoluna uygulandı. |
| TheAutomatic/dlss-5-amd-project | 7c5ea570bc2ecb746a2199dd664af652a9637082 — duplicate ASI hooks | ASI takeover koşulları bu ağaçta yok. Yerel queue/list forwarding kimliği doğrudan düzeltildi. |
| TheAutomatic/DLSSNR-AMD | c7e8665ff22d56b11e3ddb295814b7eb6730e352 — adaptive ACO push | Bu MIT snapshot karşılaştırıldı. Mevcut adaptive layout korunup yerel eksik validation/retry tamamlandı. |
| mochizuki0323/DLSSNR-AMD | GitLab docs/ARCHITECTURE.md, 8c2cadd14c67bac12c5a24430f565d48987560ce | Unsafe recording durumlarında split yapmama ilkesi; public queue/recording sınırları. |

Resmi commit adresleri:

- https://github.com/optiscaler/OptiScaler/commit/b7b07d2d19ba1b19fab07f6189d239dd49ea4552
- https://github.com/optiscaler/OptiScaler/commit/6b4933f940d9a3330fcd6b9d208c6563f1e0e2f9
- https://github.com/optiscaler/OptiScaler/commit/880c796abedb0ac3ae14d7346c7e3f8f97d71042
- https://github.com/optiscaler/OptiScaler/commit/14f8e39ad706a0bac865744a0a7174718d42b7e4
- https://github.com/TheAutomatic/dlss-5-amd-project/commit/7c5ea570bc2ecb746a2199dd664af652a9637082
- https://github.com/TheAutomatic/DLSSNR-AMD/commit/c7e8665ff22d56b11e3ddb295814b7eb6730e352
- https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/8c2cadd14c67bac12c5a24430f565d48987560ce/docs/ARCHITECTURE.md

TheAutomatic/DLSSNR-AMD dalındaki LICENSE dosyası 0702a2a5b2ed7fb7f787ad3fdb558cf535324611 ile PolyForm Noncommercial olarak değiştirilmiştir. Sonraki dalın bütün dosyaları MIT sayılmadı ve toplu içe aktarılmadı. Yereldeki third_party/mochizuki MIT tabanı ve GPL OptiScaler bileşen sınırları korundu.

D3D12 kayıt/Reset/fence sözleşmesi için Microsoft kaynakları:

- https://learn.microsoft.com/en-us/windows/win32/direct3d12/recording-command-lists-and-bundles
- https://learn.microsoft.com/en-us/windows/win32/direct3d12/creating-a-basic-direct3d-12-component

Komut listesinin Reset yapılabilmesi allocator veya kaynakların GPU tarafından tüketilmesinin bittiği anlamına gelmez. Derleme, controlled native boundary ve gerçek GPU kabulü raporda ayrı tutulur.
