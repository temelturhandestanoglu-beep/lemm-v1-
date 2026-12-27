# Dönüşün derlenmiş tek kanal yanıtı

[Ön kayıt](REFLECTVK-PLAN.md) 9ccf28f. [Derleyici ve çalıştırıcı](reflectvk.py) · [Kayıt](evidence/reflectvk.json) · [CPU karşılığı](ORBITBANDPROBE.md).

Plum'ın tek gövdeli döngüsüne iki eğitim çözümünün katsayılarını ve yansıma formülünü ekledim. Her iki çözüm için tam gölgelendiriciyi iki farklı derleyici ayarında doğruladım. Çalışan ölçüm ayrı gösterim işlevini kullandı. Cihaz Mesa llvmpipe LLVM 20.1.2. Tam görüntü hattı ve donanım süresi ölçülmedi.

| Yöntem | FP32 en büyük fark, kod | FP16 farkı | RGB8 farkı | P renk aşımı | Q | Ters |
|---|---:|---:|---:|---:|---:|---:|
| Sıfır renk ağırlığı | 0,00002560 | 310 | 2 | 1.165 | 203 | 209 |
| 1/32 | 0,00002671 | 312 | 4 | 1.709 | 192 | 159 |

İki model, 32.768 merkez, her merkezde bir başlangıç ve 18 değişim, iki yuva ve üç kanal ile toplam 7.471.104 kanal. CPU çift hassasiyete göre 0,0001 kod sınırını aşan kanal yok. Her iki yuva aynı çıktıyı bit düzeyinde verdi. İlk üç sayısal sütun iki yuvayı birlikte kapsar. Renk aşımı sayısı tek yuvada V3’ün sabit kaldığı adımlara aittir. Yuva sonuçları birbirine eklenmedi.

1/32 modelinin P hareketindeki renk aşımı CPU'da 1.707, Vulkan'da 1.709. RGB kanal aşımı her ikisinde 59. İki modelin üç yöndeki diğer renk sayımları CPU ile aynı. FP32 yakınlığı saklanan görüntünün eşliğini garanti etmiyor.

Optimize edilmiş tam modülde iki model de 674 okuma, 131 yazma, 15 bariyer ve 11.054 matematik komutu içeriyor. Son sayı Plum'ın 11.161 değerinin altında, V3’ün 10.754 değerinin %2,79 üzerinde. Bunlar statik komut sayıları. Gerçek GPU maliyeti ve FPS hakkında bu denemeden hüküm çıkarılamaz.

Tam depodan üretilmiş Plum kaynağıyla Mesa ortamında `python3 -B reflectvk.py /tam/yol/plum_clean.comp` kaydı tekrar oluşturur. Parametresiz komut özet ve girdi denetimlerini çalıştırır.
