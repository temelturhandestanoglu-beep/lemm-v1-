# Değişiklik öncesi kabul koşulları

Geliştirme tabanı [d0cff78](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d0cff7863364c86dece00a3cd44921d6da5492aa). [Ana koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) bu kayıt açıldığında paketleme aşamasında. [İzole deneyler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406235) 6/6. Eski saha kayıtları decfce1, Sade 3.00. Sabit kaynak 9532cdcd5d791e10b106ff6b1c886a3a044bd35a.

## Ölçüm öncesi karar

RX 9070 XT, Silver Optimized ve Sade 2,00, gerçek derinlikli aynı Cronos rotası. 2560×1440 ile 3840×2160, FG kapalı ve XeFG 2× ayrı. Aynı sürücü, saat, güç, model, girdi, geçmiş başlangıcı, çözünürlük, zaman, rota, hareket, profil, sınır ve renk ayarları. Her ölçüm geçerli model ve ısınma sonrası 3 sn yerleşme ve 90 sn kayıt. A iki filtre kapalı, B yalnız #503, C yalnız Boiling 0,20, D ikisi ayrı, E sadece laboratuvarda birleşik. En az beş sıra değiştiren eşlenmiş tur, A/A gürültü ölçümü. Farklar eski A → yeni A, eski B → yeni B, B−A, D−C, E−D. İlk tahsis ve sıcak örnekleri karıştırma.

Bağımsız birim eşlenmiş tur. Kayıp için tek yönlü %95 Student üst sınırı gerçek FPS’de %1, en yavaş %1 ve p99 sürede %2. Her hücre ayrı geçmeli. Yeni tekrarlanan takılma, artan gecikme, azalmış geçmiş veya farklı görüntü kabul edilmez. Doğal sahnede açıkken düzeltilen pikselleri kapalıyla eşit sayma. Aynı açık ayarın eski ve yeni çıktılarını karşılaştır. Sunum, üretilen ve gerçek kareleri ayrı ölç. Tek başına yazılım GPU’su ölçümü, ağ zamanlaması veya SDK onayı fiziksel ölçüm yerine geçmez.

## İlk bulgular

d0cff78'de #503 için beş SRV ve iki UAV yeniden yazılıyor. İki geçmiş ve tek çıktı için 24 bayt/piksel ayrılıyor. Present'te istek çalışma zamanının model kabulünden önce gecikmeli sonucu engelliyor. Sade'de bu gecikmeli mod zaten bekliyor. Gerçek kare başına kaybı gösteren eşlenmiş fiziksel örnek yok.

CoD2’de tek nesil DX9 BGRA8 2560×1440 ve sentetik derinlik var. Merkez ağırlıklı iç çözünürlük 2240×1344 ve geri seçildiğinde iki kararda da hold=0 gözleniyor. İki geçişte 136 ve 140 geçerli çağrı yeni NR sonucu alamıyor. Bu kaydı fiziksel pencere değişimi olarak yorumlamıyoruz.
