# Drift için tek yöntemin seçimi · 3,00

Drift henüz açılmadı. Seçim başlamadan önce [Pinion ailesi](PINION31-PLAN.md) 44 eski koşula ve artık açık olan 8 hareketli kamera koşuluna girdi. Önceki seçim düzeni korunur. Bu turda iki küme de geliştirme verisi.

1. Her grubun V3 baytları, yöntem kaynakları ve iki derleme kimliği, ilk sekiz koşulun alan sınamaları ve tekrar puanları doğrulanmalı.
2. Öncelikle 52 koşulda üç ortalama hatadan en az biri V3'ü geçen koşul sayısı, sonra V3 rengi sabitken bir kodu aşan yeni renk adımı sayısı, sonra yeni taşma işareti sayısı ve en sonunda en yüksek tek piksel adım hatası küçükten büyüğe sıralanır.
3. Tam eşitlikte ön kayıt sırası Pinion, Spindle, Capstan. Eski kontrollerin tamamı ve yalnız bir yeni yöntem için liste Git'e kaydedilmeden sınav girdisi üretilmez. Yeni yöntem Shuttle'dan kötü olsa da ilk bağımsız sınav kaydı bunu göstermelidir.

Bunlar yalnız sınava girecek yöntemi seçer. Ürüne kabul için gereken tüm koşullar ayrıca aranır. Özellikle tek bir yerel adımın küçülmesi, diğer konumlarda V3'ten kötüleşmeyi telafi etmez.
