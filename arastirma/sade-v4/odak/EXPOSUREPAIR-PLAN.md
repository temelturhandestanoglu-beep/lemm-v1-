# 23. seri ön deneyi · Aydınlatma değişirken yüzeyin ayırt edici ayrıntıları kaldı mı?

[Beş giriş farkı](LIGHTCOHERENCE.md) ışıkta yararlı adımların çoğunu korudu. Aynı anda görünen duvarın giriş farkları da aynı yöne bakabiliyor. Yeni sınama iki kare arasında beş örneğin kendi içindeki RGB düzenine dayanır. Merkez ile dört çapraz aynı koordinatlarda alınır. Yalnız önceki giriş BasePrev ve o anki giriş kullanılır. Önceki katkıyı geçersizken kullanmak yok. Önceki tanıdaki hız, güven, sonluluk ve yön denetimleri korunur. Ek okuma, yazma ve bariyer yok.

u önceki, v güncel beş RGB değeri. İki beşliden ayrı ayrı kendi RGB ortalamasını çıkar. A önceki ve B güncel merkezlenmiş değerlerin kare norm toplamı. C aynı konumdaki merkezlenmiş vektörlerin iç çarpım toplamı. Birim 0–1. Giriş başına 0,75 kod belirsizlik varsayımıyla N = 12 × (0,75/255)². Beş örnekten ortalama çıkarılınca her kanalda dört bağımsız doğrultu kaldığından 12 çarpanı kullanılıyor. Bu fiziksel sensör ölçümü değildir.

- D tanısında yeni çarpan maks(C,0)² / ((A+N)(B+N)). Ortak renk ötelemesi iki ortalamayla ayrılır. Pozitif skaler kazanç, güçlü dokuda korelasyonu korur. Sabit dokusuz girişlerde destek sıfır.
- E tanısında yeni çarpan 1−(A+B−2C)/(A+B+2N). Aynı uzamsal farklar korunur. Her iki taraf sabitken bu ölçü açılmayı ayıramadığı için önceki beşli işlemi korur.

Yuvarlama hatalarına karşı A, B en az sıfır, çarpanlar [0,1] içinde. Her tanı ayrı ayrı beş girişli B işleminin ek k katsayısını çarpar. Diğer hesaplar aynı. V3, Aspen, Rowan ve B ile iki ağda aynı dört yerel sahne kullanılacak. İz, ardışık hata farkı RMS, açılış ve kapanış, brüt kayıp ve kazanç, en kötü 5 × 5 pencere ve statik maliyet ayrı değerlendirilecek. Birden çok yöntemin puanı birleştirilmeyecek. Düz duvarın yanında aydınlanma ve koyu doku kaybı da başarısızlıktır. Bu tanılar ayrı bir oyun sürümü oluşturmaz.
