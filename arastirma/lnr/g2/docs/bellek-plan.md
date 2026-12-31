# Uzun koşu günlüğü için bellek ön kaydı

F uzun oturumunda 74.640 sunum ve 111.668 → 120.588 KiB RSS ölçüldü. Her Row, 9 tamsayı, 3 float ve 6 double ile 96 bayt. Yalnız etkin tanıda program kapanana kadar tutulan satırların yükü 6.997,5 KiB. Kalan farkı sürücüye veya sızıntıya atfetmiyoruz. İlk 30 dakikalık kanıt korunacak. Normal etkileşimli rota 0 günlük toplamıyor.

Hipotez, 2048 satırlık iki blokla yalnız rota 4'te çalışan arka plan yazıcısının koşu uzunluğuyla doğrusal günlük büyümesini kaldırması. Zaman damgası kullanan performans rotası, shader, sunum, ağırlık, kamera, oyun ayarları ve eşikler değişmeyecek. Bir önceki blok zamanında bitmezse ölçüm geçersiz. Kayıp veya sıkışma sessizce atlanamaz. Kapanma hariç kare yolunda bekleme yok. Ölçüm PNG, görüntü veya oyun verisi içermez.

1. Sentetik 74.640 satırda sayım, sıra, son kısmi blok, pik kapasite ve akış içeriğini denetle.
2. Aynı 320×180→384×216→320×180 rotası, 180 saniye ve 72 sunum alt sınırı, yükleme, aç/kapat ve farklı bölümde yeniden başlatma. İlk çift 120 saniye ve sonrası ile ilk 30 dakikalık koşunun benzer bölümü karşılaştırılsın. Başlangıç yükleri ve yeniden boyutlandırma etkisini ayır. Son 60 saniyede 1.024 KiB üzeri artış olursa ayrıca araştır. Kısa kontrol hiçbir zaman uzun kararlılık kabulü yerine geçmez.
