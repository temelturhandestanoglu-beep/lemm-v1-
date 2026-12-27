# PRISM37 sonuçlarının salt okunur özeti

[Okuyucu](prismread38.py), [iki Python okuması](PRISMSCORE37.md) ve [bağımsız C++ denetimi](PRISMCHECK37.md) tamamlandıktan sonra kullanılır. Yalnız Python standart kitaplığı gerekir. Görüntü, ham girdi, ham çıktı ve GPU açılmaz. Geliştirme sırasında [on küçük yapay sınama](test_prismread38.py) geçti. İlk ölçüm sonucu bu belgeye dahil edilmedi.

## Çağrı

```sh
source /workspace/scratch/env.sh
taskset -c 4 nice -n 12 python3 -B -m unittest -v test_prismread38
taskset -c 4 nice -n 12 python3 -B prismread38.py "$ROOT" \
  --score "$SCORE_FILE" --check "$CHECK_FILE" \
  --score-sha "$SCORE_SHA" --check-sha "$CHECK_SHA" > "$OUT/review.json"
```

`ROOT` içindeki dosyalar [koşucunun](PRISMRUN37.md) özgün `lock.json`, `prepared.json` ve `run.json` belgeleri olmalı. `--score` ve `--check` verilmezse aynı dizinin `score.json` ve `check.json` dosyaları kullanılır. İki SHA-256 değeri ilk doğrulanmış kayıttan alınır. İstenirse `--manifest-sha`, `--prepared-sha`, `--record-sha` ve `--selection-sha` ile dış kimlikler de zorunlu tutulabilir. `--selection` varsayılan olarak `evidence/selection37.json` kullanır. Yalnız sıfır çıkış kodu ile tamamlanmış çağrının JSON çıktısı geçerlidir.

Puanın çekim, hazırlık ve kilit özetleri doğrulanır. Kilitteki seçim, iki yöntemin `evidence/drift35a_methods.json` kimlikleri, seçilen program, kayıtların ortak alanları, puan ve C++ kaynakları ile yöntem ve 32 koşul sırası eşleşmelidir. C++ kaydının puan kimliği ve 96 adet `PC37` satırındaki yaş toplamları, renk ve taşma sayımları ile piksel hareket tepesi yeniden karşılaştırılır. Tamsayılar birebir aynı olmalı. Beş ortalamada fark 10⁻¹⁰ altında, raporlanan en yüksek mutlak farkla aynı olmalı. Okuyucu arşivdeki ham RGB8’i yeniden puanlamaz. Ham dosya ve adres eşliği için önceki denetimler gereklidir.

## Sonucu okuma

- `overall.methods` güç 3,00 için V3, Mast ve tek seçilmiş yöntemi gösterir. Örtücülü çıktıdan her yöntemin kendi temiz çıktısı çıkarılır. Merkez sayısı n, altı yaş ve beş geçiş üzerinden iz MAE toplamı 18n’ye, hareket kareleri toplamı 15n’ye, R−G ile B−G kareleri toplamı 12n’ye bölünür. Son ikisinde karekök alınır. Genel değer, tüm koşulların tamsayı toplamlarından gelir.
- `overall.comparisons` içinde `önceki/sonraki` farkı sonraki eksi öncekidir. MAE, hareket RMS veya karşıt renk RMS’den en az biri artmışsa koşul bir kez kayıp sayılır. V3 ve Mast karşılaştırmaları ayrıdır. `records` her koşulu korur. `new` ve `stable` daima V3’ün sabit olduğu adımları temel alır. Olay renginde tek kodu kesin aşan değişim ile 3×3 temiz aralığı bir koddan fazla aşan yeni taşma ayrı sayılır. Taşmanın `peak` değeri sabit noktalıdır, kod için 10.000’e bölünür.
- `overall.worst` ve her koşulun `worst` alanında yöntem başına mutlak uçlar ile aynı konumdaki yöntem farkları var. `worst` RGB mutlak toplamını, `worst_step` hareket karelerini, `worst_chroma` iki renk bileşeninin karelerini kullanır. Pikselin işaretli izi tekrar hesaplanır. 5×5 yama 25 merkez toplamıdır. Kareler gözlenen merkez sayısına göre karşılaştırılır. Eşitlikte ilk koşul korunur. Tüm farklar negatifse en büyük fark da negatiftir.
- `overall.line` ve `factors` altındaki `line` temiz çıktıda yatay ve düşey çizgi–zemin kontrastını ayrı inceler. `pairs` komşu sayısı, `observations` altı yaştaki toplamdır. `norm_ratio` çıkış ve girdi kare toplamları oranının kareköküdür. `weaker`, `erased`, `reversed` zayıflama, silinme ve yön değiştirme sayılarıdır. İşaretli ve mutlak R−G ile B−G toplamları da korunur. İz azalırken çizgi siliniyorsa sonuç tek başına kazanım göstermez.
- `factors` ağ, hız, yön, kanal düzeni ve rehberi ayırır. `groups` ve `overall.line.*.by_line` ilk açık yuva, faz, motif ve pozlama gibi alt grupları içerir. Paydası sıfır olan ölçü boş bırakılır. Kesişen gruplar toplanmaz.
- `matched` iki hızda aynı dünya adresi ve fiziksel andaki örneklerle 2/60 saniyelik ortak geçişleri kullanır. Hız kırılımının tüm yerel kareleri bu eşleşmeye girmeyebilir. `factor_difference` ayna ve kanal ikizlerinin artık farklarını, `guide_difference` yanlış eksi doğru rehber etkisini verir. Son duruşa giriş ile sonraki adımlar ayrı tutulur.

Bu 32 koşul aynı sahne ailesinin tekrarlarıdır. Yazılımsal Vulkan kaydından fiziksel GPU hızı, oyun uyumluluğu veya ürün onayı çıkarılamaz.
