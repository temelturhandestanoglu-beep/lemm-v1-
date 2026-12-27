# İki katkı arasındaki farkın yerel denetimi

[22. serideki](BOUGH-PLAN.md) Aspen ve Rowan aynı geniş parlaklık ve renk hesabını kullanır. Geçersiz geçmişte Rowan ayrıca k ile eksik katkıya müdahale eder. [Yüzey kaydında](evidence/surface_bough.json) alt ağın düz duvarında bu müdahale tek fazda açılarak ek adımlara neden oldu. Yeni iki tanıda, karşıt yöndeki hatanın ne kadarını önceden bulunan bir katkı farkının açıklayabildiğini sınayacağız. Sonuçları görmeden iki yöntem de bu sayfada sabitlendi.

## Ortak ölçü

Bir pikseldeki iki katkının farkı d, onu açıklamaya çalışan fark v olsun. İki vektör de o anki faz sırasıyla güncel katkı eksi diğer katkıdır. Kullanılacak açıklama oranı

    h(d,v) = kırp(1 − ‖d−v‖² / maks(‖d‖², 10⁻¹²), 0, 1)

Paydadaki alt sınır normalize renk biriminde sıfıra bölmeyi önler. Sıfırdan farklı olağan genliklerde v = d ise h = 1. Tahmin hatası sıfır vektörü kullanmaktan az değilse h = 0. Her iki tanı da yalnız Rowan'ın mevcut ek düzeltme katsayısını 0 ile 1 arasında bir oranla çarpar. Hem taşıma adımında hem de renk ağırlığında yeni katsayı kullanılır. Temel boşluk onarımı, güç 3,00, geçerli geçmişteki duvar işlemi, ton ve RGB sınırları korunur.

## A · Duvar öncesi çift

Duvar işleminden önceki P₀ ve Q₀ kırpılmış g_first ve g_both değerleridir. X güncel giriş. İlk fazda v = (P₀−X)−(Q₀−P₀), ikinci fazda bunun ters işareti alınır. d = f−r aynı yönde, mevcut gösterim çiftinden hesaplanır. İki fark da post işleminden geçmiştir.

    kA = k (1 − h(d,v))

Bu açıklama aynı karede duvar işleminden önce var olan farkı ölçer. Önceki karenin gerçek RGB hatası bilinmiyor. İki çift aynı yanlış katkıyı paylaşıyorsa yararlı düzeltme de bastırılabilir.

## B · Yerleşmiş çevre

Duvar hesabının zaten ürettiği shown dizisi ve wall_here sonucunu kullanır. Duvar uygulandıktan sonra post öncesi d = shown[slot]−shown[1−slot], v = wall.own−wall.its. Bu iki vektör aynı ham katkı birimindedir. Destek s = kırp(wall.known,0,1).

    kB = k (1 − s h(d,v))

Yerleşmiş duvar bulunamazsa k korunur. Duvarın bilgisi başka bir konumu temsil ediyorsa yanlış bir fark desteklenebilir. Hesaplanmış veriler yerel değişkenle iletilecek. Ek görüntü okuması, geçmiş yazımı veya bariyer konmayacak.

## Denetimler

İki ağda düz 30, düz 60, dokulu 30 ve koyu aydınlanma, olay ve olaysız eşiyle 12 kare, aynı merkezdeki altı açık yaş. [Bough yüzey](boughsurface.py) kaydının V3, Beech, Aspen ve Rowan çıktıları özetleriyle bağlanacak. Yeni iki yerel Vulkan kopyası ve en az bir tekrarlanan kontrol aynı düzeni kullanacak. Orijinal k pozitifliği ve geçerli duvar koşulu önceki işaret kaydından alınacak. Yeni tanılar ek okuma olmadan sadece k'yı değiştirir. Orijinal k sıfırken ve olaysız eşte Rowan'dan ayrılan kanallar ayrıca denetlenecek.

Her satırda ortalama mutlak iz, zamansal RMS, sıfırdan uzaklaşma, açılış ve kapanışların zamansal kare hata farkı, aynı yaştaki kötü tek piksel ve 5 × 5 pencereler kaydedilecek. Rowan'ın Aspen'e göre kötüleştiği geçişlerde geri alınan ve kalan kayıp ile daha iyi olduğu geçişlerde kaybedilen kazanç ayrı sayılacak. Yerel tepelerin ve ışıkta olası kayıpların üstü ortalamayla örtülmeyecek. Bu bir yazılımsal Vulkan tanısıdır. Yeni aday, eğitim, geçiş eşiği, süre veya fiziksel oyun ölçümü yoktur.
