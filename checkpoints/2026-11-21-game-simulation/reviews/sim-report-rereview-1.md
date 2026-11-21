# Windows WARP rapor üreticisi, birinci yeniden inceleme

İnceleme aralığı `298a8d9..eb69054`. Entegre revizyon `1a94e0c1f1f24da9b2df8c967f24934b6602d2aa`. Bu revizyondaki üç rapor dosyası `eb69054` ile birebir aynı.

**Gereksinim kararı — beş bulgu kapalı.** **Kod kalitesi kararı — inceleme kapsamındaki değişiklikler uygun.** Yeni P1/P2 bulgusu yok.

| Önceki bulgu | Yeniden inceleme |
| --- | --- |
| P1, dondurulmuş kaynak kimliği | `tests/game_simulation/report/build.py:367–386` CI öncesi güvenilen yerel yükün manifestini kullanıyor. Restore edilen kopya tam baytlarıyla eşleştiriliyor. Kaynak bildirimi ve `verify.py` eşleşen manifestin boyut ve SHA-256 kayıtlarına göre denetleniyor. Değiştirilmiş simülasyon kimliği ve tek LF farkı, profil doğrulamasından önce reddedildi. README güvenilen dizin yapısını belgeliyor (`:17–25`). |
| P2, hosted kayıt ve PE yeniden özetleme | `build.py:52–55,107–140` yinelenen anahtarları reddediyor ve sıralı JSON karşılaştırmasıyla türlerin korunmasını sağlıyor. `game.exe` ve `game-caller.dll` için hosted bayrak `true` iken yerel sonuçtaki bayrak değişmeden kalıyor. Altı tür veya bayrak mutasyonu ve yinelenen nesne alanı reddedildi. |
| P2, yarım çıktı | `build.py:357–364` iki dosyayı aynı dosya sistemindeki geçici dizinde yazıp hazır çifti tek `rename` ile yayımlıyor. İkinci yazmaya verilen `OSError` sonrası hiçbir çıktı veya geçici dizin kalmadı. Aynı hedefte tekrar başarıyla yayımlandı ve sonraki deneme mevcut özeti korudu. |
| P2, sentetik NGX etiketi | `build.py:290–292` görsel alternatif metninde ve açıklamasında “ilk sentetik kare” ifadesini kullanıyor. `template.html:88–94` aynı grubun D3D12 geri okuma çiftini NGX test arka ucuna bağlıyor. |
| P2, GitHub bağlantı kimliği | `build.py:145–153` `https://github.com/`, kayıtlı `github_repository` ve sayısal çalıştırma kimliğinden oluşturulan adresle tam eşleşme istiyor. Yanlış host, depo veya koşu ile ek sorgu ve parça içeren adresler bağlantıya dönüşmedi. |

Altı odaklı regresyon entegre `1a94e0c` koduyla yeniden çalıştırıldı ve `6/6` geçti. Rapor kapsamının `git diff --check` sonucu temiz.

Gerçek R1 (`44853682549`, dondurulmuş kaynak `4d73d96`) ve R2 (`44855113255`, dondurulmuş kaynak `386b719`) restore edilmiş kanıtları kendi dondurulmuş doğrulayıcılarıyla CLI üzerinden denendi. İkisinde de dondurulmuş ve restore edilmiş manifest aynı baytlardı. CLI her iki başarısız smoke profilini `pass=False, expected True` gerekçesiyle kod `1` döndürerek reddetti ve çıktı oluşturmadı. İncelenen R2 checkpoint’inde `game` exit `2173` ve hosted smoke doğrulama kaydı yok. R2’nin dondurulmuş simülasyon revizyonu rapor üreticisinin `1a94e0c` revizyonundan ayrı.

Tam ve başarılı bir Windows smoke ve soak kanıtıyla uçtan uca olumlu rapor üretimi açık. Önceki `EPERM` engeli nedeniyle tarayıcıdaki masaüstü ve mobil görünüm de açık.
