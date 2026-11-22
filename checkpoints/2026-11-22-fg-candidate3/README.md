# Lemmylevni 2.2.0 candidate.3 — NR/FG doğrulama ve teslim kaydı

Ürün kaynak commit'i: `7b63c219e046db6ba07d78cfc6395f727526dff4`. Git ağacı: `8eb9e893bdf0369efb15f8cfcdcd17d24ae9121e`.
Bu GitHub kontrol noktasının dış commit kimliği ürün kaynak kimliğinden ayrıdır.
Önceki candidate.2 (`147dd9101bccd6fd0db750daa4756446e915b0e2`), arşivleri ve bütün önceki 2.2 düzeltmeleri korunmuştur.

## İndirilebilir teslim

| Dosya | Bayt | SHA-256 |
| --- | ---: | --- |
| [Tam paket](https://chatgpt.com/library?file_id=libfile_fde3_f-40efe0301b448191be9bd172dd6fd7ee_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 345433706 | `f67c7edad396683288d700fb44a9218f3cd75709a7e3d6d5731f0dba9f0dce08` |
| [Tam çalışma kaynağı](https://chatgpt.com/library?file_id=libfile_fde3_f-905e52eedb588191bf36c5c481be967d_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 475980122 | `c6942ff41d3325c487ddabac08a224024382d23e141553d8072f4044565412d2` |
| [Ham test kanıtları](https://chatgpt.com/library?file_id=libfile_fde3_f-3808c2b5ecb481918821066395d37ff2_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 7014726 | `032b4549a46879ac490e4eaa13afd95ed6320df8091cc6cfb2558cc1f6d82203` |
| [Türkçe doğrulama raporu](https://chatgpt.com/library?file_id=libfile_fde3_f-9c76b115cd108191a86139a35919b3ec_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 10739 | `fe46b7bfe35295423be649f9101ca9e52e66bb2420d9085dcfbaba3a1af09833` |
| [Makine tarafından okunabilir teslim kaydı](https://chatgpt.com/library?file_id=libfile_fde3_f-0a1ea52443ac8191bc9ad881ae95aee6_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 13059 | `06c1c51cd547ffe78052c98a73d349f9d58d2b84257ae1b6af9e365ed97c4d38` |
| [SHA-256 listesi](https://chatgpt.com/library?file_id=libfile_fde3_f-fa44b67d20f0819196444e948659ca87_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 551 | `9570e91ee88e7ef980a6305ab65bd19520f54377c83c78c5ed610c113ce3d361` |

## Kaynağı yeniden kurma

Tam-Kaynak ZIP'i bütün izlenen kaynak dosyalarını, bağımsız Git bundle'ını ve `restore.py` dosyasını içerir. Önceki bir paket gerekmez. Çevrimdışı geri yükleme, tam commit geçmişi, ağaç, bütün dosya içerikleri/kipleri ve strict fsck doğrulandı.

Buradaki `source-delta.bundle` daha küçük bir ek kontrol noktasıdır. Önkoşulu candidate.2 kaynak commit'i `147dd9101bccd6fd0db750daa4756446e915b0e2` olan bir Git deposudur; tek başına tam kaynak arşivinin yerine geçmez. `source-changes.patch`, bu tabandan son kaynağa olan ikili uyumlu farktır. Tam ürün kaynağı kimliği bundle içindedir; bu kontrol noktasının dış GitHub commit'ini ürün commit'i sanmayın.

## Kabul kapsamı

Ek hata turunda deneysel Vulkan çocuk/ebeveyn GPU kaynak ömrü ve ortak kılavuz sahipliği, native ANR Vulkan kontrol reddi/geri çağrı kabulü ve sıradan/özel XeLL başarısız kapanış sahipliği düzeltildi. Önceki candidate.2 değişiklikleri ve özgün NeuralHub setup arşivi korunmuştur. Vulkan köprü karantinasının süreç kapsamı ve native hata sonucunun oyun tarafından ele alınması açık sınırlar olarak belgelenmiştir.

Altı Windows PE çapraz derlemesi, tam CPU iş akışı, gerçek candidate.2 → candidate.3 kurucu dosya işlemleri ve kaynak/paket kimlikleri ayrı kayıtlardadır. Son bağımsız incelemede açık kritik veya önemli bulgu yoktur. Candidate.2’nin eski üç tabanlı matrisleri bu yeni adayda yeniden çalıştırılmış sayılmaz.

Gerçek Windows oyunu, fiziksel GPU, özel Daniel host/model, gecikme, FPS, 1% low ve görüntü kalitesi bu teslimde çalıştırılmış veya ölçülmüş değildir. Candidate etiketi korunur; her oyunda kusursuz çalışma iddiası yoktur. Kapalı üçüncü taraf kaynakları veya kayıp özgün özel 2.1 deposunun tamamı elde edilmiş sayılmaz.
