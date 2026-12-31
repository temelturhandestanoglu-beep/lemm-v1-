# Yönlü ışık ve aynı aydınlatmada örnekleme

Bu açık geliştirme tanısında R41, Neverball’da canlı çalıştı. R39, R32, S32 ve G32 aynı girişlerin tam kare CPU sonuçlarıdır. Önceki koşuların farklı kamera görüntüleri bu karşılaştırmaya alınmadı. Yeni eğitim veya model seçimi yoktur. Dokuz ölçüm kör kabul, fiziksel GPU, kararlılık veya hız kanıtı sunmaz.

## Aynı kamera ve an

`compare.py`, SHA-256 ile sabitlenen `light32game/measure.py` protokolünü geçici bir dizinde yeniden kullanır. R41 canlı ve R39 ikinci CPU adayları için model adları ve özetleri bağlanır. R32’nin CPU’su R41 ile aynı dışa aktarılan C++ ve model başlığı kontrolünden sonra aynı ikiliyle, R32 ağırlıklarıyla çalışır. Filtre ve modelin sayısal hesaplamasına müdahale edilmez.

Özel Xvfb, Mesa llvmpipe, 320×180, rota 2. Easy, fence ve maze üzerinde 18, 34 ve 52. oyun kareleri. X için ikinci yönlü lamba GL_LIGHT1 kapalı. N oyunun iki ışığıyla eş boy. L tek lambalı, T ve U iki lambalı 640×360 çizimlerdir. Her birinin sRGB8 renkleri doğrusal uzaya açılarak 2×2 ortalanır. X ile aynı aydınlatmadaki **Taa hedefi L’dir**. T hem ışık hem de örnekleme değişimi içerir. N aynı örneklemeyle ışığı sınar. Işık değişim hatası, çıktı−X ile T−L arasında ölçülür. Bu deney uzaktaki fiziksel bir ipucunu tek başına ayırmaz.

Renk hataları doğrusal RGB ortalama mutlak farkıdır. Her kare ve bölüm eşit ağırlıkla birleştirilir. İki lamba arasındaki farkı ayırmak için iç bölge koşulu en yüksek mutlak renk bileşeninde |T−L|≥0,01 ve hem |L−X| hem |T−N|≤0,01 olarak sabittir. Işıktan etkilenmeyen alan N=X ve T=L koşullarını birlikte sağlar. Bölgeler bütün görüntüyü kapsamak zorunda değildir.

## Bulgular

**R41 kararlı iç bölgede T hatasını her karede düşürdü, tam karede R39 ve R32’ye her ölçümde kaybetti.** Kararlı iç bölge ortalama %42,93 alan kapladı. R41’in bu bölgedeki T hatası R39’a göre %5,40 düşük çıktı. Tam karede ise T hatası %4,64, N hatası %8,24 ve tek ışıklı Taa hatası %41,15 daha yüksekti. R39 dokuz karenin tamamında Taa için R32’den daha düşük hata verdi. Yine de Taa’da en düşük hata ham giriş X’teydi.

Her iki ölçekte de ışıktan etkilenmeyen alan ortalama %51,83. R41’in mutlak değişiminin %58,04’ü burada oluştu. R39’da bu pay %17,49 oldu. Bu alanda R41’in T hatası R39’un iki katından fazla. Bulgular, yerel katkının yanında yanlış yerlerde de güçlü bir değişim olduğunu gösteriyor.

### Tam kare

| Çıktı | N | T | Taa (L) | Işık değişim hatası |
|---|---:|---:|---:|---:|
| X | 0,017671 | 0,021017 | 0,004618 | 0,017681 |
| S32 | 0,036790 | 0,038503 | 0,029735 | 0,036647 |
| G32 | 0,017787 | 0,020608 | 0,007850 | 0,017760 |
| R32 | 0,017445 | 0,020494 | 0,006200 | 0,017439 |
| R39 | 0,017368 | 0,020638 | 0,005562 | 0,017372 |
| R41 | 0,018799 | 0,021595 | 0,007851 | 0,018785 |

### Kararlı iç bölge

| Çıktı | N | T | Taa (L) | Işık değişim hatası |
|---|---:|---:|---:|---:|
| X | 0,028641 | 0,028654 | 0,000594 | 0,028648 |
| S32 | 0,024182 | 0,024167 | 0,011742 | 0,024180 |
| G32 | 0,026458 | 0,026447 | 0,006534 | 0,026458 |
| R32 | 0,026892 | 0,026916 | 0,003455 | 0,026900 |
| R39 | 0,027550 | 0,027577 | 0,002477 | 0,027559 |
| R41 | 0,026073 | 0,026088 | 0,003587 | 0,026078 |

### Işıktan etkilenmeyen alan

| Çıktı | N | T | Taa (L) | Işık değişim hatası |
|---|---:|---:|---:|---:|
| X | 0,000000 | 0,002965 | 0,002965 | 0,000000 |
| S32 | 0,041722 | 0,041446 | 0,041446 | 0,041722 |
| G32 | 0,002205 | 0,004236 | 0,004236 | 0,002205 |
| R32 | 0,001236 | 0,003639 | 0,003639 | 0,001236 |
| R39 | 0,000406 | 0,003228 | 0,003228 | 0,000406 |
| R41 | 0,004654 | 0,006636 | 0,006636 | 0,004654 |

## Eşlik ve sayısal doğruluk

Dokuz çiftte kamera, fizik adımı ve sahne zamanı aynı tutuldu. 54 yeniden çizimde arka tampon ve FBO alfa derinliği eşleşti. X, aynı boyutlu tek ışık tekrarları D ve E ile dönüşteki B bayt bayt aynı RGBA verdi. T ve U da dört kanalda aynıydı. Y, girişin alfasını korudu. HUD ölçümden sonra çizildi.

Oyun R41’i ile bağımsız CPU R41’i arasında 1.555.200 RGB8 bileşeninin 25’inde birer kod fark görüldü. Diğerleri eşit. Ortalama mutlak fark 0,0000161 kod. En büyük tek kodluk doğrusal adım olan 254→255 farkı 0,009’dan küçük olduğundan tam kareler ortalamasındaki hedef hatasına olası katkı 0,000000145’in altında. R39 ve R32 ile ölçülen sıralamayı bu fark açıklamıyor.

## Tekrar

Yerel SDK, modeller ve G2 kökünde taze bir çıktı adı gerekir. İlk komut yedi kayıt ve hata durumu testini yürütür. İkinci komut ayrı, sessiz, çevrimdışı kopyada yeni özel Xvfb oturumu açar. Geçici görüntüler ve ikililer otomatik kaldırılır. Duvar saatindeki yük nedeniyle koşuların kamera yolu değişebilir. Eşleştirme tek bir anın içinde yapılır.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
../.work/fresh/bin/python3 s32/next/light41game/test_compare.py
../.work/fresh/bin/python3 s32/next/light41game/compare.py .work/lumen/new-light41.json
```
