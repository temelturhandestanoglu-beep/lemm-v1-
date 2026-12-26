# Bir kodluk değişim hangi durumda büyümez?

A ve B ekrana gelen birinci ve ikinci katkıları gösterir. Burada birim, 0 ile 255 arasındaki bir RGB kodudur. Küçük harfler ilgili katkının yarısının ±4,9725 aralığına kırpılmasıdır. `da` ve `db` dört komşunun ortalamasından merkez çıkarılarak bulunur. Hesap yalnızca tam destek, 3.00, sabit giriş rengi, sabit komşular ve sabit B için yapılmıştır. V3 tabanının, eksik geçmişin veya son ekran kuantalamasının davranışı bu kapsamın dışındadır.

## Ağırlık ve duyarlılık

```text
w = smoothstep(2, 3.5, min(abs(a.r), abs(a.g), abs(a.b)))
P = 0.1875 a + 0.375 b − 0.125 da + 0.875 db
Q = 1.25 a − 0.75 b + 0.875 da + 0.25 db
Soft  = P + w (Q − P)
Guard = P + w clamp(Q − P, −L, L)
```

Dört komşu sabitse ham A’daki kanal başına en çok bir kod değişim, a’da en çok 0,5 kod oynama yapar. Komşu ortalaması sabit olduğundan da ters yönde aynı miktarda değişir.

- P en fazla 0,15625 kod değişir. Q en fazla 0,1875 kod değişir. Q − P en fazla 0,03125 kod değişir.
- Ağırlığın normalize edilmiş girdisi en çok 1/3 değişir. Kübik yumuşatma için bu uzunlukta en büyük fark merkezde oluşur. S(2/3) − S(1/3) = 20/27 − 7/27 = 13/27.
- Çarpım farkını ikiye ayırınca parlak düzeltmedeki mutlak değişim en fazla 0,15625 + 0,03125 + (13/27) L olur. Kırpma bu sınırı büyütmez.
- Guard’ın koyu formülünde merkez katsayıları ana terimde 0,085 ve renk teriminde −0,1725’tir. Renk ortalaması çıkarılınca bir kanal için mutlak katsayılar toplamı 0,145 eder. Değişim en fazla 0,0725 koddur. Girdi sabitken koyu ve parlak ağırlıkları da sabit kalır. İki kolu karıştırmak büyük sınırı aşmaz.

L = 1,50 için üst sınır 0,9097223 koddur. Bu, ek düzeltmenin değişimi için yeterli bir sınırdır. Ekran çıktısı bir kod değişir veya hiç titreme olmaz sonucu çıkmaz. A ve B aynı anda değiştiğinde, hareket olduğunda veya kart farklı yuvarladığında deney ayrıca tekrarlanmalıdır.

## İki farklı sayım

`sensitivity.py` her stilde 50.244 merkez ve onların dört komşusunu inceler. Altı piksel aralıkla yerleştirilen merkezler birbirine değmez. A ve B ayrı ayrı, her iki işaretle, RGB’nin tamamına aynı anda birer kod eklenip çıkarılarak sınanır. En kötü mutlak fark önce işaret ve kanal, komşularda ayrıca yön üzerinden alınır.

`clampstudy.py` farklı bir taramadır. Üç stil, dört bölge grubu ve grup başına 373.248 konumla 4.478.976 örnek elde edilir. Her merkezde A, RGB’nin üç kanalında birlikte ±1 oynatılır. Komşuları ve B sabit tutulur. Değişen ek düzeltmenin en büyük mutlak farkı saklanır. Böylece sınırlama doğrudan Soft ile karşılaştırılır. Büyük tarama birinci testin daha seyrek örgüsünden daha yüksek tepe yakalayabilir. Her iki tarama da aynı oyun karesini kullanır.

CPU sınırlarının 1,00 ve 1,67 seçenekleri için ayrı Vulkan koşusu yok. 1,50 seçeneğinin koyu yanıtı değişmeyen shader karşılığı Guard’dır. Plain aynı parlak sınıra önceki Pulse’un koyu dalını, Fence ise merkezde ayrıca renk farkı koşulunu ekler.
