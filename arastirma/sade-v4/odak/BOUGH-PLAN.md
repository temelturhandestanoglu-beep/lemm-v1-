# 22. seri · Bough · İki katkıyı birlikte düzeltme

Ön kayıt, yalnız 3,00. [Latticewall](LATTICEWALL-SCENE.md) girdisi önceden b50d304 kaydında sabitlendi. [Ölçüm kodu](latticewall.py) ve dört aday sabitlendikten sonra hareket ve ayrılmış görüntü sınavlarını açacağız. 2,00 ve 1,00 aşamaları bekliyor. V3 yalnız ölçüm referansı.

## Renk ve parlaklık

X giriş, P ve Q iki geçiş. Renk için her kanalda P − X artışına altı parçalı, 0 ile 1 arasında eğimli bir eğri uyguluyoruz. Kırılmalar −24, −6, 0, 6, 24 kod. Üç değerin ortalaması çıkarılıp ortak parlaklık eklenir. Kutu sınırları korunur. Yuvarlama için ek taşıma yok. İki parlaklık kuralı seçildi.

- Hazel ve Holly, [Boughfit](boughfit.py) slope/12. 130 terim arasından 12 terim ve altı renk eğimi. Faz 0’da 96 eğitim bölgesiyle birlikte 4.096 sentetik merkezin P hareketlerinin karesel etkisi küçültüldü. Bu taramada yedi aşamada üç stilin 15 koşulunu sağlayan en kısa seçenek. Ayrıntılar [kayıtta](evidence/boughfit.json).
- Aspen ve Rowan, [Branchfit](branchfit.py) broad. 16 ortak terim ve iki katkının uyuşmadığı noktalarda altı ek terim, altı renk eğimi. Önceden dondurulmuş [sentetik seçim](evidence/branchfit.json) korundu. 49.152 sentetik P hareketinde bir kodu aşan tek ham olay kaldı. Önceki tanı bankasında Q ve ters hareketin halen kayıplı olduğu biliniyor. Bu sonuçlar eğitim ve geliştirme alanına aittir.

## Geçerli geçmiş

[İki katkının yarı aktarımı](STILLPAIR.md) düz koyu yüzeydeki dalgalanmayı düşürdü. [Adım sınırı](PAIRLIMIT.md) bazı hataları ileri taşıdı. [Çevre desteği gözlemi](PAIRAGE-PLAN.md) geçersiz merkezde de yüksek olabiliyor. Bu dört adayda iki değeri birlikte taşıma yalnız geçerli geçmiş, sıfır boşluk, grup içi, 0,25 pikselden az hareket, v4_change sıfır ve n = g_new pozitif iken etkin. n bir açılma ağırlığıdır. Geçmişin kaç karelik olduğunu doğrudan bildirmez. Erken dönüşte v4_change ölçüm yapılmadan sıfır olabiliyor.

D, güncel karede duvar düzeltmesinden önceki ve sonraki iki çift arasındaki en büyük mutlak kanal farkı, RGB8 kodu. Her iki değere aynı w = 0,5 n / √(n² + D²/4) uygulanır. w D en fazla n kod ve w en fazla 0,5. Aynı pikselde duvar işleminden önce hazır olan P₀, Q₀ yönüne gidilir. Bu sınır sonraki gösterim ve saklamayı kapsamaz. Ek görüntü örneği, bariyer veya geçmiş yazımı yok. Bu işlem tam Vulkan hattında ölçülür. CPU sahne vekilleri ve tek piksel eşlik deneyi yalnız gösterim hesabını ölçer.

## Eksik katkı

Güncel katkı f, diğer katkı r, boşluk b. Eksik gözlemin hatası e = r − 0,6 b f − (1 − b) f. Önceki düzeltme d₀ = 0,4 b f − R e, R = 4 b (1−b) ‖e‖² / (‖e‖² + V). V önceki faza bağlı varyans.

Hazel ile Aspen d₀ kullanır. Holly ile Rowan yalnız geçmiş geçersizken ek olarak k = kırp(n,0,1) (1−b) maks(0,−e·f) / (‖f‖² + ‖e‖² + V) hesaplar. Diğer durumlarda k = 0. Son adım d = d₀ + k (f−r−d₀). Bu, hatanın henüz çıkarılmamış kısmından k oranında daha çıkarır. Bir açılma anında diğer katkı beklenen yönden geride kaldığında veya ona karşı çıktığında etkindir. İki kat iç çarpım mutlak değeri iki kare toplamını aşamaz. Böylece k ≤ (1−b)/2. Renk aktarım payı b+k, diğer sınırlar aynı kalır. Her çift tam güven, sıfır güven veya sıfır açılma ağırlığında aynı çıktıyı vermeli. Aktif k ile geçersiz geçmişin RGB’sine bakılmamalı.

[Kaynak](boughmodel.py) · [Gölgelendirici](boughshader.py) · [Sabit katsayılar](boughplan.py). Her adayın gerilemeleri ayrı sayılacak. Eğitim sonucu geçiş kararı vermeye yetmez. Hareketli NVIDIA kaydı ve fiziksel RX 9070 XT sonuçları bulunmuyor.
