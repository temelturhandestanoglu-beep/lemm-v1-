# İkinci geçişin girdisi ve geçmişi

22 Aralık 2026 · [Bütün tablolar](GIRDI-TABLOLAR.md) · [Deney yöntemi ve yeniden çalıştırma](GIRDI-YONTEM.md) · [Hesap kodu](input_gate.py) · [Sonuç verisi](gate_summary.json)

**Ham sıralı ölçüm tam karede avantajlı. Yeni açılan yüzeyde tek kare yöntemleri çok daha iyi.** Ağ girdisinden güvenilmez A'yı çıkarmak tek başına sorunu büyüttü. Pikselin hangi geçişi ölçtüğünü izleyince ilk karede belirgin kazanç geldi. Kazanç, sonraki karelere ve renklere tutarlı biçimde taşınmadı. Bu deneyden ürüne aktarılacak bir ayar seçmedim.

## Aynı sahne, aynı kare, altı yöntem

Özgün büyük Silver, standart stil, otomatik maske açık. Yeni eğitim yok. 486 parametreli model kullanılmadı. 18 dizide 126 ölçüm karesi var. Ek olarak üç yerel dizinin nesnesiz sürümü iz ölçümü için çalıştırıldı. Tüm yöntemler aynı grupta aynı giriş, hareket ve Gerçek 2 hedefleriyle ölçüldü.

Ana ölçü iki ayrı Gerçek 2 referansına göre ortalama (M−R1) × (M−R2). RGB 0–255 ölçeğinde, küçük değer daha iyi. R0 sütunları yalnız Claude'un kullandığı kare başına dB ortalamasıyla karşılaştırmak için verildi.

| Yöntem | Ortak 8, kod² | Yerel 10, kod² | Ortak 8, R0 dB | Yerel 10, R0 dB |
|---|---:|---:|---:|---:|
| Gerçek 1 | 69,82 | 71,50 | 33,35 | 30,45 |
| Düz iki kat | 29,28 | 38,96 | 37,24 | 33,73 |
| Ekstrapolasyon | 17,55 | 40,84 | 38,43 | 33,65 |
| Tek katsayı | 18,41 | 33,38 | 38,48 | 34,31 |
| 57 parametreli kazanç | 18,59 | 33,38 | 38,58 | 34,26 |
| **Ham taşıma** | **9,42** | **26,11** | **41,88** | **34,59** |

- İki tohumlu hatada ham taşıma ortak **7/8** dizide beş kontrolü birden geçti. Tek istisna S1 karlı dağ. Yerel **4/10** galibiyet 20, 22, 24 ve 26 numaralı dizilerden geldi. Büyük kazanımlar ortalamayı düşürse de altı yerel dizide en az bir kontrol daha iyi.
- Yalnız açılan veya hızlı değişen piksellerde ham taşıma ortak **0/8**, yerel **1/10** dizide birinci. İkinci grupta tek istisna 22.
- Geleneksel R0 kare dB ortalamasında galibiyetler 6/8 ve 5/10. Puanlama kuralı sıralamayı değiştirebiliyor. R1 ile R2 arasındaki ortalama karesel fark sırasıyla 3,80 ve 8,19 kod². Bu değerler üst sınır olarak kullanılmadı.
- Önceki yerel kaydın t sayacı ve tek çağrılı başlangıcıyla ham hata 33,90 kod² ve R0 kare ortalaması 34,07 dB. İki geçmişi t=0'da birlikte kurup sayaçları geçiş başına ilerletince 26,11 kod² ve 34,59 dB. Bu iki değişiklik ayrı ayrı sınanmadı.

### Claude ile bağımsız karşılaştırma

[83959ac6'daki sonuç dosyasının](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/83959ac680bdce95a398d5eb0613af9cbefc3959/arastirma/claude-ogrenilmis-gecis/sonuclar/ham_birlestirme.json) 70 satırını yeniden topladım. Ham taşıma 42,08 dB. World at War için özel `renk-000.png` yok. Dolayısıyla bu değer yayımlanmış ölçümün aritmetik kontrolü. İki WaW dizisine bağımsız puan atamadım.

| Aynı görüntü ve hareket | Claude, yazılımsal Vulkan | Bağımsız CPU öğretmeni |
|---|---:|---:|
| Witcher 3, satranç, karlı dağ, 6 dizi | 41,65 dB | 41,38 dB |
| Uzay istasyonu dahil 8 dizi | 42,14 dB | 41,88 dB |

Sekiz dizinin 16 görüntü ve hareket özeti eşleşti. İki yürütme arasında bilinen farklardan biri Claude'un gerçek ürün döngüsünde B girdisinin hareketli alanlarda kısmen azaltılması. CPU yolunda istenen doğrudan taşıma formülü var. Sayısal yakınlık aynı shader çıktısını garanti etmez.

## Girdi düzeltmesi hangi durumda işe yarıyor?

Olayın çekirdeğinde g=0. Ağ o noktada A girdisini alıyor. Geçmişi ve komşuları hâlâ B'den etkilenebildiği için cevabı temiz bir P1 gibi kabul etmek riskli. Yalnız girdi kolu eski katkıyı ekranda toplamaya devam ediyor. Tür kolu aynı ağ cevabını alıyor, ikinci bir A'yı B saymak yerine o noktada k × A ekliyor. k sabit 0,676693857. Sonraki çift karede yeni A ölçülüp bu kural bir kez daha uygulanıyor.

| Yöntem | Ortak olay | Yerel olay | Ortak tam kare | Yerel tam kare |
|---|---:|---:|---:|---:|
| Ham taşıma | 51,30 | 152,27 | 9,42 | 26,11 |
| Yalnız girdi, sert | 62,46 | 175,68 | 11,01 | 30,60 |
| Girdi ve tür, sert | 41,63 | 140,79 | 9,16 | 28,66 |
| Girdi ve tür, 4 px | 41,62 | 125,81 | 11,92 | 28,14 |
| Girdi ve tür, 8 px | 45,81 | 119,59 | 14,48 | 27,57 |
| Yalnız geçmişe güncel girdi | 100,89 | 316,82 | 18,33 | 42,73 |
| Girdi ve tür, 4 px, geçmişe güncel girdi | 87,98 | 302,48 | 18,80 | 43,43 |

**Geçmişe müdahaleyi önermiyorum.** Çift karede olay çekirdeğindeki A ölçüm hatası ortak dizilerde 11,30'dan 40,94'e, yerel dizilerde 8,82'den 150,89'a çıktı. Aynı 4 px tür kolunda yalnız geçmişi değiştirince eşlenmiş iz hatası 59,25'ten 103,62'ye, olay renk hatası ortak dizilerde 8,31'den 11,97'ye, yerelde 148,31'den 293,38'e yükseldi. Bu sonuç hizalanmış geçmiş yerine o karenin girdisini vermek için geçerlidir. Ağ içindeki zamansal karışımı tamamen kapatmak ayrı bir deney olur.

### Ölçülen ve eksik katkı

Ortak dizilerin olay çekirdeğinde 4 px genişlikte yalnız girdi ile tür kolunun ölçülen katkı hatası ikisinde de 17,03. Ham taşınan katkının takvim hedefine hatası ikisinde de 82,19. Ekrana eklenen eksik katkının gerçek tür hedefine hatası 91,03'ten 19,98'e, ekran hatası 79,38'den 41,62'ye indi. Bu kazanım, iki kol arasında ağdan sonra yapılan işlemle açıklanıyor.

- Tek karede yeni pikseldeki ölçüm hatası ham B'den 4 px kolundaki A'ya geçerken yerel dizilerde 165,82 → 39,56, ortak dizilerde 10,27 → 21,48. Hedef de değişiyor. İki grubun farklı davranışı kritik.
- Daha temiz bir karşılaştırma için olaydan iki kare sonra tüm genişlikler için g=1 olan aynı yüzeyleri ayırdım. Gerçek B ölçüm hatası 4 px kolunda ortak 7.681 örnekte 26,36 → 21,50, yerel 92.914 örnekte 24,19 → 21,29. Bu sınırlı alt kümede sonraki B'ye fayda var.
- Hemen sonraki kararlı çift karede ekran hatası ortak dizilerde 25,87 → 50,53, yerel dizilerde 73,98 → 62,92. Sabit k ile ikinci kez B doldurmak ortak sette ayrıca incelenmeli.

## Yeni açılan arka plan, iz ve sınır

Üreticinin derinlik katmanından 50.972 ilk açılma piksel-karesi buldum. Değişim maskesi bunların 47.421'ini yakaladı. Ortak maskenin 1.213.895 piksel-karesinin yalnız %3,91'i bu katı açılma tanımına uyuyor. Diğerlerinde hızlı ton değişimi, gren, kenar, ekran dışı hareket veya kısmi örtülme de olabilir. Bu nedenle bütün değişimleri tek yüzey açılması gibi işlemek geniş bir alanı etkiliyor.

| Yöntem | İlk açılma | İkinci kare | Üçüncü kare | Yerel eşlenmiş iz |
|---|---:|---:|---:|---:|
| Ham taşıma | 287,79 | 25,33 | 18,03 | 114,19 |
| Yalnız girdi, sert | 320,27 | 26,27 | 19,15 | 108,67 |
| Girdi ve tür, sert | 158,20 | 31,18 | 19,70 | 68,98 |
| Girdi ve tür, 4 px | 114,08 | 35,00 | 19,25 | 59,25 |
| Girdi ve tür, 8 px | 83,26 | 40,42 | 20,79 | 69,58 |
| Ekstrapolasyon | 22,05 | 15,01 | 15,07 | 68,77 |
| 57’lik | 18,02 | 14,09 | 13,93 | 70,98 |

İlk üç sütun ortak sette arka planın Gerçek 2'ye uzaklığı. İz sütunu yerel üç eşlenmiş tekrarda nesnenin fazladan etkisini ölçüyor. 8 px ile ilk hata %71,1 düştü, ikinci karede %59,6 arttı. 4 px ile eşlenmiş hata %48,1 düştü. Bunlar gözle görülen izin azalma yüzdesi değildir. İlk karede eski nesne rengine doğru işaretli artık ham taşımada −10,26 kod. Bu ortalama ters yöndeki aşımı da hesaba katmayı gerektiriyor.

**Sert sınır çizgi riskini artırdı.** Ortak dizilerde ham ağ çıkışının sınır gradyanı 16,56'dan 37,69'a, ekrandaki değer 16,68'den 36,45'e yükseldi. 4 ve 8 px ekranda bu ölçüyü 8,38 ve 8,51'e düşürdü. Buna karşılık leke ölçüsü 8,80'den 14,66 ve 22,73'e, yakın zamanda değişen piksellerde titreşim 5,11'den 8,05 ve 9,93'e çıktı. Bu ölçüler yapay hat riskini gösteriyor. Oyunda görünürlüğü sınanmadı.

**Renk kazancı sahneye bağlı.** 4 px tür koluyla ortak olayların renk hatası 12,87 → 8,31, yerel olaylarınki 113,80 → 148,31. Yerel 27'de 337,11 → 811,28. Yerel 1–6 kare titreşim puanı ise 18,43 → 14,42. Renk ve titreşimi tek puana indirgemek bu ters hareketi gizler.

## Claude için devir

1. Ham sıralı ölçümü tam kare kontrolü olarak koru. Birleştiriciye ölçüm, ölçümün A/B payı, geçiş yuvası ve olaydan beri geçen kare sayısını ayrı ver. Genişlikler bu sınavda kıyaslandı, sonraki seçim ayrı veride yapılmalı.
2. Geçmişi olduğu gibi bırak. Fiziksel açılmayı ve hızlı görünüm değişimini ayır. Özellikle olaydan hemen sonraki çift karede B yokken ikinci kez k × A eklemenin bedelini ayrıca puanla.
3. Referans için 57’lik kontrol aynı karedeki temiz P1'i alıyor. Tek karede B yuvasının g=0 ile ürettiği A farklı geçmiş ve komşu koşulları altında. 18,02 sonucunu bu yuvaya doğrudan aktarmak mümkün varsayılmamalı.

Sıfırlamada iki, devamında kare başına bir büyük ağ çağrısı var. G haritası, taşıma, piksel türü ve birleştirme ek maliyet getirir. RX 9070 XT süresi, oyun içi ghosting, HDR ve gerçek hareket vektörleri ölçülmedi. 46 test geçti. Ürün, menü, ana dal ve sürümler değişmedi.
