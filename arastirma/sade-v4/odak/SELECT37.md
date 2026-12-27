# PRISM37 · Seçim ön kaydı · Güç 3,00

[Kapalı sınav önerisi](PRISM37-PLAN.md) · [Önceki sıra](SELECT34.md). İlk tam görüntü, maske, piksel veya adres üretilmeden önce bütün girdiler, kod, ikililer ve yöntem listesi sabitlenir. PRISM37 ve Cut sonuçları seçime girmez. Birincil kontrol V3, ikinci kontrol Mast. İki kontrol zaten sınavda yer alacağından aday olamaz.

İlk 52 ve artık geliştirmeye açılmış 12 Drift koşulunda aynı tek programı değerlendir. Adaylar ve tam eşitlikte öncelik, eskiden yeniye aynı ailelerin kendi sırasını korur.

1. [Davit, Cleat](MAST35.md). Mast ikinci kontrol.
2. [Spar, Yard, Jib](SPAR36-PLAN.md).
3. [Ballast, Fender, Mooring](BALLAST37-PLAN.md).

Bu kilit sırasında Davit ve Cleat'in 64 koşulu, ikinci ailenin 44 koşulu biliniyor. İkinci ailede Harbor ham yakalaması var, Drift yakalaması sürüyor. Üçüncü ailede yalnız ilk sekiz koşul için çalışma başlatıldı. Bu 64 koşul bağımsız sınav değildir.

Eksik, kimliği uyuşmayan veya denetimi geçmeyen tek bir aday varken seçimi yapma. Her programın 8 alan denetimi, 44 ve 52 eşliği, 52 ve 12 için her biri ayrı kontrol edilmiş GLSL ve iki SPIR-V kimliği, V3'ün aynı kontrol çıktıları, aynı koşul ve adresler gerekir. Kaynak, kayıt ve puan özetlerini ve derleme dosyalarını denetle. Gösterim şiddeti 3,00 kalır.

Küçükten büyüğe sıralanan anahtarın sırası aşağıdadır. 52 ve 12 için ayrı sonuçlar da saklanır.

1. Herhangi birinde iz MAE, dalgalanma RMS veya karşıt renk RMS değeri V3'ün üstünde olan koşulların toplam sayısı. Aynı koşul bir kez sayılır.
2. V3 rengi sabitken yeni renk sıçramalarının toplamı.
3. Yeni taşma işaretlerinin toplamı.
4. Bütün koşullardaki en yüksek tek piksel hareket enerjisi. İki kümenin tepesinin büyüğünü al.
5. Yalnız tam eşitlikte yukarıdaki sekiz yöntemlik sıra.

Bir programı kapalı ölçüme taşımak ürün yeterliliği anlamına gelmez. Bu sıralama tek bir zayıflığı geçerli saymaz ve başarısızlığı ortadan kaldırmaz. İlk açılış sonrasında tekrarlar geliştirmeye aittir.
