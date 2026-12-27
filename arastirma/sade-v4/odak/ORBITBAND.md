# Yansımanın ham renk duyarlılığı

[Ön kayıt ve türev](ORBITBAND-PLAN.md) 117cf81. [Model](orbitband.py) ile [18 adımın tüm sonuçları](evidence/orbitband.json) 686189c. [Yerel denetim](ORBITBANDPROBE.md) ayrı yürütüldü. Tam güvenli, 3,00 merkezindeki hesaplar CPU'da yapıldı.

| Renk katsayısı koşulu | Son γ | Deneme | İhlal / 105 | Saklanan RMS | Koyu RMS | Tek merkezde tepe |
|---|---:|---:|---:|---:|---:|---:|
| Sıfır | 0 | 3 | 0 | 6,8481 | 5,0032 | 41,178 |
| Serbest | 0 | 6 | 2 | 6,8496 | 5,0043 | 41,178 |
| En az 1/32 | 0,03125 | 3 | 0 | 6,8976 | 5,0376 | 42,143 |
| En az 1/16 | 0,06250 | 6 | 2 | 6,9541 | 5,0749 | 43,241 |

Sıfır denetiminde de yansımanın **parlaklık** terimi kullanılıyor. Renk düzeltmesinde F ile K korunuyor. Serbest model de renk payını sıfır yaptı. Dört denemedeki güvenlik paylarının hepsi gerçek çözümden sonra yeniden ölçüldü. Serbest yöntemde ve 1/16 sınırında son iki eğitim kaybı katı kabulü engelledi.

Renk yansıması sıfırdan farklı olan tek eğitim çözümü 1/32 oldu. Bu modelin P, Q ve ters yön için yuvarlama **sonrasındaki katsayılarla** analitik payı 0,413478, 0,000484 ve 0,000442. 4/8192 iç pay çözücüye uygulanmıştı. 8.192 merkezde sonlu farklarla dört türev ve eğri düğümlerini geçen adımlar [test edildi](test_orbitband.py).

**Gerçek RGB8 çıktısında P hareketindeki kayıp devam ediyor.** Ham duyarlılığı sınırlamak, ortak parlaklık ile renk farkının birlikte yuvarlandığı son aşamayı çözmedi. Sıfır renk yansımalı kontrolün sentetik RMS değeri 1/32 modelinden daha iyi. Bu nedenle eldeki verilerden yansımanın renk bileşeninin gerekli olduğu sonucu çıkarılamaz. İki çözüm de ürün adayı olarak onaylanmadı.
