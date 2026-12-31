# R32 ve Neverball’ın yönlü ışığı

Açık geliştirme karşılaştırması. Bu dokuz eşlenik kare model seçimi, eğitim veya kör kabul için kullanılmadı. Ön kayıt `plan.md` dosyasındadır. Önceki R17 deneyiyle kamera konumları farklı olabilir. Burada R17’nin CPU uygulaması R32’nin gördüğü dokuz girişin aynısında çalışır.

## Ölçüm

Yalıtılmış kopyada `game_draw_light` içindeki `light_conf()` normal oyun ışıklarını kurar. X için sonra GL_LIGHT1 kapatılır. Bu işlem dünya ile yansıma çizimlerinde kullanılır. Normal durumda ikinci yönlü ışığın yerel yönü (+8, +32, +8, 0), yayınık ve aynasal RGB bileşenleri (0,8 1,0 0,8), ortam bileşeni (0,7 0,7 0,7). Kaynaklar `share/geom.c` ile `data/lights.txt`. İlk lamba ve genel ortam aynı kalır. Hedef oyunun iki lambalı kendi aydınlatmasıdır. Girdi kasıtlı olarak eksik ışıkla çizilir. Sonuç, normal oyunun zaten iki ışıklı görüntüsünde iyileşmeyi veya küresel aydınlatma doğruluğunu ölçmez.

Özel Xvfb üzerinde llvmpipe ile sessiz, çevrimdışı ayrı ikili kullanıldı. Easy, fence ve maze için rota 2’de hareket sürerken 18, 34 ve 52. oynanış kareleri alındı. Her çiftte aynı sahne zamanı, kamera konumu, bakış noktası ve fizik adımı korunur. Araya HUD, sunum veya fizik adımı girmez. X tek lambalı 320×180 arka tampondur. D ve L tek lambalı tekrar, N iki lambalı eş boy, T ve U iki lambalı yüksek örnekli tekrar, E tekrar tek lamba, B dönüşte arka tampon, Y oyun içi R32. L, T ve U ayrı 640×360 çizimleridir. RGB8 bileşenleri sRGB’den doğrusal uzaya dönüştürülür. Yüksek çözünürlüklü çizimler 2×2 ortalanır. S32, G32 ve R17 için aynı tam karenin CPU sonucu RGB8’e yuvarlanır. R32 CPU’su ayrıca oyun Y ile karşılaştırılır.

Önceki R17 çalışmasındaki alfa uyuşmazlığı için `taa/alpha_probe.py` yöntemi bütün ölçüm tamponlarına uygulandı. Geçici tanı kodu, arka tamponun alfa derinliğine göre RGB8 veya RGBA8 seçer. 54 yeniden çizimin her birinde arka tampon ve ölçüm tamponu sıfır alfa biti bildirdi. Tüm çiftlerde X=D=E=B ve T=U bayt bayt aynı RGBA verdi. X ve Y’nin alfa değerleri de değişmedi. Geçerli çift kararı yalnızca ölçüm eşlemesini ve CPU denetimini gösterir.

## Sonuçlar

Y ile R32 CPU arasındaki en büyük RGB8 farkı dokuz karenin tümünde sıfırdı. Aşağıdaki doğrusal RGB mutlak hataları önce her bölümde üç kare, sonra üç bölüm eşit ağırlıkla ortalanarak hesaplandı. Son sütun, çıktı ile X arasındaki değişimin T−L ışık etkisinden farkını ölçer.

| Çıktı | N eş boy | T dört örnek | L tek ışık dört örnek | T iç bölge | Değişim hatası |
|---|---:|---:|---:|---:|---:|
| X | 0,020333 | 0,024182 | 0,005187 | 0,030748 | 0,020408 |
| S32 | 0,036941 | 0,039327 | 0,029153 | 0,026484 | 0,036860 |
| G32 | 0,020191 | 0,023609 | 0,008469 | 0,028664 | 0,020228 |
| R17 | 0,035575 | 0,038015 | 0,023727 | 0,028812 | 0,035490 |
| R32 | 0,019835 | 0,023444 | 0,006989 | 0,028888 | 0,019890 |

R32, X’e kıyasla T hatasını dokuz karenin tümünde, ortalamada %3,05 azalttı. Eş boyutlu N hatası %2,45 azaldı ancak maze bölümünün 18. karesinde 0,000152 arttı. T−L değişim hatası %2,54 düştü. G32’ye göre T hatası yalnız beş karede düştü ve ortalama kazanç %0,70 oldu. Maze ortalamasında G32’nin T hatası 0,019423 ile R32’nin 0,019447 değerinden düşük.

Önceden belirlenen, ışığa duyarlı ve örnekleme değişiminden az etkilenen iç bölge ortalama %48,18 alan kapladı. R32 burada X’e göre %6,05 iyileşti ancak diğer üç modelin tümünden daha yüksek hata verdi. Her iki çözünürlükte de ışık farkı ölçülmeyen bölgede (N=X ve T=L) alan payı %46,07, toplam mutlak R32 değişimindeki pay %23,17 oldu. Burada T hatası 0,003133’ten 0,003688’e çıktı. Tam karedeki sınırlı olumlu sonuç, ışık etkisinin doğru konumlandırıldığını veya kör kabulü göstermez.

## Tekrar

G2 kökünden, yerel SDK ve dört kayıtlı model hazırken çalıştırın. `post.py` eşlenik oyunu ve iki hesabı birlikte çalıştırır. İlk denemedeki adların üzerine yazılmaz. Geçici dizin ve kareler işlem sonunda kaldırılır. İşlem yüküyle değişen oyun zamanlaması ayrı koşuların kamera yolunu etkileyebilir.

```sh
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
../.work/fresh/bin/python3 s32/next/light32game/test_lightgame.py
mkdir -p .work/lumen
cd .work/lumen
../../../.work/fresh/bin/python3 ../../s32/next/light32game/post.py
```

`lightgame.json` eşlenik karelerin anonim kanıtı, `post.json` ön kayıtlı etkisiz bölge ölçümüdür. Tekrar çıktıları `new-lightgame.json` ve `new-post.json`. On test kayıtları, kimlikleri, yeniden hesaplanan ortalamaları ve geçersiz çiftlerin reddini denetler. Bu deney hız, Windows veya fiziksel GPU testi değildir.
