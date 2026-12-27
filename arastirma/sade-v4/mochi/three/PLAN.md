# 3,00 · İki ardışık gerçek yanıtla üçüncüyü kestirme

Silver Spar 3,00’da sabit duvarın ortalama değişimi daha azdı. Ancak sabit renk adımlarında 3.937 yeni sıçrama, tüm karede kaynağa göre etki büyüklüğünde %12,03 azalma görüldü. Bu yöntem geçişi karşılamıyor. Düşük ortalamayla zayıflamış etkiyi karıştırmamak için üçüncü değerlendirmeyi doğrudan kestiren üç hipotez sınanacak.

X aynı kaynaktan gelen RGB, P ve Q gerçek birinci ve ikinci geçiş, a=P−X, b=Q−P. Regülarizasyon λ=3 kod². Karşıt renkte de tek RGB katsayısı kullanılır.

* **Kiriş** yerel doğrusal dönüşümü birim matrise en yakın olacak şekilde tek gözlemle günceller. J=I+(b−a)aᵀ/(aᵀa+λ) alındığında bir sonraki adım b+(b−a)(aᵀb)/(aᵀa+λ) olur.
* **Yay** iki vektörün düzleminde aynı dönme ve ölçek değişimini bir kez daha uygular. (2(aᵀb)b−(bᵀb)a+λb)/(aᵀa+λ). Küçük ilk adımda büyüyebilen kestirimin uzunluğu 2‖b‖ ile sınırlanır.
* **Ortak** birinci ve ikinci artımın değiş tokuşuna duyarsız (a+b)/2 artımı uygular. İki ardışık katkının erişildiği sıranın değişmesi ile renk farkının yön değiştirmesini ayırır. Toplam 1,5(Q−X) olur. İki gerçek geçişe geri düşmez.

Üçü de Q üzerine eklenir. Tam doğrusal artımda üçüncü tam artımı üretmeli, düz sabit noktayı değiştirmemeli. Katsayı uydurulmaz. Taşma ancak nihai RGB aralığında kırpılır, kırpılanlar ayrıca sayılır. Hata, görüntü etkisi ve arka arkaya aynı adımı alma kontrolü ayrı tutulur.

[Önceki panel konumları](../../odak/REFSCOPE30.md) aynen korunur. Sıkıştırılmış Small 310.9.16 panellerinde 3 stilde toplam 288 ortak bölge. V3 yalnız [çevrimdışı yerleşik durum formülü](../../koruma/quiet/quiet.py) ile karşılaştırılır. A3 ve N3 ayrı hedeftir. Eksik motion ve geçmiş yüzünden sonuç Sade veya gerçek ağda doğrulanmış kazanç olarak sunulmaz. Stiller ayrı sahneler değildir. Nihai seçimi bu sahne belirlemez.

## İkinci tur · Renk ve ışık ayrımı

Üç kapalı formda da N3 hatası V3 kestiriminden yüksek çıktı. Basit Q+b ortalamayı düzeltti ama 288 bölgenin 203’ünde daha kötü. Şimdi birinci ve ikinci yanıttan üçüncü **Mochizuki** yanıtını öğrenip diğer konumlarda hem A3 hem N3'e uzaklığını sınayacağız. NVIDIA ve V3 değerleri katsayı hesabına girmez. Stiller aynı sahnede olduğundan her konum üç stilde aynı tarafta kalır.

* Girdi ilk iki geçişin ortalama artımı ve isteğe bağlı farkıdır. Işık ve iki karşıt renk bileşeni ayrı ayrı, RGB için ortak yön katsayılarıyla hesaplanır. Sabit kesim terimi yoktur.
* İlk yöntem yalnız ortalama artımı kullanır. İkinci yöntem farkı da kullanır. Üçüncüsü iki katkının sırası değiştiğinde verdiği cevap farkını eğitim kaybına ekler. Her koşulda aynı eğitim bölgeleri ve düzenleme. Hareket eşiği ve sahne istisnası yoktur.
* Eğitim 32 konum × 3 stil. Önceden kullanılan 96 konum × 3 stil yalnız değerlendirme. Bu sahne daha önce incelendiği için yeni bağımsız oyun sınavı sayılmaz. Yerel kayıp, RGB ve renk, kenar, etki gücü, kaba faz duyarlılığı ve çıkış aralığı ayrı kaydedilir.
