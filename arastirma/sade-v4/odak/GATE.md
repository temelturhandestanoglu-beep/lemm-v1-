# Düz koyu yüzeyde Settle hangi bilgiyi kullanabiliyor?

Settle'ın ek düzeltmesi, aynı fazın önceki ölçümü ile bugünkü ölçümü karşılaştırıyor. Önceki ölçümün kullanılabilmesi için merkezdeki güvenin en az 0,999 ve üçüncü düzeydeki çevre güveninin 0,998'den büyük olması gerekiyor. Buna ek olarak katkı `1 − g_new` ile çarpılıyor. Yeni yüzey işareti tam olduğunda bu çarpan sıfır.

[İşaretçi deneyi](gate.py) geçici bir gölgelendiricinin üç renk kanalında yalnız doğru ve yanlış değerlerini gösterir. [Okuyucu](gate.cpp) ikili olmayan bir piksel, farklı oyun girdisi, farklı ağ çağrısı, farklı yeniden başlatma ya da değişmiş maske sayısı görürse durur. Özgün `lab/test.cpp` içindeki tür 0, derinliksiz 384 × 216 görünüm, dört temel hız ve iki vekil kullanılır. Birinci geçişteki ortak koşul ile ikinci geçişteki merkez ve çevre kesişimi her hızda eşleşti. Üçüncü geçiş aynı konumlarda açılma işaretini saydı.

| Nesne geçtikten sonra | Piksel örneği | Merkez geçerli | Çevre geçerli | İkisi de | g_new > 0 | g_new = 1 |
|---|---:|---:|---:|---:|---:|---:|
| 1. kare | 93.170 | 0 | 0 | 0 | 93.170 | 92.274 |
| 2. kare | 106.980 | 92.620 | 18.532 | 18.532 | 106.980 | 105.186 |
| 3. kare | 96.282 | 96.282 | 77.492 | 77.492 | 96.282 | 61.894 |

İlk karede yalnız çevre eşiğini kaldırmak işe yaramaz. İkinci karede merkez geçerli olsa da çevre çoğunlukla hazır değildir. Tamamında `gap=0` olduğundan bu alanda genel ışık geçişi hesabı etkisiz kaldı. Sınırlamadan önce Settle ekinin yarım kodu geçtiği örnek yoktu. Daha küçük farklar da RGB8 yuvarlamasını değiştirebilir. İşaretçiden görüntü kalitesi, süre veya bütün gerilemenin nedeni çıkarılamaz.

[Ham veride](evidence/gate.json) yaş 0, son üç karede nesneyle örtüşmeyenleri içerir. Bunların 647.182 / 5.781.992’sinde de açılma işareti pozitif. Yeni hesabın bu alanlarda oluşturabileceği renk adımlarını ayrıca denetlemek gerekir. İki vekilde konumlar aynı olduğundan toplamlar bağımsız piksel sayısı değildir.

Yazılımsal Vulkan ile yerel tanı koşusu, kabul hesabına ve 115.584 kareye eklenmez. [Kurulumdan](REPLAY.md) sonra depo kökünde `python3 -B arastirma/sade-v4/odak/gate.py "$V3DIR"` komutuyla yeniden üretilebilir.
