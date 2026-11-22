# 2.2 final geliştirme ara kaydı

Bu dosyalar tamamlanmış sürüm değildir. Mustafa’nın seçtiği F5 maliyeti, NR bellek toparlanması ve sahne koruması işleri sürmektedir. Kaynak değişikliklerinin kaybolmaması için C4 sonrasındaki Git geçmişi ayrı bir bundle olarak korunmuştur.

`source-after-c4.bundle`, `96cde5f2d40b96c1190a2b6cfa99ee3c98d994aa` noktasına kadar altı yerel commit’i içerir. Ön koşulu C4 `ed158614d479f67b24c8f9bcde73ad9cef3f46fd` ve onun tam geçmişidir. Tek başına tam kaynak arşivi değildir. [Doğrulanmış C4 tam kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-ad1a6ca7983881918f44a41c94f1267f_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) içindeki `restore.py` önce kullanılmalıdır.

Kurtarılan depoda bundle için `git bundle verify /tam/yol/source-after-c4.bundle`, ardından `git fetch /tam/yol/source-after-c4.bundle HEAD:refs/heads/restore-final22-progress` çalıştırılabilir. Bu işlem mevcut dalı değiştirmez. İncelemek için oluşturulan dala geçilir.

F5 görev incelemesi onaylandı. NR uygulamasının ilk bağımsız incelemesinde, başka anahtarın bütçeden reddedilmesinin önceki tükenmiş OOM beklemesini silebildiği bulundu; düzeltme sürüyor. Pozlama ve native D3D12 derinlik yaşam döngüsü düzeltmeleri, son derleme ve kurulum kabulü henüz tamamlanmadı. Bu kayıttan final paket, fiziksel GPU, oyun FPS’si veya özel Daniel hostu başarısı çıkarılamaz.
