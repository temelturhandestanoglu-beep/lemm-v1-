# Lemmylevni 2.2.0 candidate.2 — FG doğrulama ve teslim kaydı

Ürün kaynak commit'i: `147dd9101bccd6fd0db750daa4756446e915b0e2`. Git ağacı: `4dc9af38012d2b80c1ab144510f014e6ad6fcfd8`.
Bu GitHub kontrol noktasının dış commit kimliği ürün kaynak kimliğinden ayrıdır.
Önceki candidate.1 (`6746634143d6690866a6d5a352a854d1686fe65a`) ve sonraki geri alma düzeltmesi (`87b0117996af4d554af94d0f34100e7b149f07fc`) korunmuştur.

## İndirilebilir teslim

| Dosya | Bayt | SHA-256 |
| --- | ---: | --- |
| [Tam paket](https://chatgpt.com/library?file_id=libfile_fde3_f-7196baad7a688191bb1d79114b048390_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 345422630 | `086fd64c01cc227e091b93c9723cfbab8eca47b41ebdfbcc82926e16e496b9cd` |
| [Tam çalışma kaynağı](https://chatgpt.com/library?file_id=libfile_fde3_f-0a5edc08c2988191bfaad63a094c5c16_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 475879226 | `d3fc6726b31fce93ed1150b7b7a96de04cc5c7cce15d11de91027e04b015258e` |
| [Ham test kanıtları](https://chatgpt.com/library?file_id=libfile_fde3_f-4e23fec22d348191b4820e962a4c4cd0_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 11530779 | `403df06c8259483ee88259419ae23117bffe87193e9abd84e942dcff0caccb2b` |
| [Türkçe doğrulama raporu](https://chatgpt.com/library?file_id=libfile_fde3_f-a18ad083f9648191b1cb38a15a00daa2_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 10711 | `ac29f2c0290612377905dbd05ec4b944fdb58ba57432ac74b06ee394b4d6b3d8` |
| [Makine tarafından okunabilir teslim kaydı](https://chatgpt.com/library?file_id=libfile_fde3_f-a9e2732c397c8191be5e009b8bf54dde_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 34449 | `dccf0df5caf3aba9cf14b9738fa0f357c50fa14c84784273dd455b534f58528d` |
| [SHA-256 listesi](https://chatgpt.com/library?file_id=libfile_fde3_f-45c670882fa88191979d42690b6ad8d5_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) | 551 | `9bfa96ddb10644c48874e252c613ac4bafe6a3b3c7ee211eea924e204dc0dddd` |

## Kaynağı yeniden kurma

Tam-Kaynak ZIP'i bütün izlenen kaynak dosyalarını, bağımsız Git bundle'ını ve `restore.py` dosyasını içerir. Önceki bir paket gerekmez. Çevrimdışı geri yükleme, tam commit geçmişi, ağaç, bütün dosya içerikleri/kipleri ve strict fsck doğrulandı.

Buradaki `source-delta.bundle` daha küçük bir ek kontrol noktasıdır. Önkoşulu candidate.1 kaynak commit'i `6746634143d6690866a6d5a352a854d1686fe65a` olan bir Git deposudur; tek başına tam kaynak arşivinin yerine geçmez. `source-changes.patch`, bu tabandan son kaynağa olan ikili uyumlu farktır. Tam ürün kaynağı kimliği bundle içindedir; bu kontrol noktasının dış GitHub commit'ini ürün commit'i sanmayın.

## Kabul kapsamı

ANR/Daniel kare kimliği, HDR/biçim geçişi ve geri çağrı sahipliği; XeFG kapatma, yeniden etkinleştirme ve sayaç sahipliği; beklemeyen sunumda isteğe bağlı menü; deneysel OpenGL çocuk sunumunun GPU/kılavuz ömrü düzeltildi. Özgün NeuralHub setup arşivi değişmeden ayrı ek olarak paketlendi.

Altı Windows PE çapraz derlemesi, tam CPU iş akışı, 1.6.4 / 2.1 recovery.1 / 2.2 candidate.1 tabanlarında gerçek kurucu dosya işlemleri ve kaynak/paket kimlikleri ayrı kayıtlardadır. Son bağımsız incelemede açık kritik veya önemli bulgu yoktur.

Gerçek Windows oyunu, fiziksel GPU, özel Daniel host/model, gecikme, FPS, 1% low ve görüntü kalitesi bu teslimde çalıştırılmış veya ölçülmüş değildir. Candidate etiketi korunur; her oyunda kusursuz çalışma iddiası yoktur. Kapalı üçüncü taraf kaynakları veya kayıp özgün özel 2.1 deposunun tamamı elde edilmiş sayılmaz.
