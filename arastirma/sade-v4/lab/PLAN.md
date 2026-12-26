# A ve B için karar

V3 1,00, 2,00 ve 3,00 sabit. İki aday yalnız geçici shader dosyalarıdır. V3 1,00 gerçek tek geçişe karşı ayrıca ölçülür. A ve B bu uç değeri değiştirmemeli. NVIDIA adına tek geçiş vekil kabul edilmeyecek.

- **A** yalnız 3,00'da tahminler çeliştiğinde yeni açılan koyu yüzeyin pozitif ek kazancını kısar. 2,00 tamamen sabit.
- **B** 2,00 ve 3,00'da komşu bilgisi varsa aynı yüzeyin pozitif parlaklık taşmasını üç kodla sınırlandırılmış ortak RGB düzeltmesiyle azaltır. Yeni doku okuması yoktur.
- İlk sahneler 0 ve 1. Ayrı karar sahneleri 2 ve 3. Efekt sonrası 4–7 aynı arka planla beyaz ve kırmızı geçişlerdir. Hareketli nesne 540 piksel/saniye hızda, sabit desenli duvar önünde. 30, 45, 60 ve 90 Hz karşılıkları 18, 12, 9 ve 6 piksel. Sahne 3'te 3,00 derinlik kılavuzu alır. 1–3'te ilk üç karedeki ağ etkisi testte yerel olarak kaldırılır. 0'da bu yapılmaz. İki ağ da deterministik test fonksiyonudur.
- Yeni açılmış alanda iz ve alan düşmeli. Hiç kapanmamış kontrol, en kötü tepe, renk, basamak, titreşim veya ilk iki temiz kare gerilerse aday elenir. Karar sahnelerinden biri kötüleşirse ortalamayla kurtarılamaz. Başarılı derleme veya değişmeyen resim araştırma başarısı sayılmaz. Koşu sırasında geçiş, giriş veya sıfırlama işaretleri değişirse koşu durur.
