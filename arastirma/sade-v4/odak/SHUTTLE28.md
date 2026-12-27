# Shuttle · 44 koşuldan sonra hareketli kamera için seçim

[Ön kayıt](SHUTTLE28-PLAN.md) · [Seçim kuralı](SELECT28.md) · [Kod](shuttle28.py) · [Aynı merkezdeki olaylar](review28.py) · [Ham izlerden karşılaştırma](evidence/review28.json) · [Kilitli liste](evidence/harbor28_methods.json)

**V3 kullanımda.** Bu 44 koşul geliştirme verisidir. [Harbor](HARBOR28.md) sonuçları açılmadan önce üç yöntem karşılaştırıldı.

|Yöntem|En az bir ortalamada V3 kaybı|Yeni renk adımı|Taşma işareti|En yüksek adım hatası, kod²|
|---|---:|---:|---:|---:|
|Filament|0|12.560|3.072|1.522|
|Rivet|0|11.537|3.037|1.522|
|Tenon|0|11.440|3.036|1.522|
|Shuttle|0|11.303|2.993|1.522|
|Spool|0|11.420|3.032|1.522|
|Loom|0|11.386|2.938|1.522|

**Shuttle** önceden sabitlenen sıralamayla seçildi. Tenon'a göre aynı merkez ve aralıkta 137 sıçrama gitti, yeni sıçrama eklenmedi. Bu, V3'e göre sıfır sıçrama anlamına gelmez. İlk sekiz koşulda net sayı değişmedi. İki levhada 1, çift saçakta 134, ışıkta 2 olay gitti. Çift saçakta 1→2 aralığı 1.995'ten 1.949'a, 2→3 aralığı 905'ten 817'ye düştü. Diğer üç geçişin toplamı 30 kaldı. Tenon ile 28 koşulda üç ortalama birden iyileşti, 16 koşulda aynı kaldı. Loom'un taşma işareti daha düşük, renk adımı daha yüksek.

[8 koşul](evidence/shuttle28_old.json) · [12 levha](evidence/shuttle28_camera.json) · [16 saçak](evidence/rb28a_score.json) · [8 ışık](evidence/fener28a_score.json) · [Statik maliyet](evidence/shuttle28cost.json) · [Önceki kayıp](BRAKE28.md) · [Ayrı CPU gösterimi](UMBER28.md)

İki yazılımsal ağda 768 + 1.152 + 1.536 + 1.280 = 4.736 yeni kare. İlk sekizde Plum, diğerlerinde V3 tekrar çalıştırıldı. Eski denetimlerin izleri kimlikleriyle eşleştirildi. Ölçümlerde güç 3,00. V3 sabitken R−G veya B−G adımının bir kodu aşması sayıldı. V3'ün ilk sekiz koşulu sabit Orchard kaydından. En yüksek tek piksel hatası alt/shadow/fps30, (229,146), 8. karede V3 için 33, Shuttle için 1.522 kod². Bu konum Tenon'dan iyileşmedi. Donanım hızı ölçülmedi.

Hareketli kamera için on kontrol ve tek adayın liste özeti `a5e9493ff2009176294da96f27f6474f111f194514d8aa95f32f746a8af55625`. Yeni sınav puanları bu kaydın parçası değil.
