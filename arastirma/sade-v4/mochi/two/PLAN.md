# 2,00 · İki geçişin farkını kestirmek

Yalıtılmış V4 araştırması. Sadece iki geçiş ve sabit 2,00 için. İki ağın görüntülerine bakmadan yazılan deneme. Başarı ölçütü olarak sentetik ortalamayı kullanmıyoruz.

## Gözlemler ve iki hipotez

Bir karede iki geçişten yalnız birini ağ yeniler. O geçişin RGB artımı F, paylaşımlı belleğe yazılmış yarım hassasiyetli kopyası N, iki kare önceki eş fazın taşınmış artımı O, diğer fazın bir kare önceki taşınmış artımı G, güven t. İlk sıfırlamada ağ iki geçişi de günceller. Artımlar burada RGB8 kodu ölçeğinde ifade edilir.

Merkezin güvenini s² = 3 + ‖N‖²/16 ve c = t² s² / (s² + ‖N−O‖²) olarak al. Gürültü payı kanal başına bir kod, göreli pay dörtte bir. Geçersiz veya görüntü dışına taşan merkez hareketinde ve sıfır güvende merkez geçmişi kullanılamaz. Güven bir ve N=O iken c=1. Geçerli sabit çiftin iki farklı ölçümü de tam kalmalı.

* **Rota** yalnız merkezde diğer geçişin artımını tahmin eder. Doğrudan ölçü G, belirsizliğin yerel tahmini F. Ağırlıklar c ile 1−c.
* **Aralık** iki zaman aralığında değişimin yaklaşık doğrusal olabileceğini varsayar. Diğer geçişin bugünkü kestirimi H = G + (N−O)/2. Merkez güvenilmezse sekiz çevre merkezde Hᵢ−Nᵢ farkını ölçer. Güven cᵢ, renk farkı ΔX ve ağ artımı farkı ΔN ile wᵢ = cᵢ/(1 + ‖ΔX‖²/64 + ‖ΔN‖²/16)². Farkın karesi ‖Hᵢ−Nᵢ‖², 3 + ‖N‖² ölçeğinde Cauchy ağırlığıyla ayrıca sınırlandırılır. Bir birim ağırlıklı sıfır faz farkı önseliyle ortalama fark F'ye eklenir. Merkez H ve bu kestirimin ağırlıkları c ile 1−c.

Her ikisinde de RGB için tek katsayı kullanılır. F olduğu gibi saklanır. Yeni tahmin geçmişe yazılmaz. Sıfır destekte tahmin de F, yani iki tam artım. Yuva sırası ve iki özgün post işlemi korunur. V3 çıkışı, eski gösterim hesabı, kareye veya şiddete özel karışım yok.

## Sınırlar ve denetim

Küçük CPU bankası 512 dünya merkezi, iki ilk yuva, iki analitik geçiş ilişkisi, sekiz ardışık kare. Karanlık yüzey ve karşıt çizgi üzerinde sabit çift, doğrusal değişim, anlık ışık, yeni açılma, geçersiz kılavuz, yanlış kabul, yalnız G hatası ve taze artım bozulması ayrı tutulur. Geçişlerin aynı karede gözlendiği sentetik başvuru ve basit saklama denetimi kullanılır. İlk yaş ve kalan yaşlar, ham hata, FP16→RGB8 sonrası iz, renk farkı, gölge, çizgi eğimi, doygunluk, zamansal değişim ve gerçek etki enerjisi raporlanır. Koşul başına kayıplar korunur.

Öncelikli gerçek sınama adayı sekiz komşu kullanabilen Aralık. Seçim puanlara bağlı değil. Sınama yalnız yanlış taşıma durumunda kalan hatanın ve tam destekte özdeşliğin sınırlarına ışık tutar. Doğru O ve yanlış G, geçerli durağan çiftten tek merkezde her zaman ayırt edilemez. Gerçek ağın taze cevabına karışmış geçmiş izini yalnız gösterim hesabıyla gidermek garanti edilemez. Small, Silver, fiziksel kart ve oyun kıyası burada yürütülmez.
