# P17D3 • üç piksel adımlı yürütüm

Aday, P17'nin aynı FP32 ağırlıklarını kullanır. C++ örnekleyicisinde komşu ofsetleri ve GLSL'de 49 komşu okuması üçle çarpılır. Merkez koordinatı, sRGB8 dönüşümü, alfa ve HUD sırası değişmez. Tamsayı ofset ölçeklendikten sonra tam çerçevenin sınırına kıstırılır. Yatay erişim en fazla 90 pikseldir. Önceki 30 piksellik karo payı burada yetersizdir. Koşu adı p17d3, ayarlar, CPU, oyun ikilisi, shader ve kurulum özetleri P17'den ayrıdır. Önceki motorun kaynakları değiştirilmez.

Yalıtılmış 320×180 Neverball Linux llvmpipe tanısında 168 oyun karesi, 150 etkin kare, sıfır atlama ve üç F3 geçişi gözlendi. Fizik sayacı 872, en uzun etkin bölüm 5,537338 saniye. Etkin örneklerde tam çerçeve CPU farkı en çok bir RGB8 kodu, HUD sonrasında görünür merkez değişimi en az 11.619 piksel. Kapalıyken X=Y. Aynı kamera tekrarları X=D=B ve T=U, özel X11 penceresinden Z=P RGB doğrulandı. P alfası yapaydır. Bu tanı yeni aydınlatma kazanımını, fiziksel ekranı veya hedef hızı ölçmez.

Bağımsız FP32 kontrolünde görüntü önce her yönde 90 piksellik kenar tekrarıyla genişletilir. Satır ve sütunun üçle bölümünden kalan her ikili için normal P17 ağı dokuz ayrı alt ızgarada yürür. Alt ızgaraların 30 piksellik payı atılıp sonuçlar gerçek konumlarına geri yazılır. Önce örnekleyip sonra sınır eklemek fazlara göre yanlış kenar rengi üretebilir. İlk test girdisi hazırlanırken hatalı NumPy boyut indisi nedeniyle doğrulama başlamadı. İndis düzeltildikten sonra iki 197×113 karede 27 giriş özelliği, ara karar, düzeltme ve sonuç renkleri karşılaştırıldı. PyTorch/C++/GLSL için en büyük p99 1,78814×10⁻⁷, tepe 9,53674×10⁻⁷, dış kenar tepe 4,76837×10⁻⁷. Ekran kodu farkı en fazla 1 ve alfa özdeş. Aynı sentetik girdide normal P17 ile P17D3 arasındaki doğrusal tepe farkı 0,264643. Bu sayı yalnız adımın çıktıyı değiştirdiğini gösterir.

Önceden kurulmuş araştırma ortamında g2 kökünden çalıştırılır. Çıktı adları yeni olmalıdır.

```sh
export PYTHONPATH="$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 LP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export TMPDIR="$PWD/.work/pixel/stride/.tmp"
mkdir -p "$TMPDIR"
../.work/fresh/bin/python3 -B -m stride.p17d3 "$TMPDIR/live.json"
../.work/fresh/bin/python3 -B -m stride.phase_check "$TMPDIR/live.json" "$TMPDIR/parity.json"
```
