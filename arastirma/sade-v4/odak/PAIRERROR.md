# Duruşta kalan hatanın kaynağı

**Son karede taşıma ve geçmiş düzeltmesi bütün yöntemlerde tam sıfır fark oluşturdu.** Bu sonuç hem sürekli gösterim hem saklanan kod için geçerli. Aynı kareden yeniden hesaplanan iki geçişin ardından bile Plum’ın RGB hatası 3,0444, V3’ün 2,1717. Son karedeki açığı gidermek için aynı kare gösterimini değiştirmek gerekiyor.

[Ön kayıt](PAIRERROR-PLAN.md) · [Hesap](pairerror.py) · [Testler](test_pairerror.py) · [32 koşul, 14 bölge ve iki hassasiyet](evidence/pairerror.json)

3,00 CPU geliştirme tanısı. [Loopshade](LOOPSHADE.md) olay akışının 816 karesinde tüm giriş, hedef ve 12 gösterim özeti ilk koşuyla eşleşti. Hedef, yapay ağın aynı görüntüye art arda üç uygulanması. Gerçek NVIDIA görüntüsü veya Vulkan duvar aşaması bu ölçümde yok. 190.920 iç merkez, 35.520 duruş merkezi ve 8.880 son kare merkezi var.

A her karede iki geçişi de taze hesaplıyor. B gerçek P ve Q’yu tam güvenle ve sıfır geçmiş farkıyla gösteriyor. C ilk sınavda çalışan model. İlk üç sütun RMS, son üçü son hatayla iç çarpımların ortalaması. Son üç sütunun toplamı C’nin karesi. Karşı olguların sırası sabit, negatif işaret başka bir hatanın kısmen telafi edildiğini gösterir.

## Duruş · FP16 üzerinden RGB8

| Yöntem | A | B | C | A katkısı | Taşıma | Geçmiş |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 2,1717 | 2,1744 | 2,1744 | 4,6864 | 0,0417 | 0,0000 |
| Aspen | 3,1432 | 3,1403 | 3,1370 | 9,8357 | 0,0123 | −0,0070 |
| Olive | 3,2193 | 3,2190 | 3,2175 | 10,3345 | 0,0198 | −0,0017 |
| Plum | 3,0444 | 3,0371 | 3,0349 | 9,2152 | −0,0006 | −0,0037 |
| Quince | 3,0444 | 3,0371 | 3,0349 | 9,2152 | −0,0006 | −0,0037 |

## Tüm akış · FP16 üzerinden RGB8

| Yöntem | A | B | C | A katkısı | Taşıma | Geçmiş |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 2,2259 | 3,1061 | 3,1061 | 5,9030 | 3,7445 | 0,0000 |
| Aspen | 3,0985 | 3,9527 | 3,2849 | 9,4336 | 2,9616 | −1,6047 |
| Olive | 3,2021 | 4,0137 | 3,3808 | 10,1122 | 2,8986 | −1,5807 |
| Plum | 3,0442 | 3,8651 | 3,2300 | 9,1196 | 2,7905 | −1,4774 |
| Quince | 3,0442 | 3,8651 | 3,2267 | 9,1127 | 2,7849 | −1,4858 |

## Tüm akışta hareketle eşlenen hata değişimi

| Yöntem | A | B | C | A katkısı | Taşıma | Geçmiş |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,8583 | 2,8094 | 2,8094 | 1,6762 | 6,2168 | 0,0000 |
| Aspen | 1,0827 | 3,0523 | 2,3537 | 1,9205 | 4,3615 | −0,7422 |
| Olive | 1,2079 | 3,0604 | 2,3986 | 2,2385 | 4,2374 | −0,7226 |
| Plum | 1,2639 | 3,0913 | 2,4367 | 2,4254 | 4,2165 | −0,7044 |
| Quince | 1,2639 | 3,0913 | 2,4315 | 2,4201 | 4,2062 | −0,7142 |

Hareketli akışta Quince’in geçmiş düzeltmesi zamansal RMS’yi 3,0913’ten 2,4315’e indirdi. Tam güvenli ama bozuk rehberli merkezlerde bile RGB hatası 3,9926’dan 3,4937’ye indi. Hâlâ V3’ün 3,3439 değerinin gerisinde. Bundan sonraki tanıda geçmişteki bu kazancı kaybetmeden aynı karedeki üçüncü katkının yönünü ve büyüklüğünü araştıracağız.
