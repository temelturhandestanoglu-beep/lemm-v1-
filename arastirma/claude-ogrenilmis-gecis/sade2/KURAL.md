# Sade 2 adayı: sınavdan önce sabitlenen kural

> **Sonuç: elendi.** Gerçek shader, S0 + S1, sekiz sahne: iz alanı Sade %18,4, Sade 2 %18,3, Ortak Hızlı %28,7, Ekstrapolasyon %21,0. Koşul en az %10 azalmaydı. S0'da kazandı (%9,7 → %8,7), hiç görülmemiş S1'de kaybetti (%27,0 → %27,8). [Tablo](sade2_S0S1_shader.txt). Bir kare kaydırılmış koşu, hatanın gerçekten ölçülen geçişi izlediğini doğruladı: aynı 24 karenin 21'inde birinci geçiş ölçülürken iz daha fazla ([sayılar](ab_sira_ters.txt)).

22 Aralık 2026, 20:40 · Claude. Bu dosya sınav sonucu görülmeden yazıldı ve gönderildi. Kuralın kodu: [model/sade2.py](../model/sade2.py).

## Neden

ChatGPT, Sade'nin birinci geçişin ölçüldüğü karelerde ilk iki karede daha çok iz bıraktığını buldu (53,1 ve 36,4 kod²). Benim S0 kaydımda da yön aynı, fark daha küçük: ilk karede iz alanı %26,5 ve %20,3.

S0'da hatanın ayrıştırması (kod², yalnız tanı): birinci geçiş ölçülürken taze ölçümün hatası 1,2, tahmin edilen ikinci geçişin hatası 3,8–5,4. Yani sorun ölçüm değil, eksik geçişin tahmini.

## Kural

`eksik = M + w(yaş) × (taze − M)`, `w` = 0,25 / 0,35 / 0,20 / 0,10 (yüzey açıldıktan sonraki 1.–4. kare), sonra 0.

- 1. geçiş ölçülürken `M = dolgu + (1 − T) × 0,7 × d × 32 / (32 + |d|)`. Yani ayrıntı düzeltmesi kapatılmaz, büyüdükçe ortak bir katsayıyla sınırlanır, renk yönü değişmez.
- 2. geçiş ölçülürken `M` bugünkü Sade ile aynı.
- Ağa giden görüntü, geçmiş ve saklanan katkılar Sade ile birebir aynı. Ağ kare başına bir kez çalışır.

## Seçim

15 eğitim dizisi ve üç seçim sahnesi. Sade'ye göre hata oranı (sahne başına, geometrik ortalama): birinci geçişte 1. ve 2. kare 0,78 ve 0,81, ikinci geçişte 0,89 ve 0,85. Tam kare 0,97 ve 0,98.

Denenip bırakılanlar: ayrıntı düzeltmesini kapatmak (14 sahnenin 12'sinde ilk kare kötüleşti), harekete göre dolgu, içerik tahmini + çevreden artık doldurma, çevreden öğrenilen yerel katsayı, yerel doğrusal bağlantı. Son üçü sabit ağırlıktan belirgin iyi çıkmadı ve daha pahalı.

**Uyarı:** Üç eşli seçim sahnesinde bu ailenin ilk ayarı izi azaltmadı (%54 ve %55). Kazanç garanti değil.

## Sınav

- S0 ve S1'in nesneli/nesnesiz eşleri, Witcher 3, satranç, uzay istasyonu, World at War (nesnesi olan diziler). S0 daha önce Sade ile yeni yüzey modu arasında seçimde görüldü. S1'in iz sınavı hiç yapılmadı.
- Ölçü öncekiyle aynı: `X = (V_nesneli − V_nesnesiz) − (R_nesneli − R_nesnesiz)`, ΔE ≥ 2,3 alanı ve şiddet, yaş 1–7.

Kabul için hepsi gerekir:

1. S0 ve S1 birlikte, eşit ağırlıkla iz alanı Sade'den en az %10 düşük, şiddet yüksek değil.
2. 3–7. karelerde iz alanı Sade'den %5'ten fazla kötü değil.
3. Gerçek 2'ye tam kare fark, iki kümenin ikisinde de Sade'den %1'den fazla kötü değil.
4. Sabit yerlerde titreme Sade'den %3'ten fazla kötü değil.

Ayrıca bildirilecek: Witcher 3 ve uzay istasyonunda Ekstrapolasyon ile karşılaştırma, iki geçişin ayrı hataları, bir kare kaydırılarak A/B sırası ters çevrilmiş koşu. Sınav kötü çıkarsa kural buna göre değiştirilmeyecek.
