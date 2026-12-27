# 37. seri · Kenar desteği ve tek piksel kayıpları

**Aşırı hata küçüldü, fakat yaygın kayıplar büyüdü.** Yeni üç programdan hiçbiri Spar'ın yerini almadı. Bunlar Davit üzerinden ayrı ayrı derlendi. Spar'ın tepe hesabı bu deneylerde kullanılmadı.

[Hipotez](BALLAST37-PLAN.md) · [Kod](ballast37.py) · [52 koşul](evidence/ballast37_review.json) · [Drift 12 koşul](evidence/drift37a_review.json) · [Fren](BRAKE37.md) · [Seçim ilkesi](SELECT37.md)

## 52 geliştirme koşulu

Güç 3,00 ve iki vekil ağ. Düşük hata iyi. İlk üç sütun V3'e göre hata azalması. Olaylar V3'ün sabit olduğu renk geçişlerinde bir kodu aşan yeni sıçramalar ile ek taşma işaretleridir. Son sütun koşullar arasında en yüksek tek piksel hareket enerjisi (kod²). Tepe aynı yerde olmayabilir.

| Yöntem | İz | Dalga | Renk | Sıçrama | Taşma | Tepe |
|---|---:|---:|---:|---:|---:|---:|
| Davit | %71,099 | %31,547 | %43,880 | 17.188 | 5.606 | 1.337 |
| Spar | %71,098 | %31,543 | %43,875 | 17.188 | 5.606 | 1.337 |
| Ballast | %70,830 | %30,980 | %43,108 | 17.353 | 5.723 | 747 |
| Fender | %70,825 | %30,958 | %43,085 | 17.346 | 5.723 | 747 |
| Mooring | %70,825 | %30,958 | %43,085 | 17.346 | 5.723 | 747 |

- Tüm adaylarda 52 koşulun üç ortalaması da V3'e eşit veya daha düşük. Ballast, Davit'e göre 6.069 geçişte daha düşük ve 11.063 geçişte daha yüksek hareket enerjisi verdi. Kazanım 56.389, kayıp 166.574 kod². 493 sıçrama giderildi ve 658 yeni sıçrama geldi.
- Fender ve Mooring her biri Davit'e göre 6.169 geçişte kazandı ve 11.280 geçişte kaybetti. Kazanım 57.038, kayıp 171.420 kod². 499 sıçrama giderildi, 657 yeni sıçrama geldi. Eşit özetlerden programların eşit olduğu sonucunu çıkarmıyoruz.
- Saçak grubundaki tepe üç yöntemde de 401 kod². İkinci ağ, soğuk kenar, doğru vektör, (189,111), 6. kare, V3 aynı pikselde 17. Yeni genel tepe Harbor'da ikinci ağ, ışık, 48 kare/sn, (211,152), 16. kare. V3 aynı pikselde 216, yeni üç programda 747.
- [Koyu fren](BRAKE37.md) üç yöntemde de aynı kaybı verdi. Yeni SPIR-V aritmetik sayıları sırasıyla 12.068, 12.075 ve 12.077. [Sayım](evidence/ballast37cost.json) cihaz hızını göstermez.

## Ayrı Drift tekrarı ve seçim

Üç yöntemin her birinde iz 0,216886, dalga 0,776397 ve renk 0,717000. Her birinde 4.783 sıçrama ve 1.221 yeni taşma işareti var. İkinci ağdaki erken duruşta üç rehberin de dalgalanması V3'ten kötü. Komşuya getirilen sınırlamalar ilk parlak çizgideki sorunu çözmedi.

Önceden belirlenen [sıralamada](evidence/selection37.json) Spar, Yard ve Jib 0 ortalama kaybı, 21.971 sıçrama, 6.353 taşma ve 1.337 tepe ile eşit kaldı. Kayıt sırası Spar'ı seçti. [PRISM37 kilidi](evidence/prism37_lock.json) ilk tam girdiden önce ece4de6 kaydında saklandı. [Hazırlık](evidence/prism37_prepared.json) iki üreticinin girişleri için eşliği doğruladı. Bu kayıt kararlı paket onayı içermiyor. Yeni [38. seri](KEEL38-PLAN.md) açık geliştirme koşullarında Davit ve Spar'ın değişikliklerini tek hesap içinde yeniden sınayacak. Kapalı ölçüme eklenmeyecek.

Gerçek NVIDIA sahne eşliği, fiziksel RX 9070 XT, FPS, gecikme, kararlılık ve 2,00 ile 1,00 için sonuç yok. V3 kullanımda kalıyor.
