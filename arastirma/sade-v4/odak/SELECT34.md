# Cut sınavına tek programın seçimi · 3,00

[Drift'teki sıra](SELECT31.md) korunur. [Cut](CUT33-PLAN.md) hâlâ kapalı. Güç 3,00. Örtüler ve zaman adresleriyle koşulların ağırlıkları tüm başvurular için aynı kalır. Henüz açılmamış Drift'ten sonuç veya seçim işareti kullanılmaz.

Kontroller V3, Pinion ve Heddle. Yeni aday havuzu iki aileden oluşur. [Pawl, Ratchet, Axle](PAWL33-PLAN.md) ve [Rudder, Skeg, Tiller](RUDDER34-PLAN.md). İlk 44 açık koşulda ilk aileye ait puanları biliyoruz. İkinci ailenin ilk sekiz koşulda alan denetimi tamamlanırken sıra kayda alındı. İki ailenin de hareketli kamera özetini bekle. Her yöntemden özgün ilk sekiz alan denetimi, 44 ile 52 kaydının birebir eşleşmesi, bütün V3, kaynak ve iki SPIR-V kimliklerinin doğrulanması istenir. Geçersiz çağrıyı veya eksik dosyayı sıfır hata sayma.

1. V3'ten daha yüksek iz, dalga veya renk ortalaması olan koşul sayısı.
2. V3'ün iki renk bileşeni sabitken bir kodu geçen yeni renk adımı sayısı.
3. Yeni taşma işareti sayısı.
4. En yüksek tek piksel adım enerjisi.
5. Tam eşitlikte yukarıdaki altı yöntemin yazım sırası.

İlk dört sayı küçükten büyüğe sıralanır. Heddle veya Pinion'dan kötü çıksa da bir yeni program seçilir. Aynı anda ekranda ve kodda yalnız bir hesap yer alır. Hiçbir yöntemin puanı, en iyi kanalı veya başarılı parçası diğerine eklenmez.

Üretici, uygulama, denetimler, seçim, ağlar, ikililer, puanlama ve yöntem listesi dondurulup araştırma dalında saklanmadan Cut tam girdisi üretilmez. Aday olma ölçütü ürüne geçiş izni sağlamaz. A/A′ tam tekrarı başarısızsa sonuç kullanılamaz. A/B kesim verileri, altı yaşlı örtücü ölçülerine, NVIDIA ve fiziksel denemelere eklenmez.
