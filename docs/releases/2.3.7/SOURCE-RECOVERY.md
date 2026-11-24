# 2.3.7 kaynak ve paket kimliği

`SOURCE_REVISION.txt` gerçek tam Git commit kimliğini gösterir.
`evidence/2.3.7/source-manifest.json` kaynak dosyalarının SHA-256 envanteridir.
`BUILD-INFO.json` derleme ve kurucu kaynak kayıtlarını, mevcut üçüncü taraf
bileşenleri ve 2.3.1 paket tabanının kökenini içerir.

Tam kaynak arşivi paketle aynı commit, ağaç ve dosya envanterini taşıyan Git
bundle ile dağıtılır. Arşiv içindeki `restore.py` boş bir dizine çevrimdışı
geri yükleme ve kimlik denetimi yapar. Arşivin README dosyası komutları açıklar.

`Tarihsel/2.3.1` ve önceki kanıt dizinleri tarihsel kayıtları taşır. Daniel
modeli için özgün yayın kaynağı ve bildirimler `Ekler/NeuralHub-NR`
klasöründedir. Paket tarifi `packaging/v237` altındadır.
