# R52 doğrudan uzman karşılaştırması

Önceki açık GL_LIGHT1 deneyinin aynı bölümlerinde ve aynı oyun karelerinde yeni oturum. Geçici ham görüntüler oturum sonunda silinir. R42, R49, R51 ve R52 çıktıları bu oturumun her anında aynı X ile üretilir. Farklı oturumların X girdileri birbirine eşit varsayılmaz. Yalnız R52 canlı. Sabit S32 ile G32 aynı karede CPU denetimleri.

R49 temel alınır. R51 ile R52 yalnız doğrudan uzmanı değiştirir. R49, R51 ve R52 için aynı ölçer doğrulanır. Dört model film uzmanını paylaşır. R42 ve R49 doğrudan uzmanı da paylaşır. Varsayım, R49 ölçerinin karışım katsayısı sıfır olan her karede R49, R51 ve R52'nin FP32 ve RGB8 çıkışlarının bayt eşliği sağlamasıdır. Sıfırın üstünde doğrudan uzman farkının etkisi ayrıca incelenir. Pozitif örnek çıkmazsa değişen doğrudan kolun oyun kalitesi belirsiz kalır.

Özel çevrimdışı Xvfb, Mesa llvmpipe ve ortak ölçüm kilidi. Rota 2 easy, fence ve maze, oyun kareleri 18, 34, 52. Tek ışıklı X ve çift ışıklı N 320×180. L ile T aynı kamera ve fizik anındaki tek ve çift ışıklı 640×360 çizimlerin doğrusal 2×2 ortalamaları. X/D/E/B ve T/U tam RGBA eşliği, alfa derinliği eşleşmesi, gözlemci ve CPU tam FP32 eşliği ile canlı ve CPU arasında en fazla bir RGB8 kod farkı zorunlu.

Bölümler ve kareler eşit ağırlık taşır. İç ve etkisiz alanlar, N, T, L ve ışık değişimi hataları önceki protokolle aynı. Eşleşmeyen kayıt saklanır ve toplu ölçüm geçerli sayılmaz. Açık geliştirme, hız veya kör kabul iddiası yok.
