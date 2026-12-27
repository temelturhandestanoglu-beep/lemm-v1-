# Geçerlilik eşiğinin iki yanında · Ölçüm öncesi tanım

[Stillpair](STILLPAIR.md) geçerli geçmişte iki duvar öncesi değere birlikte yarı yaklaşmanın iz kazancını gösterdi. [Pairlimit](PAIRLIMIT.md) o adımı 1 kodla sınırladığında dokulu duvar ve aydınlanmada ilk geçerli geçişin kare hatası azaldı. Sonraki geçerli geçişlerde geri arttı. Ayrım için Beech'in yerel gösterim yolunda iki yeni işlem sınanacak. Sonuçlar görülmeden bu sayfa sabitlendi.

## Mevcut bilgiler

* joined içinde n = g_new, beş konumun açılma bilgisinin ortalaması g_late üzerinden başlar. Geçmiş geçerliyken n = min(1, 1,5 g_late). Geçersizken çevre desteği n'yi yükseltebilir. Çizgi bilgisi yoksa gösterimde n sıfırlanabilir. Bu işaret geçen kare sayısı değildir. g_here tek konumun işaretidir.
* u = kırp(g_used, 0, 1). Geçerli geçmişte 1. Geçersizken benzer renkte dokuz konumun ağırlıklı güvenidir. Merkezin güveni veya bir önceki karenin geçerliliği sayılamaz.
* v4_change = 0 geçersiz geçmişte ve hareketsiz merkezde önceki girişle eşitlikten gelebilir. Geçerli geçmişte ayrıca yüksek uyumla erken dönüş bu değeri yazar. Bu nedenle hareket sınırı da korunacak.

## Ortak koşul ve iki model

Güç 3,00 ve grup içi çalışma, n > 0, v4_gap = 0, hareket uzunluğu 0,25 pikselin altında ve v4_change = 0 birlikte aranır. Diğer durumlarda w = 0. Önceki yarı taşımadan farklı olarak çevre henüz geçersizken de sabit merkez ve pozitif u ile işlem yapılabilir. Ham geçmiş görüntüsü okunmaz. Sadece hazır iki çifte bakılır.

P,Q duvar düzeltmesinden sonraki ilk ve ikinci geçiş. P₀,Q₀ duvar işleminden önceki g_first ve g_both değerlerinin [0,1] aralığına kırpılmış hâli. Her iki modelde P′ = mix(P,P₀,w), Q′ = mix(Q,Q₀,w). D = 255 max(‖P₀−P‖∞, ‖Q₀−Q‖∞).

1. **Kısmi destek** için w = u/2. Geçerlilik açılmadan önce çevredeki kısmi desteği hesaba katar. Geçerli geçmişte önceki yarım taşımanın aynısıdır.
2. **Yaşa bağlı sınır** için w = (u/2) n / √(n² + (D/2)²). Gösterimde duvarla karışımın kuvveti n ile ölçekleniyor. D/n yaklaşık sabitse ek oran da sabit kalır. Böylece yalnız ham adımın yaşla küçülmesi üst sınırı serbest bırakmaz. Gerçek sayılarda wD ≤ un kod. n > 0 olduğundan payda pozitif. Bu sınır son RGB8 çıkışını kapsamaz.

İki modelde de ek görüntü okuması, eşzamanlama veya geçmişe yazım yok. Ton, güç, hareket ve renk koruması değişmez. Ayrı bir tanı kopyası yalnız mevcut işaretleri geçici gösterim dönüşüne kodlayacak. Bu kopya kalite hesabına katılmayacak.

## Ölçümler

Önceki iki ağ ve dört koşulda altı yaş boyunca V3, Beech, sabit yarı ve iki tanı. Düz 30 ve 60, dokulu 30 ve koyu aydınlanma. İşaretli hata aynı yöntemin olaysız eşine göre ölçülür. Ortalama iz, zamansal RMS, sıfırdan uzaklaşma ve dönüş, geçersizden geçerliye ve geçerliden geçerliye geçişler, faz, tam ve kısmi yaş ile destek ayrımı kaydedilecek. Tek piksel ve aynı yaşta 5 × 5 en yüksek zamansal kare hata artışı, önceki kötü konumlar ve yeni tepelerle karşılaştırılacak. Eski kayıtlardaki eşikler korunuyor. Tanı aday seçimi, eğitim veya donanım sonucu değildir.
