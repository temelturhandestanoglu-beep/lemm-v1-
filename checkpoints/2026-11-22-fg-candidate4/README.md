# Lemmylevni 2.2.0 candidate.4 — NR/FG doğrulama ve teslim kaydı

Ürün kaynak commit'i: `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`. Git ağacı: `d454aec155ef1e200e99d6bb75afc8e90ce25bb0`.
Bu GitHub kontrol noktasının dış commit kimliği ürün kaynak kimliğinden ayrıdır.
Önceki candidate.3 (`7b63c219e046db6ba07d78cfc6395f727526dff4`), arşivleri ve bütün önceki 2.2 düzeltmeleri korunmuştur.

## İndirilebilir teslim

| Dosya | Bayt | SHA-256 |
| --- | ---: | --- |
| [Tam paket](https://chatgpt.com/library?file_id=libfile_fde3_f-3899757fc36081918f6bca24a9d20990_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 345445080 | `c8f27c773b534bd4e7047ccd04762c9eefb6ce7d6426bcf8f23f9c9fe92f0e18` |
| [Tam çalışma kaynağı](https://chatgpt.com/library?file_id=libfile_fde3_f-ad1a6ca7983881918f44a41c94f1267f_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 476096529 | `edf6544b200ceb280e19e35502a6a78798743d10b31f87d47115caa0f2d54cce` |
| [Ham test kanıtları](https://chatgpt.com/library?file_id=libfile_fde3_f-1cbdaabd93708191bd0148675b988ccd_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 8860626 | `754f8ad150d4832bc13a762a68082b0d8424949c38dbd6d6672bf7f7dc3aa390` |
| [Türkçe doğrulama raporu](https://chatgpt.com/library?file_id=libfile_fde3_f-6a45fe853a248191b56fae03e87ee4df_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 11416 | `572720de762b7f3d72e5487e3c3b65b3659f1909e38857a9d6984aec2082b64f` |
| [Makine tarafından okunabilir teslim kaydı](https://chatgpt.com/library?file_id=libfile_fde3_f-ce1b252e74308191b8b187497438c485_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 13870 | `8302bd096c52dd65df0b863e1e77e2a35671498555ac17269c68f2428f8c50af` |
| [SHA-256 listesi](https://chatgpt.com/library?file_id=libfile_fde3_f-ecd66b646438819181a54fcbbe484677_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 551 | `464da58d69a87efe6e13fbdcc93e9b5f6120529b2938cb62d73f4ca1cce9c07e` |

## Kaynağı yeniden kurma

Tam-Kaynak ZIP'i bütün izlenen kaynak dosyalarını, bağımsız Git bundle'ını ve `restore.py` dosyasını içerir. Önceki bir paket gerekmez. Çevrimdışı geri yükleme, tam commit geçmişi, ağaç, bütün dosya içerikleri/kipleri ve strict fsck doğrulandı.

Buradaki `source-delta.bundle` daha küçük bir ek kontrol noktasıdır. Önkoşulu candidate.3 kaynak commit'i `7b63c219e046db6ba07d78cfc6395f727526dff4` olan bir Git deposudur; tek başına tam kaynak arşivinin yerine geçmez. `source-changes.patch`, bu tabandan son kaynağa olan ikili uyumlu farktır. Tam ürün kaynağı kimliği bundle içindedir; bu kontrol noktasının dış GitHub commit'ini ürün commit'i sanmayın.

## Kabul kapsamı

Bu performans turunda kullanılmayan derinlik yakalaması, native derinliğin yeniden açılması ve gereksiz istatistik işi, Daniel boşta tekrarlanan kapanış çağrıları ve kapatılan FSR özel zamanlama ayarının uygulanması düzeltildi. Önceki candidate.3 Vulkan/XeLL güvenlik düzeltmeleri ve özgün NeuralHub setup arşivi korunmuştur. Kontrollü işlem sayıları gerçek FPS veya gecikme ölçümü değildir; önceki BO2 yavaşlaması yeniden üretildi diye gösterilmez.

Altı Windows PE çapraz derlemesi, tam CPU iş akışı, gerçek candidate.3 → candidate.4 kurucu dosya işlemleri ve kaynak/paket kimlikleri ayrı kayıtlardadır. Son bağımsız incelemede açık kritik veya önemli bulgu yoktur. Candidate.2 ve candidate.3 teslimlerindeki eski matrisler bu yeni adayda yeniden çalıştırılmış sayılmaz.

Gerçek Windows oyunu, fiziksel GPU, özel Daniel host/model, gecikme, FPS, 1% low ve görüntü kalitesi bu teslimde çalıştırılmış veya ölçülmüş değildir. Candidate etiketi korunur; her oyunda kusursuz çalışma iddiası yoktur. Kapalı üçüncü taraf kaynakları veya kayıp özgün özel 2.1 deposunun tamamı elde edilmiş sayılmaz.
