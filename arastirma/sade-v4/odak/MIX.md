# Dördüncü tur • Ölçüm uyuşmazlığı

İlk üç seride aynı anda hem yerel renk olayı hem de ortalama renk gerilemesi sıfır olan bir aday çıkmadı. Grad koyu yerde yatay hatayı düşürdü. Secant düz koyu duvarın ilk yerel Vulkan koşusunda ortalamayı düşürse de bazı hızlarda kötüleşti. Yerel koşudaki V3 kontrolünün tam tekrar sorunu nedeniyle ilk gözlem kabul kanıtı sayılmıyor.

## Geliştirme ve bağımsız sınama

[378 bileşim](evidence/grid.json) ile [1.008 karşı deneme](evidence/impulse.json) yalnız önceden görülmüş çizgilerin merkezleri ve ölçümleriyle tarandı. Bunlar CPU'da tekil giriş üçlülerinin tekrar kullanıldığı, bütün kareyi işlemeyen tanı deneyleridir. Eksen'in dikey, yatay ve çapraz çizgileri artık tümüyle geliştirme grubudur. Üç ayarda FP16 → RGB8 sonrasında hem renk hem boş yüzey karşılaştırmasında yeni adım sayısı ve RMS değeri gerileyen koşul sayısı sıfırdı. Bu tarama yalnız karanlık bölge formülünü ölçtü. Grad ile karışım daha sonra eklendi. Sıfırın yeni koşullara taşınacağı varsayılmaz.

A ve B artışları için eğrilik C = min(A² / max(X, 6/255), |A| / 2). İki artışın farkı A + 0,4 C − B şeklinde ölçülür. Bu farkın etkisi en fazla üç kodla sınırlandırılır. İlk üç seçenek bu farkı 1/2, 5/8 ve 3/4 ağırlıkla kullanır. Düşük ışıkta girdi rengini aynen taşıyıp ölçülen ek renk değişiminin 9/16'sına güvenirler. Bu işlem doğrudan girdi doygunluğunu ölçeklemese de gerçek renk etkisini kaybetme riski taşır. Renk genliği ve N3 renk hatası kötüleşirse sonuç kabul edilmez. Dördüncü seçenek yalnız uyuşmazlığa müdahale eder, toplam renk değişimine dokunmaz. Aydınlık veya renkleri birbirinden uzak merkezlerde Grad kestirimine yumuşak geçiş uygulanır. Hiçbirinde V3 çıktısı yoktur.

Dört seçenek de 48 [yeni koşul](BLIND.md) görülmeden sabitlenir. Tüm seriler aynı kontrollerden geçecek. Önceden belirtilen diğer sınavlar olmadan aday kabul edilmez.
