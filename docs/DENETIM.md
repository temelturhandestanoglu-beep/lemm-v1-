# Tekrarlanabilir yazılım denetimi

Kullanıcının eylemini, ürünün aldığı kararı, GPU'ya gönderimi ve tamamlanmayı ayrı doğrulayın. Menüde seçilmiş olması etkin davranışı kanıtlamaz. Karşılaştırma kaydını, kurulum kimliğini ve değişmemiş ham girdiyi deneyden önce saklayın. Görüntü, gecikme ve kare üretimi için aynı ayar, model ve sahneyi kullanın. Yazılım benzetiminden oyun FPS'si, fiziksel giriş gecikmesi veya fiziksel görüntü sonucu çıkarmayın.

## Tek komut

Depo kökünde temiz Linux ağacı, Python 3.11+, Git geçmişi, g++ C++20, ASan ve UBSan kullanın. Sabit bağımlılıklar için [ürün iş akışındaki](../.github/workflows/lemmylevni-2.yml) testler işini izleyin. Yeni bir çıktı dizini seçin. Denetim geçici dosyaları oyuncu paketine girmez.

```sh
python3 -IB tools/denetim.py hizli
python3 -IB tools/denetim.py kapsamli --out /tmp/denetim
python3 -IB tools/denetim.py kapsamli --tur 2 --seed 317
python3 -IB tools/denetim.py yayin --run "$ANA" --lab "$DENEY" --zip "$ZIP" --reviews "$INCELEME" --out /tmp/karar
```

Hızlı kip dar regresyonu çalıştırır. Kapsamlı kip art arda üç kapsamı çalıştırır. İlki kullanıcı akışlarını ve disk turlarını, ikincisi kaynak ömrü ve hata enjeksiyonunu, üçüncüsü uzun yükü ve karşı örnekleri sınar. Son kapsamın Windows kurulumu ve açılışı için aynı Git kaydının Actions sonuçlarını da inceleyin. Her gönderimde standart tohumlar zorunludur. İsteğe bağlı `--ek 1` ile `--ek 3` arasında her ek tur için tohuma 104729 eklenir. Elle başlatılan genişletilmiş deney olağan gönderim koşusunun yerine geçmez.

## Bir hata çıktığında

1. Kimlik, önem, etki, önkoşul, sürüm, işlev, girdi, beklenen ve gerçekleşen davranış ile ilk hata çıktısını kaydedin. Açık, doğrulandı, düzeltildi ve doğrulandı, kanıtla elendi veya ölçüm bekliyor durumlarından birini kullanın.
2. Küçültülmüş örneği eski sürümde çalıştırın. Nedeni giderin, aynı girdiyi tekrar çalıştırın. Ters yön, sınır, iptal, toparlanma, geç veya yinelenen olay ve benzer API yollarını tarayın. Eşikleri ve eski karşılaştırmaları koruyun. Bir arızayı başarılı bir yeniden denemeyle kapatmayın.
3. Farklı bir inceleyiciye çağrı zincirini kaynak ve gereksinimlerden takip ettirin. Referansın basit kopyasını bağımsız kanıt saymayın. Her yeni hata ve ürün değişimi temiz tur sayısını sıfırlar. Değişen koşu sonuçlarını sabit ürün commit'ine yazmayın.

## Kanıt ve karar

[Envanter](../tests/denetim.jsonl) iş adını, amaçlanan adımı, platformu, çalıştırılan betikleri, zorunluluğu ve iş akışı özetini bağlar. İş akışı değiştiğinde PyYAML ile `python3 -B tools/denetim_envanter.py` çalıştırıp farkı inceleyin. Her turdaki `result.json` komut, betik özeti, araçlar, SHA, tohum, beklenen işaret, çıkış, süre ve ham günlük özetini içerir. [Olumsuz kontroller](../tests/lemmylevni2/denetim_kapi.py) bozuk kanıtların reddini sınar.

Yayın öncesi kip GitHub CLI ile erişilebilen gerçek koşuları, zorunlu adımları, uzak dalı, denetim çıktısını, üç incelemenin kanıtını, indirilen ZIP'i ve manifesti karşılaştırır. [Denetleyicideki](../tools/yayin_kanit.py) aday kimliği ve üç incelemede iki veya daha çok farklı doğrulanmış günlük gerekir. Üretilen `ci.json` her adım için gerçek sonuç, iş kimliği ve zamanları da içerir. Sadece koşulu diğer matris değerine ait bir adım kapsam dışıdır. Windows ve Vulkan günlüklerinde beklenen denemeleri, ikili karşılaştırmayı ve kurulu arşivin kimliğini ayrıca okuyun.

Bu komutlar yayın, etiket veya gönderim yapmaz. Sürüm değiştiğinde ilgili sabit kaynakları, ZIP yollarını, üretici işlerini, zorunlu deneyleri ve fiziksel kabul koşullarını yeniden inceleyin. Her yayın için o sürüme ait ayrıca yetki gerekir.
