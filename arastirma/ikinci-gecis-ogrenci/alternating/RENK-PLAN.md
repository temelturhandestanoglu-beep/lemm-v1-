# Ekran rengi deneyi için ön karar

Temel [Sade 41f5f013](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/41f5f01395b56c863d442646bf54c48f5689cfde/arastirma/claude-ogrenilmis-gecis/model/sade.py). Büyük Silver, otomatik maske açık. Yalnız son ekran hesabı değişir. Sade'nin sakladığı iki katkı, ağ girişi, geçmiş ve sayaç bağımsız olarak denetlenir. Sınav ve seçimde R1 ve R2 tohumları sırasıyla t+1009 ve t+2027. Birim kod², küçük değer iyi. [Önceki temel ölçüm](SADE.md) burada kontrol olarak kullanılır.

## Seçim

Yalnız 0–7 numaralı sekiz hareketli eğitim dizisi ve aynı sekiz dizinin nesnesiz tekrarları kullanılacak. Her dizide 0–2 ısınma, 3–9 puanlama. Mevcut A/B ve referans kayıtlarından ekran hesapları karşılaştırılacak. Gerçek ışık ve açılma etiketleri yalnız puanlamada kullanılacak.

Dört son terim (a özgün, b yalnız ortak bileşen, c ortak 0,6 ve renk 0,3, d komşu dolgunun renk yönüne sınırlama) üç ekran davranışıyla çaprazlanır. İlk davranış Sade'nin özgün dolgusunu korur ve dört renk seçeneğini tek başına karşılaştırmaya yarar. Diğer ikisi hareket ve çevre yapısıyla ışığı açılmadan ayırır, ekrandaki katkıyı ya taşır ya da ışık oranıyla ölçekler. Ağ her durumda özgün dolgusunu alır.

İki işi de içeren sekiz birleşimden yalnız biri sınavda çalışacak. Eğitimde tam kare hatası, ilk açılış ve 1–6 yaş eşlenmiş iz hatası, tam kare titremesi Sade'yi aşmamalı. Bütün görüntünün renk hatası ham taşımayı aşmamalı. Koşulları geçenler arasında en düşük tam renk hatası seçilir. Eşitlikte sırasıyla olay renk hatası, ekran hatası ve yöntem adı kullanılır. Geçen olmazsa en kötü bağıl aşımı en küçük olan birleşim sadece tanı için sabitlenir. Eğitimde başarısız bir yönteme uygulama önerisi verilmez.

## Sınav

Seçimden önce 18 sınav dizisinde hiçbir yeni seçenek çalıştırılmayacak. Seçilen kural ve kaynak dosyaları GitHub'a kaydedildikten sonra tek sınav yapılacak. Ekran, tam renk ve tam titreme koşulları ortak 8 ve yerel 10 gruplarında ayrı ayrı denetlenecek. İz için önceki deneydeki aynı üç eşlenmiş yerel tekrar, hem ilk açılma hem 1–6 yaş grubu kullanılır. Ortak görüntülerde nesnesiz eş yoktur. Olay titremesi ve renk dahil alt gruplar, en kötü sahneler ve ışık ayrıca raporlanır. Aynı veya daha düşük hata koşulunda yuvarlanmış gösterim değerleri kullanılmaz. Bir ana koşul dahi başarısız olursa hiçbir seçenek önerilmez. Geri dönüp başka bir adayı denemek veya eşiği değiştirmek yoktur.

Ürün, menü, sürüm, ağ ve Claude'un dalı değişmez. Sınav çıktıları yalnız sayısal araştırma kaydı olarak saklanır.
