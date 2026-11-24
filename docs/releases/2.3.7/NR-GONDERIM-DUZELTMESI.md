# Daniel NR başlangıç ve gönderim yolu

2.3.7, 2.3.6'da kullanılan özel Daniel FFX kopya yolunu, host'un native komut
nesnesi sahipliğini ve ilk Present kuyruk keşfini korur. Daniel NR, kare üretimi
sağlayıcısı farklı seçiliyken de oturum başında kendi kuyruk ilişkisine erişir.
Kuyruk ilişkilendirmesi swapchain ile aynı aygıta ait DIRECT kuyruğu gerektirir.

Kullanıcıya ait Daniel INI, model kayıtları ve `DataPath` / `RuntimePath`
yedeklenip korunur. Önceki kurulum 0.10 host ile çalışıyorsa
`Ekler/NeuralHub-NR` içindeki model kaynağı bir daha içe aktarılmaz.
Model ve host sürümleri için `DANIEL-KURULUM.md` dosyasına bakın.
