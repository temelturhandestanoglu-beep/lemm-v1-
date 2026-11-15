# 1.3.9 regresyon kanıtının sınırları

Eksik tarihsel test dosyaları, SHA-256 `67cc9306a0cafd9888dbf116c006f1c77daad7f721d09adc3e77b48bbf65eec5` olan 1.1 kaynak arşivinden (revizyon `1bdf5656d5c6dd0ce84dbc6f40d20b312a74d358`) mevcut dosyaların üzerine yazılmadan geri yüklendi. Bu işlem testlerin güncel arayüzlere taşındığını veya geçtiğini göstermez. Standalone test sürücüleri pytest içe aktarımı yerine kolektörde açıkça listelenir.

Replay, çalışma zamanının OBSERVED_WORK yeteneği yoksa model oturumu açılmadan reddeder. 616 ve 624 baytlık kayıt okuyucuları değişmez. Çapraz derleme ve CPU sınamaları fiziksel GPU veya Windows yürütme kanıtı değildir; gerçek 310.8 ağırlıkları mevcut değildir.

Arşivden ayrıca `exports/retirement_stats.py` yardımcı dosyası çıkarıldı; SHA-256 `32f50c912504d4bc566385163e24ad6684359bd1eaf9b7e6f2dbc7eadb63a703`. İki tarihsel retirement parser testi bu gerçek aracı kullanır.

Kaynak ağacında RenoDX HLSL kaynak dizini bulunmaz; 20 RenoDX SPIR-V modülü, kurucu manifestindeki SHA-256 değerleri doğrulanmış önceki paket bileşenleridir. Bu çalışma onları yeniden derlemiş saymaz. Yazılımsal Vulkan doğrulamasının etkin-look alt senaryosu, 140 baytlık push constant gereksinimi cihazın 128 bayt sınırını aştığından çalıştırılamaz.
