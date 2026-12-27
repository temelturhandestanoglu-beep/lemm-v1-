# Cut · Bağımsız sahne geçişi · 3,00

**Pawl ilk ağda V3'ü geçemedi.** İkinci ağda eski sahne renginin ortalama etkisi azalıyor. İki ağda da V3'le aynı süre boyunca etkisi var. Bunlar iki vekil ağla yazılımsal Vulkan sonuçlarıdır.

[Plan](CUT33-PLAN.md) · [Seçim](SELECT34.md) · [Yöntemler](evidence/cut34_methods.json) · [Hazırlık](evidence/cut34_prepared.json) · [Günlük hatası](CUTFIX35.md) · [Yakalama](evidence/cut34_record.json) · [Tam puan](evidence/cut34_score.json) · [Özet](evidence/cut34_review.json) · [Denetim](CUTREAD35.md)

## Eski rengin etkisi

A ve B'nin 32 ön karesinde renkten başka bir şey değişmiyor. Ardından iki akışa aynı 128 girdi veriliyor. Kesmede geçmişi temizleme komutu gönderilmiyor. B−A, aynı programın o iki farklı geçmişe verdiği son RGB8 cevaplarının farkıdır. İç alan 214×118. 128 karede 3.232.256 merkez-kare var. Ortalamalar sıfırları da içeriyor. İlk ortak kare j = 0.

| Ağ | Program | İz MAE | Dalga RMS | Renk RMS | j = 0 MAE | Farklı merkez j = 0 / 1 |
|---|---|---:|---:|---:|---:|---:|
| base | V3 | 0,005803 | 0,107999 | 0,148630 | 0,72641 | 21.813 / 1.017 |
| base | Pawl | 0,007246 | 0,124044 | 0,151529 | 0,91759 | 21.363 / 552 |
| alt | V3 | 0,011098 | 0,202325 | 0,340628 | 1,38386 | 22.407 / 1.794 |
| alt | Pawl | 0,006438 | 0,135688 | 0,200838 | 0,79921 | 20.535 / 926 |

- **base**. Pawl'da iz %24,87, dalga %14,86, karşıt renk hatası %1,95 arttı. İlk karede daha az piksel etkilense de fark büyüyor. En büyük kanal farkı 9'dan 11'e çıktı.
- **alt**. İz %41,99, dalga %32,94, karşıt renk hatası %41,04 azaldı. En büyük kanal farkı 18'den 14'e indi.
- Her iki ağda, dört yöntemde de j = 2…127 boyunca B−A sıfır. Son 32 duruş karesinde farkın geri geldiği merkez yok. Pinion ve Heddle kontrollerinin B−A dönem ölçüleri Pawl ile aynı. Bütün kolların ham görüntüleri için böyle bir eşitlik yok. Bu sınav Pawl'a özgü bir iyileşme göstermiyor.
- En büyük yerel **ek** hareket hatası iki ağda da j = 1. base (57,7) konumunda 210, aynı yerde V3 4 kod². 5×5 pencere (61,9) toplamı 1.351, V3 68. alt (70,55) konumunda 394, V3 19. Pencere (60,10) toplamı 4.018, V3 55. İkinci ağın iyi ortalaması bu kayıpları gizleyebilir.

## Duruşta kalan sıçrama

Her kolda ardışık iki gerçek çıktının R−G ve B−G değişimleri incelendi. V3'te ikisi de sabitken yöntemde en az biri bir kodu aşarsa bir olay sayıldı. A′ eşlik denetimi olduğu için yeniden sayılmadı. Ortak 128 kare içinde sıçramalar ve o kolun sabit V3 paydaları aşağıda.

| Ağ, Pawl | Soğuk başlangıç | A | B | Birleşik J | Sadece j = 97…127, her kolda olay |
|---|---:|---:|---:|---:|---:|
| base | 6.073 / 2.198.619 | 5.574 / 2.166.777 | 5.446 / 2.163.545 | 5.496 / 2.163.630 | 110 |
| alt | 6.897 / 2.258.688 | 5.606 / 2.226.046 | 5.228 / 2.225.688 | 5.305 / 2.225.720 | 59 |

B−A sıfırken iki kol birlikte aynı şekilde dalgalanabilir. Duruşta yeni sıçramalar bu ayrımı gösteriyor. Tekrarlanan ortak konumlar bağımsız örnek değildir. Bir sonraki tanıda j = 97…127 aralığında giriş sabitken nokta, kare ve yuva sırasını çözmek gerekiyor.

A'da ardışık 16 karelik çevrimlerin aynı fazları karşılaştırıldığında ilk iki çevrim arasındaki RGB RMS, base ağında V3 1,1310 ve Pawl 0,5090, alt ağında 1,2815 ve 0,7898. Sonraki dört çevrim karşılaştırması sıfır. Ortak bölümde A'nın doğrudan oyun girdisinden uzaklığı base için 14,4478 → 13,7954, alt için 23,2754 → 24,0994 RMS. Salt uzaklık etki gücünün, doğruluğun veya ayrıntının korunduğunu kanıtlamaz. A, B, J ve soğuk başlangıç karşılaştırmaları özette ayrı.

## Kayıt zinciri

Aday Pawl ve üç kontrol ilk girdiden önce 825c7e8 kaydında sabitlendi. Günlükte araya giren RenoDX açılış satırları yüzünden ilk doğrulama durdu. İlk ağın dosyaları korundu. Yalnız eksik ikinci ağ çalıştırıldı. [Ek okuyucu](cutfix35.py) açılış ve özgün protokolü denetledi. 6.144 kare ve 6.184 ağ çağrısı. A ve A′ tüm 160 kare boyunca eş. İki ayrı 5×5 hesaplama yoluyla aynı puan dosyası elde edildi. SHA-256 değeri `a9fc053d4044b6d259fbec50404e74e70972e89d014bcd0529acab6351a2fd6b`. Bu veri sonraki yöntemlerde geliştirme içindir. Yeni bir bağımsız sınav olarak kullanılamaz.
