# RX 9070 XT · Birden çok oyun kaydının birlikte denetimi

**Eldeki sekiz test yapay veri kullanıyor.** [Betik](campaign.py) çevrimdışı dosya okur. Oyunu, ekran kartını, sıra derinliğini, FG, VSync veya hız ayarlarını değiştirmez. Ölçüm kaydetmez. Hiçbir sonuçta doğrulanmış sürüm işareti üretmez.

Önceki [ters sıralı ölçüm düzeni](../izlek/donanim/KARSILASTIRMA.md) ve [tek koşul denetimi](../timing/README.md) aynen yürürlükte. Birden çok sahne, çözünürlük ve model birlikte sınanırken tek kayıttan anlaşılamayan üç sorun var.

- İki başarılı satır farklı V4 ikililerinden gelmiş olabilir. Aday adı, V3 ve V4 ikili özetleri, aygıt, sürücü, temel derleme, makine, kuyruk ve gecikme ayarları, ölçüm yöntemi ve güç tüm deneylerde aynı olmalı. Bir dosyada ölçülen V4 başka dosyadaki V4 ile birleştirilmez.
- Başarısız bir sahne atlanmış veya aynı ölçüm farklı sahnelerde kullanılmış olabilir. Önceden ayrılan plandaki her deney için dosya çifti gerekir ve her ölçümün kimliği tüm çalışmada yalnız bir kez kullanılabilir.
- Ölçüt sayısı sahne sayısıyla artıyor. Her sahne için ilk taramayı koruyup aynı tek taraflı medyan sınırını tüm deneylerdeki toplam ölçüt sayısıyla tekrar hesaplıyoruz. Her koşul 16 ölçüt içeriyor. İki koşulun 32 sınırı için dokuz blok yetmez. Bu durumda ortak sonuç belirsiz kalır. Tek bir ters yönde fark bile varsa kayıt olumsuzdur. Gözlenen en büyük kayıp, koşul, tur ve karşılaştırılan iki bölüm birlikte saklanır.

## Girdiler

1. Ölçümlerden önce çalışmanın koşullarını listeleyin. `plan.json` dosyası sıralı bir JSON dizisi. Her eleman [tek koşul bildirimindeki](../izlek/donanim/crosscheck.py) tüm alanları içerir. Sadece sonuçtan hesaplanan `trace_sha256` dışarıda kalır. Planın özgün halini ayrı kaydedin. Betik oluşturma zamanını veya aygıtın gerçekten kullanıldığını kanıtlayamaz.
2. Aynı klasörde sıra numaralı `001.json`, `001.csv`, `002.json`, `002.csv` çiftleri bulunur. JSON bu kez iz özetini de içerir. Her CSV önceki ters sıralı şemayı kullanır. Deney dizininde başka JSON veya CSV bulunmamalı. Aynı ayarlardaki tekrarları yeni dosyalara bölmeden bloklara ekleyin.
3. Her güç ve sabit ayar grubu ayrı planda çalışır. Oyun, oyun sürümü, sahne, model ve çözünürlük birleşimi bir deney tanımlar. Farklı doğal temel hızlar ayrı sahneler olabilir. Ayar değiştirerek ölçüm üretmeyin.

~~~sh
python3 -B test_campaign.py
python3 -B campaign.py "$KAYIT_KLASORU" > "$RAPOR_YOLU"
~~~

Raporu girdi klasörünün dışında saklayın. `adverse_sample` kayıp, `inconclusive` belirsizlik, `no_loss_observed_in_sample` yalnız sunulan örnek içinde kayıp görülmediği anlamına gelir. Hata sınırları kesin ve tekrar blokları bağımsız kabul edildi. Bu varsayımların geçerliliği ve ham donanım kayıtları ayrıca denetlenmelidir. Görüntü doğruluğu, kapsamın yeterliliği ve uzun süreli stabilite burada onaylanmaz.
