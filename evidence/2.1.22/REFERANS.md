# Değişiklik öncesi kabul koşulları

Geliştirme tabanı [d0cff78](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d0cff7863364c86dece00a3cd44921d6da5492aa). [Ana koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) 15/15 tamamlandı. Geçici tam ZIP kimliği 18091484131, 391.963.227 bayt, SHA-256 `aa160d97464d7f89e422730cedf2574a57633c92958839a0f3e7b6bfd02c32a1`. [İzole deneyler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406235) 6/6. Eski saha kayıtları decfce1, Sade 3.00. Sabit kaynak 9532cdcd5d791e10b106ff6b1c886a3a044bd35a.

## Ölçüm öncesi karar

RX 9070 XT, Silver Optimized ve Sade 2,00, gerçek derinlikli aynı Cronos rotası. 2560×1440 ile 3840×2160, FG kapalı ve XeFG 2× ayrı. Aynı sürücü, saat, güç, model, girdi, geçmiş başlangıcı, çözünürlük, zaman, rota, hareket, profil, sınır ve renk ayarları. Her ölçüm geçerli model ve ısınma sonrası 3 sn yerleşme ve 90 sn kayıt. A iki filtre kapalı, B yalnız #503, C yalnız Boiling 0,20, D ikisi ayrı, E sadece laboratuvarda birleşik. En az beş sıra değiştiren eşlenmiş tur, A/A gürültü ölçümü. Farklar eski A → yeni A, eski B → yeni B, B−A, D−C, E−D. İlk tahsis ve sıcak örnekleri karıştırma.

Bağımsız birim eşlenmiş tur. Kayıp için tek yönlü %95 Student üst sınırı gerçek FPS’de %1, en yavaş %1 ve p99 sürede %2. Her hücre ayrı geçmeli. Yeni tekrarlanan takılma, artan gecikme, azalmış geçmiş veya farklı görüntü kabul edilmez. Doğal sahnede açıkken düzeltilen pikselleri kapalıyla eşit sayma. Aynı açık ayarın eski ve yeni çıktılarını karşılaştır. Sunum, üretilen ve gerçek kareleri ayrı ölç. Tek başına yazılım GPU’su ölçümü, ağ zamanlaması veya SDK onayı fiziksel ölçüm yerine geçmez.

## İlk bulgular

d0cff78'de #503 için beş SRV ve iki UAV yeniden yazılıyor. İki geçmiş ve tek çıktı için 24 bayt/piksel ayrılıyor. Present'te istek çalışma zamanının model kabulünden önce gecikmeli sonucu engelliyor. Sade'de bu gecikmeli mod zaten bekliyor. Gerçek kare başına kaybı gösteren eşlenmiş fiziksel örnek yok.

CoD2’de tek nesil DX9 BGRA8 2560×1440 ve sentetik derinlik var. Merkez ağırlıklı iç çözünürlük 2240×1344 ve geri seçildiğinde iki kararda da hold=0 gözleniyor. İki geçişte 136 ve 140 geçerli çağrı yeni NR sonucu alamıyor. Bu kaydı fiziksel pencere değişimi olarak yorumlamıyoruz.

## Karşılaştırma sonucu

Yerel Debian yazılımsal Vulkan (lavapipe), Slang 2026.19 ve Vulkan doğrulama katmanıyla `python3 -IB tests/lab222/paired_rgba.py` çalıştırıldı. Ağ ve çekirdek girişleri, eski 2.1.21 kaynak ağacı ile 2.1.22 d0cff78 arasında aynıdır. Her iki 2.1.22 kaynağından program ve shader ayrı derlendi. Gerçek RenoDX sahnesine deterministik vekil ağ bağlandı. Aynı hareket ve kesim dizisi, hareket kaybı, stil, ışık, koşan şekil ve konuma göre değişen alfa kullanıldı. Sade 1,00, 2,00, 3,00 için ayrı ayrı 240, toplam 720 karede çağrı ve yeniden başlatma işaretleri, ağa giren baytlar ve son RGBA eşit. İlk ayrışma yok. En yüksek bayt farkı sıfır. Bu cihazda her iki izin SHA-256 değeri `0c7d17d9e3af13bdd3a909839879cf9a208d56dd9df946b91af16ee52222bf2d`. Başka sürücüde o makinedeki iki üretim birbirine karşı sınanır.

D0cff78’e göre XeFG motoru, gecikme, F5 hareketi, FG girişleri ve sınırlayıcı kaynakları değişmedi. Ayrı OpenFG çözümleyicisi, önceden açıkça kapatılmış kullanıcı seçimlerini ve geçici rota kararlarını ayırır. Gecikme kararları için xell217, xefg_al2_217, xefg_wake222, pacing220, openfg_latency221 ve iki DX9 gecikme modelini kullanın. 95 incelenmiş dosyanın her değişikliğini satır aralıklarıyla geri almak ve her dosyanın sonuna bir baytlık hata ekleyip reddini doğrulamak mümkün. 2.1.21 ağaç özeti `b1cdcd4026d4dafb65befddbf80d76089eaecddf`. 277 görüntü, 109 eski kaynak ve 142 FG/F5 dosyasının tarihsel kilitleri duruyor.

Oyun ve gerçek ağ yerine geçen bu test, sürücü gecikmesi, RX 9070 XT, fiziksel monitör veya gerçek oyunda performans onayı vermez. [Ölçüm komutları, kayıt ve geri alma](../../tests/lab222/fps/README.md) ayrı tutulur.
