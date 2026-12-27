# 18. seri · Renk yönü

**Jasper düz koyu duvardaki sekiz ve koyu dokudaki dört ölçümde hem izi hem dalgalanmayı azalttı.** Renkli duvarda iki dalgalanma kaybı, ayrı Fern deneyinde 32 duruş kaybı ve NVIDIA karşılaştırmasında 247 bölge kaybı var. Dört yeni yöntem reddedildi. Odak kapsamında toplam 71 adayda en az bir doğrulanmış gerileme var. V3 kullanımda. 2,00 ve 1,00 açılmadı.

[Ön tasarım](LOCK-PLAN.md) · [Katsayı seçimi](LOCKFIT.md) · [NumPy modeli](lockmodel.py) · [Shader](lockshader.py) · [Denetim](lockaudit.py) · [Tekrar](LOCK-REPLAY.md)

## Deney

[Önceki seride](SUPPORT.md) Mica kısmi geçmişten hareketle iki katkıyı onarıyordu. Aynı işlem rengi de oynatabiliyordu. Yeni model renk yönünü giriş X ve ikinci geçiş Q ile belirliyor. İlk geçiş P ve taşınan düzeltme, ortak parlaklığa katılıyor. Yasal RGB sınırında önce renk korunuyor. Son kodlamada tek bir kanal farklı yuvarlanabilir. Flint birleşik, Jasper stil başına orantılı bütçe kullanıyor. Slate ve Chert aynı katsayıların yarım kod sınırlarına ek pay bırakan eşleri. Çalışma sırasında stil seçimi, önceki çıktı RGB’si veya V3 erişimi yok. Shader yavaş harekette hız 0,25’in altındaysa önceki giriş merkeziyle farkı kullanabiliyor. Fern bu farkı vermiyor. Etki ve kare sunum ayarları değiştirilmedi.

### Yazılımsal Vulkan

İki hesap ağı aynı koşulları ayrı işlerde tekrarladı. Değerler koşul ortalamalarıdır. İz ve dalgalanmada küçük değer daha iyi. Işık sütunu 18 ani geçişin ilk altı karesini kapsar. Son sütun ışıkta V3’ten yüksek hatalı koşul sayısıdır.

| Yöntem | Düz iz | Düz dalga | Dokulu iz | Dokulu dalga | Renkli iz | Renkli dalga | Işık | Kayıp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V3 | 0,09646 | 0,07458 | 0,82018 | 0,64926 | 0,40768 | 0,43249 | 0,71453 | 0 |
| Shield | 0,10645 | 0,10023 | 0,63933 | 0,63797 | 0,34247 | 0,47808 | 0,52756 | 4 |
| Mica | 0,05127 | 0,05654 | 0,49929 | 0,54583 | 0,32067 | 0,39964 | 0,33849 | 2 |
| Flint | 0,08722 | 0,05780 | 0,50978 | 0,56497 | 0,33169 | 0,42330 | 0,61531 | 6 |
| Slate | 0,08855 | 0,05834 | 0,51072 | 0,56527 | 0,33278 | 0,42343 | 0,61548 | 6 |
| Jasper | 0,05057 | 0,05163 | 0,52158 | 0,57045 | 0,30777 | 0,41190 | 0,60296 | 6 |
| Chert | 0,05110 | 0,05198 | 0,52025 | 0,57051 | 0,30783 | 0,41169 | 0,60275 | 6 |

Jasper’da düz iz %47,58, düz dalgalanma %30,76, dokulu iz %36,41, dokulu dalgalanma %12,14 azaldı. Renkli duvardaki sekiz koşulda ortalama dalgalanma %4,76 düşse de en büyük artış alternatif ağda 45 kare/s hızında 0,00657. [Işıkta](evidence/locklight.json) toplam düşüş %15,61. En kötü gerileme alternatif ağın renkli flash5 geçişinde. Mica dokulu yüzeyde ve ışıkta Jasper’dan daha düşük hata verdi. [Tüm ölçümler](evidence/lock_motion.json) içinde seyir, tepe, bölge ve süreler ayrı.

### CPU, hareket ve renk

[Bağımsız Fern sınavı](FERN.md) önceden sabitlendi. Aşağıdaki değerler FP16 → RGB8 kodlamasında Jasper’ın sonuçları. Diğer sahneler tekrarlanan kontroller. Her sahnede 32 farklı koşul var.

| Sahne | Açılma izi V3 → Jasper | İz kaybı | Son duruş RGB MAE V3 → Jasper | Duruş kaybı |
|---|---|---:|---|---:|
| Fern, ince dal ve ışık | 1,7407 → 1,6268 | 1 | 1,9444 → 2,7742 | 32 |
| Driftwall, dönen teller | 4,5429 → 4,0245 | 3 | 4,4472 → 5,4691 | 16 |
| Chase, takip | 3,7991 → 3,7708 | 15 | 3,9088 → 6,1003 | 32 |
| Glint, saç ve parlama | 1,3259 → 1,1200 | 6 | 1,5939 → 2,1874 | 32 |

- Fern’de yüzey değişirken merkez ve dört komşu aynı renk kaldığında Jasper’ın RGB hatası 1,8988 → 2,2754. 32 koşuldan 31’inde yükseldi. Aynı renkte yüzey değiştiren grupta V3’ün renk farkları sabitken 77 yeni renk adımı görüldü. Genel zamansal RMS 3,1516 → 2,9397 düştü.
- Jasper’da V3’e göre en büyük kare gerilemesi 30 × 22, 30 kare/s, ince ağ, faz 0 ve doğru vektörlerde 18. karede 1,7464 → 3,2024. Aynı koşulda 15. karede (21, 6) renk hatası 4 → 17. En büyük 5 × 5 alan gerilemesi 45 × 33, 50 kare/s, ince ağ, faz 1 ve bozuk vektörlerde 8. karenin (20, 13) merkezinde 2,6683 → 4,7776. İlk kare 0.
- [Uzun CPU dizisinde](evidence/long_lock.json) 48 × 27 ve 80 × 45, 30/45/60/90 kare/s, iki ağ ve iki fazda 24 saniyelik 32 koşul, toplam 43.200 kare var. Doğru ve bozuk vektörle duruşta ham RGB hatasının RMS değeri sırasıyla 5,3330 → 7,2556 ve 5,4526 → 7,2938. Her grupta 32 kayıp. Aynı sırada zamansal hata 0,7073 → 0,5060 ve 1,1391 → 0,8926. Bozuk vektörle bir koşulda zamansal kayıp kaldı.
- [Kod değişimi sınavında](evidence/lockprobe.json) yalnız P değiştiğinde dört yöntemde de beş güven düzeyi ve iki fazın her birinde V3’ün renk farkı sabit olan 162.196 örnekte bir kodu aşan yeni adım yok. Q veya P ile Q ters yönde değişince bu özellik kayboluyor. Ayrı 48 koşullu [kör sınavda](evidence/blind_lock.json) Jasper’da iki dalgalanma kaybı ve beş yeni adım var.

| Aday | 192 çizgi, iki renk | 192 çizgi, boş eş | 2.304 çizgi, iki renk | N1 | N3 | N3 kaybı / 288 |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0 | 0 | 0 | 7,61032 | 4,05875 | 0 |
| Shield | 196 | 260 | 2.862 | 8,77165 | 3,52203 | 104 |
| Mica | 94 | 72 | 854 | 7,69359 | 4,04997 | 204 |
| Flint | 46 | 52 | 660 | 7,60253 | 4,19216 | 232 |
| Slate | 48 | 52 | 652 | 7,60254 | 4,19217 | 232 |
| Jasper | 74 | 56 | 622 | 7,63752 | 4,25986 | 247 |
| Chert | 78 | 56 | 634 | 7,63752 | 4,25988 | 247 |

İlk üç sütun V3’ün renk farkları sabitken bir kodu aşan yeni renk olayı sayıları. Aynı koşulda birden fazla olay oluşabilir. [192 çizgi](evidence/lines_lock.json) ve [2.304 aktarım koşulu](evidence/transfer_lock.json) ayrı tutuldu.

### NVIDIA ve donanım

[NVIDIA karşılaştırmasında](LOCKENERGY.md) dokuz gerçek JPEG tek Witcher 3 sahnesinin üç stilini kapsıyor. Katsayılar için 96, değerlendirme için 288 ayrı bölge. Bu görüntüler önceki araştırmalarda da kullanıldı. Hareketli gerçek NVIDIA referansı ve ikinci oyun yok. Jasper N3’ten %4,96 daha uzakta. N3 renk hatası 2,7826 → 2,7912, ayrıntı hatası 2,7047 → 2,7177. Flint’in renk ve ayrıntı hatası daha düşük, toplam N3 hatası yüksek.

[Sekiz sayısal bankada](LOCKPARITY.md) 33.204.096 kanalda tüm yöntemler için FP16 ve RGB8 ayrımı sıfır. [Statik maliyet](evidence/cost-lock.json) V3’te 10.754, Flint ve Jasper’da 11.219, Slate ve Chert’te 11.237 aritmetik komut. Okuma 674, yazma 131, bariyer 15. Jasper’ın %4,32 aritmetik artışı doğrudan FPS karşılığı vermez. Gerçek RX 9070 XT oyunu, ortalama ve düşük yüzdelik FPS, kare süreleri, giriş gecikmesi, mikro takılma ve uzun süreli donanım kararlılığı ölçülmedi. Geçiş ve yayın yok.

[Gerileme kayıtları](evidence/lock_regressions.json) · [Sahne özetleri](evidence/lock_extra.json) · [19. seri için ortak yuvarlama](CELL.md) · [Bağımsız yeni sınav](RIDGE-SCENE.md)
