# Ölçülen ağ cevabının doğru girdiye taşınması

3,00 boyunca [Variance](WEIGHTSTATS.md) üzerine üç bağımsız kestirim. Yalnız g_new pozitif, gruplu, boşluk sıfır, v4_valid yanlış ve dört yakın komşunun X'i merkezle birebir aynı ise. Bu katı yerel sabitlik koşulu renk ve yapı taşımayı önlemek için. X ve komşu renkler aritmetik olarak karıştırılmayacak. İlk koşulda başarısızlığa göre sıra dışı girişler için ayrıca mimari aranacak.

I ağın gerçek girdisi, J ölçümü, d=J−I. İlk geçiş için z=X, ikinci için z=post(0,X,X+D(X)). Sınıra yakın koruma τ=1/255². Güç ve post yolu değişmeyecek. Üç modelin de D(I)=d özelliği var.

1. Odds. Sabit logit farkı. D(z)=d [z(1−z)+τ] / [I(1−I)+(z−I)d+τ].
2. Curve. Uçları sabit bir kuadratik. Aynı pay korunur. Paydadan (z−I)d terimi çıkarılır, yalnız payda değişir.
3. Bridge. İlk çağrı her yuvada Curve. Yuva 1’de merkez güveni iki ölçümün birlikte kullanılmasını belirler. Merkez güvenilirken son iki ölçümü (O,N) koru, güvenilir değilken Curve ile yeniden değerlendir. Yuva 0'da O önceki hatalı cevaptan gelebilir, orada Curve korunur.

Plum, V3, Aspen ve Variance ile aynı dört sahnede iki ağ ve iki eş. Ham RGB8, altı açık yaş, ilk adım, bütün geçişler ve uzaysal farklar kaydedilecek. Gösterim dışındaki durum değişmeyecek. Kayıp koşulları ayrı gösterilecek. Matematik sayısı FPS olarak yorumlanmayacak. Bu tur geliştirmedir. Saklı Phaseveil bu üç yöntemin seçiminde kullanılmayacak.
