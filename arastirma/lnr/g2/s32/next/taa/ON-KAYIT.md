# Neverball örnekleme tanısı ön kaydı

Yalnız kurulu R17 ile Neverball easy ve fence, 320×180, rota 6, bir saniye, en az 165 kare, ayrı yetkili Xvfb. Seviye başına üç önceden belirlenen farklı an. Altı örneğin tamamı eski G32 ve E32 kanıtlarındaki kare, adım, X ve T ile doğrulanacak. Görüntüleri hizalama veya düzeltme yok. Denetim dışı kareler tamamlanmış örnek sayılmayacak.

X/D ve X/B aynı normal çözünürlükte RGB, T/U iki kat çözünürlükte RGB, Z/P sunum RGB eşit olmalı. Girdi ve çıktı alfa değerleri ile tam RGBA özetleri ayrı kaydedilecek. Aktif uygulama, gerçek değişim, en az 64 görünür piksel ve en az 64 kenar ile kenar dışı piksel, CPU farkı en çok bir sRGB8 kodu koşulları korunur. Renk aktarımı tüm yöntemlerde doğrusal çözümleme ve aynı sRGB8 çıkışıdır. Hedef T doğrusal çözümlemeden sonra 2×2 ortalama. Frekans ayrımı 4×4 blokların DC ve sıfır ortalamalı bileşeni. Ölçümler seviye içinde ardından seviyeler arasında eşit ağırlıklıdır. İki seviye bağımsız sekiz örnek etmez. Güven aralığı, hız ve kalite kabulü yok. Yayın, eğitim, yeni α seçimi ve sınav yapılmaz.

## Eşleştirme ayrıntısı

Eski G32 ve E32 kayıtlarının kendi aralarında dahi kare, adım ve girdi özetleri farklı. Ana eski örnek G32'nin altı anı. Bunların tam X'lerinde çevrimdışı R17 ve denetimler tekrar çalıştırılacak. E32'nin altı anı ayrı ek kontrol. Yeni oynanışta aynı X yoksa üç grup ayrı kalır. Her grup kendi Taa hedefiyle karşılaştırılır. Hedefte mutlak bitişik parlaklık farkı en az 0,10 olan yatay/dikey piksel çiftlerinde işaretli eğimin yarıdan aza inme oranı ayrı bir kenar göstergesidir. Semantik siluet iddiası yok.
