# Tanı kaydının bellek sınırı

İlk F oturumunda süreç RSS değeri 111.668 KiB'dan 120.588 KiB'a çıktı. S8'de 113.644 → 126.504 KiB. Rota 4, özgün tanı aracında 96 baytlık satırları kapanışa kadar vektörde tuttu. F'nin 74.640 satırı 6.997,5 KiB veri demek. Kapasite, sayfa yerleşimi, sürücü ve çalışma kitaplıkları ayrıca pay alır. Bu sayılar tek başına bir kaynak sızıntısını göstermez. Oyuncunun kullandığı rota 0 bu satırları biriktirmez.

[Ön kayda](bellek-plan.md) göre yeni `stability` ve `memory-test` komutları ayrı bir uzun süre tanı istemcisi derler. Kilitli grafik kaynakları veya kurulmuş oyun ikilisi değiştirilmez. Yalnız görüntü yakalamasız ve zaman damgasız rota 4 için `bounded.py` özgün köprüden türeyen kopyada `game/blocks.h` kaydedicisini seçer. İki 2048 satırlık blok ayrılır. Sabit kayıt yükü 393.216 bayt. Akış, iş parçacığı ve sürücü masrafı bu değere dahil değildir. Bir blok dolunca ayrı iş parçacığı CSV'ye yazar. Diğer blok dolana kadar tamamlanmazsa oturum hata alır. Kare yolunda yazma veya tamamlanmayı bekleme yoktur. Kapanışta son görev ve kalan kısmi blok tamamlanır. Anlık performans ölçümünün gecikmeli GL sorgularına ve indekslerine dokunulmadı.

- [Sıra testi](../tests/test_blocks.py) 74.640 sentetik satırın her birini, son kısmi bloğu ve tampon yükünü doğruladı.
- [Kısa tekrar](../evidence/bounded-short.json) aynı G2-F ağı, rota 4, 180 etkin saniye, 7.746 sunum, 3.569 işlenmiş, 3.971 kapalı ve 206 geçiş. 9 açma veya kapama, 13 yeniden giriş ve iki çözünürlük değişimi. Hata ve atlama sıfır. Yeni bölümde yeniden başlatma geçti. Son dakika RSS farkı −988 KiB. Yeni süreçte 120. saniyede 113.140, 180. saniyede 112.368 KiB. İlk uzun oturumun aynı zaman işaretlerinde 114.040 ve 113.720 KiB. İlk üç dakikadaki fark tek başına uzun büyüme eğilimini ölçmez.

Bu çözüm tanının satır saklama maliyetini sınırlar. Oyunun bütün belleğine, VRAM'e veya başka bir sürücünün davranışına sınır getirmez.

## 30 dakikalık tekrar

[İkinci uzun koşu](../evidence/bounded-30.json) 1.801,001 etkin saniye, 98.571 sıra numaralı satır, sabit 393.216 bayt kayıt alanı. İlk 30 dakikalık çalışmanın modeli korundu. Yeni tanı ikilisi `f880b022d9b9de3bd40f6bcb1a791fd4940cc3cbbdf600038c319ca8496d2a6c`. Kayıtlar oyun kapandıktan sonra yeniden okunup istatistiklerle karşılaştırıldı. Satır kaybı, bildirilen GL hatası ve etkin işlem atlaması sıfır.

|Ölçüm|İlk F|Sınırlı kayıt|
|---|---:|---:|
|Oynanış sunumları|73.137|96.671|
|İşlenen|30.069|40.563|
|Kapalı|43.068|56.108|
|Geçiş sunumları|1.503|1.900|
|Açma veya kapama|91|91|
|Yeniden giriş|129|129|
|Boyut değişimi|2|2|
|Başlangıç RSS, KiB|111.668|112.388|
|Ortanca RSS, KiB|117.130|114.824|
|Tepe RSS, KiB|120.588|115.852|
|Son RSS, KiB|120.588|114.672|

Açık 901,073 saniye, kapalı 899,928 saniye. Oynanış bölümü easy, yeniden açılan bölüm fence. Yeni oturumda 64 ekran örneği, üç durum değişimi, kapalı ve sunum farkları sıfır. Başlangıçtan kapanışa kadar RSS farkı +2.284 KiB, ilk oturumda +8.920 KiB. Son 60 saniyenin ilk ve son satırı arasındaki fark −4 KiB. Dakikalık anlık örneklerde artış ve düşüşler var. Oturum süreleri eşleşse de arka plan yükü ve kare sayıları aynı değildi. Satır sayısıyla büyüyen tanı vektörü kaldırıldı. Bütün süreç belleğinin veya başka sürücülerin uzun süreli davranışı hakkında kesin hüküm çıkmaz.
