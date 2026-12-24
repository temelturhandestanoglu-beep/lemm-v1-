# Ekstrapolasyonun siyah tabanı: sınav, puanlamadan önce

24 Aralık 2026, 22.34. Bu dosya sınav görüntüleri çalıştırılmadan önce yazıldı.

**Sorun:** Ekstrapolasyon NR'nin kattığı ışığı OKLab açıklığında uzatır. O ölçek küp köktür: 8 bitlik karede kod 0 ile kod 1 arasındaki adım (0,067), kod 20 ile 35 arasındaki kadar büyüktür. Oyunun tam siyah pikseli bu yüzden bir kod açık komşusundan **daha parlak** çıkar (3,00 kuvvette 22 koda karşı 14 kod; iki gerçek geçişte ikisi de 6 kod). Siyah saçta, kıyafette sert kenarlı gri leke olarak görünür. SDR siyah ayarından bağımsızdır; Sade'de yoktur.

**Aday (b1):** `st_prep` ve `st_apply` farkı alırken iki tarafta da açıklığın altını kod 1 grisinin açıklığında (0,0672) tutar: kod 0 ile kod 1 bir sayılır. Başka hiçbir şey değişmez; menüye bir şey eklenmez; piksel başına iki en-büyük işlemi eklenir.

**Neden kod 1:** altı geliştirme sahnesinde (k7, k9) kod 1, 2, 3, 4 ve 6 tartıldı. İki gerçek geçişe uzaklık, oyunun siyahında (kod 0), Ekstrapolasyon 2,00: bugün 6,49 / 3,55 / 0,61 / 6,65 kod; kod 1 tabanı 0,87 / 0,64 / 0,84 / 0,60; kod 2 tabanı 1,42 / 1,27 / 0,92 / 1,15. En az piksele dokunan da kod 1'dir.

**Sınav sahneleri:** `sinav3_veri.py`, yedi sahne; hiçbirine bu düzeltmeyle bakılmadı. Beşinin siyahı kaynağın kendi siyahıdır. Ağ gerçek ağdır, derinlik yoktur. Karşılaştırma resmi iki gerçek geçiştir.

## Sınırlar

1. Denetim: oyunda ve NR cevabında kod 1'in altı olmayan sahne ("lamba") bire bir aynı kalır.
2. Oyunun 0–2 kodluk piksellerinde (Ekstrapolasyon 2,00) iki gerçek geçişe uzaklık toplamda bugünkünden en az %25 az; hiçbir sahnede 0,3 koddan fazla artmaz.
3. Siyah sınırında (oyunda 0 kodun yanında 1–2 kod) siyah, komşusundan ortalama 0,5 koddan fazla parlak olmaz (3,00 kuvvet, 200'den çok komşu çifti olan her sahne).
4. Oyunda 6 kod ve üstü: sahne ortalaması en çok 0,5 kod, p99,9 en çok 4 kod değişir.
5. Hiçbir yerde bugünkünden belirgin parlak olmaz: p99,99 en çok 1,5 kod.
6. Duran sahnede titreme bugünkünden en çok 0,02 kod fazla.
7. SDR siyah "Otomatik"in yeni kuralıyla birlikte, oyunun düz olduğu yerde 3 kod ve üstü basamak toplamı bugünkü otomatik + bugünkü Ekstrapolasyon'dan fazla değil.

Tutmayan sınır gizlenmez; nedeni bulunur.

## Ek, 22.35 (sınav resimlerine bakılmadan)

Ölçü programı geliştirme sahnelerinde (k9) denendi. Orada iki sınır tutmadı: siluet-kopru'da 6 kod üstünde p99,9 5,0 kod (sınır 4), siluet-orman'da parlama 4,8 kod (sınır 1,5). İkisi de siyahın bitişiğindeki pikseller: bugünkü kural siyah komşunun abartılı farkını onlara da taşıyor. O piksellerde iki gerçek geçişe uzaklık 5,45'ten 2,61'e ve 3,90'dan 2,61'e iniyor. Aday ve sınırlar değiştirilmedi. Sınavda bu iki sınır tutmazsa yanına, değişen piksellerin iki gerçek geçişe uzaklığı da yazılacak.
