# Lemmylevni 2.3.8.2 kaynak ve paket kimliği

`SOURCE_REVISION.txt` üretilen paketin tam Git commit kimliğini gösterir.
`evidence/2.3.8.2/source-manifest.json` aynı temiz commit'in dosya envanteridir.
`BUILD-INFO.json` kaynak, derleme, kurucu, sabit 2.3.1 montaj tabanı ve üçüncü
taraf bileşenlerini bağlar. Bu belge ürün commit'i veya başarılı derleme
makbuzu yerine geçmez.

Paket tarifi `packaging/v2382` dizinindedir. Kaynak yedeği, özel GitHub
deposu `temelturhandestanoglu-beep/lemm-v1-` içinde tam kurtarma zinciriyle
saklanır. Ürün commit'i ile kurtarma/CI denetim commit'i ayrı kimliklerdir.
Kurtarma denetimleri ürün dosyalarını değiştiremez. Tam kurulum ZIP'i ayrı
teslim edilir.

Son temiz ürün commit'ine bağlanan denetim kapsülünde
`development/recovery-v2382/source.json` ürün commit'ini, Git ağacını,
tam dosya envanteri özetini ve delta bundle'ın kimliğini taşır.
`development/recovery-v2382/parts/part-*.b64` dosyaları bu bundle'ın
en çok 64 KiB boyutundaki parçalarının base64 gösterimleridir; kodlanmış ve çözülmüş baytların
uzunlukları ile SHA-256 özetleri ayrı ayrı doğrulanır. Parçalar ve
`source.json` aynı denetim commit'inde korunmalıdır.

Delta, `db4365a4acaaeae8f4da425e7565c6e4b5c79420` ürün tabanına bağlıdır;
tek başına bağımsız bir depo veya çevrimdışı kaynak ZIP'i değildir.
Geri yükleme için aşağıdaki sabit GitHub girdileri de korunur:

| Girdi | Değişmez denetim commit'i ve içerik |
| --- | --- |
| İlk kaynak checkpoint'i | `a79971b5e654a4d610a8d8d543d9df48003cfd86` |
| FPS kaynak geri yükleme girdileri | `d1e92e277a69722e67c3a6d6f1be4d0256078ce6`, `development/fps-priority` |
| 2.3.7, ayarlar ve 2.3.8 kaynak zinciri | `68cb4fdde722944b765e97f220c0ce773e754125`, `checkpoints/2026-11-24-v237-final`, `checkpoints/2026-11-24-v237-daniel-settings`, `checkpoints/2026-11-24-v238-integrated` |

CI iş akışı bu girdileri sabit commit'lerinden alır. Denetim kapsülündeki
`pipeline.py` girdi kimliklerini doğrular; `advance.py` zinciri ve son
delta'yı uygular. Kabul için bundle
doğrulaması, ürün commit'i ve ağacı, bütün izlenen dosyaların baytları ve
modları, kanonik envanter özeti ve `git fsck --full --strict` başarılı
olmalıdır. `source-restore.json` geri yüklemeyi, `source-after-build.json`
derleme sonrasında aynı kaynak kimliğinin korunduğunu kaydeder.

Son denetim commit'i ve CI çalışmasının kimlikleri teslim raporunda
belirtilir. Rapor, bu kimlikleri `source.json` içindeki ürün commit'i,
envanter ve delta SHA-256 değerleriyle; tam kurulum ZIP'inin SHA-256 değeri
ve `delivery-receipt.json` ile bağlar. Kaynak yedeğinin kabulü, bu kayıtlar
oluşup doğrulanmadan tamamlanmış sayılmaz.

Yükseltme girdisi, tam 2.3.8.1 NR Dahil teslimidir. Kaynağı
`b3327ed3adf1a177d1e7f2fe4b363a048979b1f5`, kanonik kaynak özeti
`29846929118affebf3cb67f14c7f48d88f383a286900a0af7bf428ac411fb82d` olarak
sabitlenmiştir. Önceki paketin bütün mühürleri `recipe.py` içinde bulunur.
2.3.1 arşivi montaj tabanıdır; geri alma testi 2.3.8.1'e yapılır.

NVIDIA model ve lisans dosyaları bu doğrulanmış 2.3.8.1 teslimindeki
`Ekler/NeuralHub-NR` klasöründen veya özgün sabit dağıtım kaynağından
alınabilir. Önce tam önceki paket, ardından her dosyanın boyutu ve SHA-256
değeri doğrulanır; kopyalar yeniden denetlenir. Model sürümü değiştirilmez.

Tarihsel `packaging/v2381` profili ve eski doğrulama makbuzları kendi kaynak
kimliğinde kalır. 2.3.8.1'in yedi derlemesi, CPU grupları ve PowerShell
sonuçları 2.3.8.2 için başarılı ölçüm olarak kullanılmaz.
