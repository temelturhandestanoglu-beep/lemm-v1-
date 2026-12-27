# 3,00 · Güncel yüzeyin eksik ölçümünü kestirmek

İki ölçüm aynı yüzeye ait değilse yenilenmiş katkıyı eski değere yaklaştırmak izi büyütebilir. Chord, Slew ve Lead açılma sınavının 48 koşulunda da V3'ten daha çok iz bıraktı. Chord'un geniş sınavdaki yeni renk adımı 18.063, Bridge'in 358. Aynı sabit görüntü hesabıyla bu kadar farklı hareket davranışı çıkması geçmişin rolünü gösteriyor.

Bu turda bir eğitim çifti şöyle kuruluyor. Birincisi girdi görüntüsünde gerçek sırasıyla iki yapay geçişin tamamı. İkincisi, aynı yerde önceki görüntüden taşınmış bir katkı ve sadece güncellenen diğer katkı. Hedef, bu ikisinin aynı bağımsız Bridge hesabından sonraki farkı. Geçmişe hiçbir gösterim sonucu yazılmıyor. Önceki ölçüme dönmek yerine eksik katkıdan kaynaklanan hatayı kapatmaya çalışıyoruz.

- Her fazın regresyonu ayrı. U, yenilenen katkının aynı fazdaki eski değerine göre değişimi. M, yenilenen katkı eksi karşı faz. Ölçümler arası uyuşmazlığı yalnız U sıfırdan farklıysa kullan. U ve M'nin doğrultusu, göreli büyüklüğü ve kanal ortalaması yanlış işaret riskini tanımaya yardım edebilir.
- Eğitimde V3 ve sınav görüntüsü yok. Tohum 351731. Yeni üretilmiş 32 yama dizisi, yapay sıçrama, hareketli çizgi kümesi, ışık ve kayan doku. Dört ailede sırayla yalnız ölçüm farkı, yön birliği, kanal ayrımı ve küçük değişimleri de önemseyen dengeli maliyet. Her birinin 3,00 hesabı tek başına nesne ve ışık sınavından geçmeli.
- Sabit girişte U=0 olduğunda her aday Bridge ile eşleşmeli. Fark geçmişe, zayıf güvene, doygunluğa ve çok küçük sayılara karşı sınanır. 192, 2.304 ve çapraz 48 koşul bilinen örneklerdir. Yeni kontrol olarak farklı izin uzunlukları ve ince bitki örtüsü ayrılacak.
