# Lemmylevni 2.3.8.1 kaynak ve paket kimliği

`SOURCE_REVISION.txt` ürünün tam Git commit kimliğini gösterir.
`evidence/2.3.8.1/source-manifest.json`, dondurulmuş kaynak envanteridir.
`BUILD-INFO.json` derleme ve kurucu kaynak bağlarını, sabit 2.3.1 montaj
tabanını ve üçüncü taraf bileşenlerinin kökenini kaydeder.

Paket tarifi `packaging/v2381` dizinindedir. Sabit kaynak commit'iyle
`recipe.py source` komutu Git bundle ve `restore.py` doğrulayıcısı içeren
kaynak arşivi üretir. Arşiv README'si boş dizine çevrimdışı geri yükleme
adımlarını açıklar. Artımlı kaynak yedekleri için teslim kaydında
belirtilen taban revizyonu ve bundle zinciri gerekir.

`Tarihsel/2.3.1` önceki paket kayıtlarını içerir. Bağımsız 2.3.8 yükseltme
girdisinin kimliği dış teslim makbuzunda bulunur. Arşivdeki Daniel modelinin
yayın bilgileri `Ekler/NeuralHub-NR` dizinindedir.
