# Siyah geri almanın yeni otomatiği: sınav, puanlamadan önce

24 Aralık 2026, 21:25. Bu dosya sınav görüntüleri çalıştırılmadan önce yazıldı.

**Aday:** `legacy_dark_reduce` + `legacy_dark_decode` (`legacy_dark.hlsli`): NR'nin koyudaki kaldırması bloğun en parlak pikseline göre değil, her pikselin kendi karanlığına göre geri alınır. Kapı 15,6 kod (bugünküyle aynı), tamamı 3,9 kod ve altında, en çok 6,4 kod.

**Karşılaştırılan:** bugünkü otomatik (blok kuralı) ve kapalı.

**Sahneler:** `sinav_veri.py`, sekiz sahne; hiçbirine düzeltme yazılırken bakılmadı. Karartma çarpanları sentetiktir. Ağ gerçek ağdır, hareket vektörleri doğrudur, derinlik yoktur.

**Geçişler:** Sade 3,00 ve 2,00; Gerçek 2 geçiş; Ekstrapolasyon 3,00.

## Sınırlar

1. Basamak: oyunun düz olduğu yerde düzeltmenin komşu piksel sıçraması 2 kod ve üstü olan piksel, toplamda bugünkünün en çok %10'u. 3 kod ve üstü, sahne başına en çok 20 piksel.
2. Oyunda 15,6 kod ve üstü olan hiçbir piksel "kapalı"dan farklı değil.
3. Oyunun ve NR'nin ikisinin birden 1,5 koddan fazla altına inen piksel en çok %0,01; en büyüğü 2,5 kod.
4. Koyuda (8 kodun altı) oyunun rengine uzaklık, her sahnede bugünkü otomatiğin en çok 0,5 kod üstünde.
5. Duran yerde titreme, her sahnede kapalı ile bugünkünün büyüğünden en çok 0,02 fazla.
6. 6–18 kod arasında yerel kontrast, kapalının en çok 1,12 katı.
7. Düzeltmenin kareden kareye değişimi (p99,9), her sahnede bugünkünün en çok 0,3 kod üstünde.

Tutmayan sınır gizlenmez; nedeni bulunur.
