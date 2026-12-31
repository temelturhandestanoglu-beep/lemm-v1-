# Tanı kaydının bellek sınırı

İlk F oturumunda süreç RSS değeri 111.668 KiB'dan 120.588 KiB'a çıktı. S8'de 113.644 → 126.504 KiB. Rota 4, özgün tanı aracında 96 baytlık satırları kapanışa kadar vektörde tuttu. F'nin 74.640 satırı 6.997,5 KiB veri demek. Kapasite, sayfa yerleşimi, sürücü ve çalışma kitaplıkları ayrıca pay alır. Bu sayılar tek başına bir kaynak sızıntısını göstermez. Oyuncunun kullandığı rota 0 bu satırları biriktirmez.

[Ön kayda](bellek-plan.md) göre yeni `stability` ve `memory-test` komutları ayrı bir uzun süre tanı istemcisi derler. Kilitli grafik kaynakları veya kurulmuş oyun ikilisi değiştirilmez. Yalnız görüntü yakalamasız ve zaman damgasız rota 4 için `bounded.py` özgün köprüden türeyen kopyada `game/blocks.h` kaydedicisini seçer. İki 2048 satırlık blok ayrılır. Sabit kayıt yükü 393.216 bayt. Akış, iş parçacığı ve sürücü masrafı bu değere dahil değildir. Bir blok dolunca ayrı iş parçacığı CSV'ye yazar. Diğer blok dolana kadar tamamlanmazsa oturum hata alır. Kare yolunda yazma veya tamamlanmayı bekleme yoktur. Kapanışta son görev ve kalan kısmi blok tamamlanır. Anlık performans ölçümünün gecikmeli GL sorgularına ve indekslerine dokunulmadı.

- [Sıra testi](../tests/test_blocks.py) 74.640 sentetik satırın her birini, son kısmi bloğu ve tampon yükünü doğruladı.
- [Kısa tekrar](../evidence/bounded-short.json) aynı G2-F ağı, rota 4, 180 etkin saniye, 7.746 sunum, 3.569 işlenmiş, 3.971 kapalı ve 206 geçiş. 9 açma veya kapama, 13 yeniden giriş ve iki çözünürlük değişimi. Hata ve atlama sıfır. Yeni bölümde yeniden başlatma geçti. Son dakika RSS farkı −988 KiB. Yeni süreçte 120. saniyede 113.140, 180. saniyede 112.368 KiB. İlk uzun oturumun aynı zaman işaretlerinde 114.040 ve 113.720 KiB. İlk üç dakikadaki fark tek başına uzun büyüme eğilimini ölçmez.

Bu çözüm tanının satır saklama maliyetini sınırlar. Oyunun bütün belleğine, VRAM'e veya başka bir sürücünün davranışına sınır getirmez.
