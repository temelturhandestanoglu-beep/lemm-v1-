# P20 araştırma istemcisi

`p20_engine.py` yalnız SHA-256 özeti 3b8da5b4… olan P17 ağını kabul eder. Aynı ağ iki ayrı çevrede değerlendirilir. Tamsayı ofsetler ilk hesapta bir, ikincide üç piksellik birimlerle uygulanır ve görüntü kenarına kıstırılır. Gerekli çevre payı 90 pikseldir. İki hesabın da 27 özelliği, ek aydınlatmanın yerel katsayısı ve renk düzeltmesi tek GLSL geçişindedir. `gate.json` içindeki beş katsayı C++ ve GLSL'ye aynı FP32 değerleriyle gömülür. Küçük uçlu beş FP32'nin SHA-256 özeti b27b24d68be2bdffdc9ba6fd3174a2e6228e3a4b723eac93f1973ff3e65e2ff9. Yürütüm kimliği bu özeti, katsayıları, üreteci, adım ayarını, kaynakları, ağ dosyası ve ikilileri ayrıca içerir.

Yerel katsayı için sırasıyla sabit terim, bir piksellik çevrenin 6–8 özelliklerinin ortalaması, 12–14 özelliklerinin iki çevre arasındaki mutlak fark ortalaması ve iki çevrenin 24 numaralı destekleri kullanılır. Özellik numaraları sıfırdan başlar. Katsayı [0,1] sınırına alınır. Geniş düzeltme ile dar düzeltmenin farkı Rec.709 parlaklığına indirgenir ve katsayıyla çarpılır. Bu tek sayı dar düzeltmenin üç kanalına da eklenir. Görüntü yalnız sonuçta kırpılır. Kapalı F3 yolu ve alfa aynen korunur.

CPU normal modunda doğrusal HWC RGB FP32 girer ve çıkar. zero dar hesabı, one geniş parlaklığı, off kimliği verir. layers modunda her piksel için 24 sayı yazılır. 0–2 dar düzeltme, 3–5 geniş düzeltme, 6–9 karar girdileri, 10 ham karar, 11 etkin katsayı, 12 parlaklık farkı, 13 ağırlıklı ek, 14–16 düzeltme, 17–19 kırpılmamış sonuç, 20–22 son renk, 23 sıfır.

Araştırma ortamında g2 kökünden önce motor, sonra parite çalıştırılır. Aynı çıktı adları tekrar kullanılamaz. İlk komut ayrı ve çevrimdışı Xvfb açar. İkincisi Mesa'nın görünmeyen OpenGL bağlamında 27 özellikli geniş dalı dokuz fazla örneklenen normal PyTorch P17 hesabından bağımsız olarak denetler.

```sh
export PYTHONPATH="$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
export TMPDIR="$PWD/.work/pixel/wide/.tmp"
mkdir -p "$TMPDIR"
../.work/fresh/bin/python3 -B -m wide.p20_engine "$TMPDIR/live.json"
../.work/fresh/bin/python3 -B -m wide.verify_p20 "$TMPDIR/live.json" "$TMPDIR/parity.json"
```

P20 easy turunda 320×180, 168 oyun karesi, 150 etkin, 0 kaçırma, üç F3 geçişi, 1.310 fizik sayacı, 8,83923 saniye en uzun etkin bölüm, HUD sonrası en az 11.728 görünür merkez pikseli ve tam karede en fazla bir RGB8 kod farkı gözlendi. X11 sunum karşılaştırması RGB ile sınırlı. X ve Y alfa eşitliği ayrıca sınandı. Bu ağır işlevsel tanıdan fiziksel ekran, hız, dayanıklılık veya kör kalite kararı çıkarılmaz.

Sentetik parite denemesinde PyTorch/C++/GLSL ara değerlerinde en yüksek p99 2,38419×10⁻⁷, tepe hata 4,17233×10⁻⁷, kenar tepe hatası 2,38419×10⁻⁷, RGB8 tepe 1, alfa özdeş. Etkin katsayı 0 ve 1 sınırlarına ulaştı. Bu örneklerde eklenen doğrusal parlaklığın en büyük mutlak değeri 0,0702494 oldu. Ayrı CPU denetimlerinde off girişle özdeş, zero ve one en fazla 1,78814×10⁻⁷ farklıydı.
