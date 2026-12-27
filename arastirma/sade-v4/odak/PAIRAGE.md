# Geçerlilikten önce ve sonra iki geçişi birlikte düzeltme

**Erken müdahale ağlar arasında tutarlı olmadı.** Daha önce yalnız geçerli geçmişte uygulanan yarı taşımayı komşu desteğiyle erkene çekmek iki düz duvarda da base ağın ortalama izini ve zamansal RMS değerini düşürdü. Alt ağda aynı iki değer arttı. Yaşa göre sınırlama dokulu duvar ve ışıkta ilk geçerliliğe geçişi yumuşattı. Sonraki geçerli adımlarda hatanın bir bölümü geri geldi. İki tanıdan hiçbiri tüm koşullarda yerel kaybı gidermedi.

[Ölçüm öncesi tanım](PAIRAGE-PLAN.md) SHA-256 `3f290d64c7436b6d25315da2b4b774fafdfb06d7dc53024ae3d2d11f2ac5ccc8`. Bu çalışma Beech üzerinde, 3,00 gücünde yerel yazılımsal Vulkan tanısıdır. Bir aday seçimi veya fiziksel oyun, GPU ve süre sınavı yapılmadı.

## İki müdahale

**Yarı** önceki [Stillpair](STILLPAIR.md) çalışmasının geçerli geçmişte iki geçişe birlikte uygulanan w = 0,5 taşımasıdır. **Kısmi** aynı iki geçişi w = u/2 ile duvar öncesi değerlere yaklaştırır. **Yaş** bu ağırlığı n/√(n² + (D/2)²) ile çarpar. D iki çift arasındaki en büyük kanal farkının RGB8 kod karşılığı. u kırpılmış g_used, n ise g_new. Koşullar grup içinde 3,00 güç, sıfır boşluk, pozitif n, 0,25 piksel altı hareket ve sıfır v4_change. İlk iki geçişin yönleri birlikte korunur. Nihai RGB8 çıkışına zorunlu bir adım sınırı konmaz.

Geçerli geçmişte u = 1. Kısmi taşıma bu konumlarda yarı taşımayla tüm RGB8 kanallarında eşleşti. Geçersiz geçmişte u, çevrenin ağırlıklı güveni. Bu durumda da u = 1 görülebildi. Birinci yaşta iki tanının da olumlu ağırlıkla çalışabildiği merkez yoktu. Hareketsiz bir merkezde v4_change = 0 yüksek uyumla erken dönüşten de gelebilir. n, g_late ve çevreden türetilir. Doğrudan bir yaş sayacı olarak kullanılamaz.

## İz ve zamansal RMS

Her hücre altı yaşın **ortalama mutlak izi / beş geçişin zamansal RMS** değeridir. Birim RGB8 kodu. İşaretli hata, her yöntemin olaylı ve olaysız çıktıları arasındaki kanal farkıdır. RMS ardışık iki işaretli hata farkının kare ortalamasının köküdür. Her ağda düz 30 ve dokulu 30 için ayrı ayrı 11.172, düz 60 için 4.746, ışık için 77.044 merkez incelendi.

| Ağ ve koşul | V3 | Beech | Yarı | Kısmi | Yaş |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,03027 / 0,16100 | 0,02958 / 0,15936 | 0,02996 / 0,15925 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,02568 / 0,13048 | 0,02120 / 0,12145 | 0,02159 / 0,12133 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,46419 / 0,59150 | 0,43484 / 0,58360 | 0,46745 / 0,57953 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,43320 / 1,01037 | 0,43320 / 1,01037 | 0,45793 / 1,00018 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,03500 / 0,18236 | 0,03737 / 0,18743 | 0,03737 / 0,18638 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,01929 / 0,13612 | 0,02166 / 0,16246 | 0,02082 / 0,15835 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,42043 / 0,62087 | 0,40476 / 0,63210 | 0,42637 / 0,62252 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,33005 / 0,81717 | 0,33005 / 0,81717 | 0,34362 / 0,81498 |

Her iki tanıda da V3'e göre sekiz ortalama iz ve sekiz zamansal RMS düştü. Beech'e göre ışığın RMS değeri iki ağda da yükseldi. Düz 60 koşulunda alt ağın yarı taşımadaki 0,13612 değeri kısmi destekle 0,16246'ya çıktı. Aynı kesitte sıfırdan uzaklaşma 53'ten 333'e yükseldi.

## Uzaklaşma ve dönüş

Her hücrede beş geçiş boyunca **sıfırdan uzaklaşma / sıfıra dönüş** toplamı var. Birim kanal kodu. İşaret değişiminde iki mutlak hatadan küçüğü her iki yöne de eklenir. Böylece iki sütun değerinin toplamı mutlak değişim, farkı son ve ilk mutlak hata arasındaki değişim olur.

| Ağ ve koşul | V3 | Beech | Yarı | Kısmi | Yaş |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 4.518 / 1.794 | 3.254 / 5.716 | 639 / 3.705 | 595 / 3.661 | 592 / 3.658 |
| base düz 60 | 1.157 / 209 | 367 / 1.086 | 209 / 1.003 | 128 / 922 | 127 / 921 |
| base dokulu 30 | 11.334 / 41.716 | 7.916 / 38.251 | 4.714 / 39.481 | 3.427 / 38.194 | 4.150 / 38.086 |
| base ışık | 48.368 / 669.253 | 41.129 / 433.689 | 18.913 / 423.498 | 18.913 / 423.498 | 23.545 / 425.998 |
| alt düz 30 | 1.929 / 8.757 | 2.469 / 5.522 | 903 / 4.650 | 1.060 / 4.807 | 1.035 / 4.766 |
| alt düz 60 | 366 / 2.535 | 499 / 1.442 | 53 / 1.212 | 333 / 1.492 | 286 / 1.445 |
| alt dokulu 30 | 14.599 / 38.044 | 9.579 / 36.277 | 6.680 / 36.894 | 6.525 / 36.739 | 6.673 / 36.395 |
| alt ışık | 42.990 / 477.770 | 34.523 / 331.883 | 14.933 / 320.537 | 14.933 / 320.537 | 17.444 / 321.949 |

## Geçerlilik sınırı

Aşağıdaki her hücre sırasıyla 0→0, 0→1 ve 1→1 geçişlerinde **yarı taşımaya göre zamansal kare hata farkını** verir. 0 geçersiz, 1 geçerli geçmişi gösterir. Birim kod². Negatif sayı kazançtır. 1→0 gözlenmedi.

| Ağ ve koşul | Kısmi 00 / 01 / 11 | Net | Yaş 00 / 01 / 11 | Net |
|---|---:|---:|---:|---:|
| base düz 30 | −53 / −35 / 0 | −88 | −65 / −81 / +52 | −94 |
| base düz 60 | +264 / −426 / 0 | −162 | +252 / −431 / +15 | −164 |
| base dokulu 30 | +5.096 / −6.652 / 0 | −1.556 | +3.664 / −8.014 / +2.001 | −2.349 |
| base ışık | 0 / 0 / 0 | 0 | 0 / −39.808 / +16.134 | −23.674 |
| alt düz 30 | −474 / +788 / 0 | +314 | −482 / +737 / −7 | +248 |
| alt düz 60 | +436 / +124 / 0 | +560 | +415 / +71 / −20 | +466 |
| alt dokulu 30 | +3.161 / −803 / 0 | +2.358 | +2.212 / −2.502 / +634 | +344 |
| alt ışık | 0 / 0 / 0 | 0 | 0 / −10.124 / +5.981 | −4.143 |

Kısmi taşıma alt dokuda 0→1 geçişini 803 kod² azaltırken önceki geçersiz adımı 3.161 kod² büyüttü. Bu kez kayıp daha erken geldi. Yaş sınırı alt dokuda 0→1 kazancını 2.502 kod²'ye çıkardı. Geçersiz adımın 2.212 ve sonraki geçerli adımların 634 kod² ek hatası bu kazancı aştı.

Işıkta kısmi taşıma yarı taşımayla özdeş. Yaş sınırlaması base ağda ikinci yaşta −39.808, sonraki yaşlarda sırayla +4.768, +3.306, +6.610 ve +1.450 kod² fark üretti. Alt ağda aynı dizi −10.124, +1.720, +1.144, +2.211 ve +906. [Önceki sabit kod sınırına](PAIRLIMIT.md) benzer şekilde ilk geçerlilik maliyeti kısmen sonraki adımlara taşındı.

## Destek, yaş ve faz

Geçersiz geçmişte müdahaleye açık merkez-yaş sayıları iki ağda eşit çıktı. Aşağıdaki ayrımlar aynı kümenin ayrı sayımlarıdır. Sınıflar FP32 karşılaştırmalarıyla belirlenir. Gösterim için ayrıca alınan baytlar bu kararı vermez.

| Koşul | Açık | 0 < u < 1 | u = 1 | 0 < n < 1 | n = 1 |
|---|---:|---:|---:|---:|---:|
| Düz 30 | 6.744 | 5.531 | 1.213 | 83 | 6.661 |
| Düz 60 | 5.284 | 4.434 | 850 | 455 | 4.829 |
| Dokulu 30 | 6.492 | 5.396 | 1.096 | 371 | 6.121 |
| Işık | 0 | 0 | 0 | 0 | 0 |

Kısmi taşımanın yarıdan ayrıldığı merkezler yalnız ikinci ve düz 60'ta ayrıca üçüncü yaştadır. Aşağıdaki faz, geçişin bitiş karesinin pc.slot değeridir. Her iki fazda işaretli kare hata farkları tüm geçişleri kapsar. Faz ile yaş aynı koşullarda birlikte değişebilir. Özellikle ışıkta ikinci yaş her zaman faz 1'e düşer. Bu sayılar bağımsız bir faz etkisi göstermez.

| Ağ ve koşul | Kısmi farklı merkez, yaş 2 / 3 | Kısmi faz 0 / 1, kod² | Yaş faz 0 / 1, kod² |
|---|---:|---:|---:|
| base düz 30 | 1.068 / 0 | −325 / +237 | −314 / +220 |
| base düz 60 | 426 / 102 | −81 / −81 | −84 / −80 |
| base dokulu 30 | 3.707 / 0 | −1.356 / −200 | −1.611 / −738 |
| base ışık | 0 / 0 | 0 / 0 | +11.378 / −35.052 |
| alt düz 30 | 1.140 / 0 | −488 / +802 | −517 / +765 |
| alt düz 60 | 527 / 69 | +56 / +504 | +45 / +421 |
| alt dokulu 30 | 3.633 / 0 | −239 / +2.597 | −1.261 / +1.605 |
| alt ışık | 0 / 0 | 0 / 0 | +3.931 / −8.074 |

## Yerel tepeler

Her hücrede V3'e göre en büyük **tek piksel / 5 × 5 pencere** geçiş kare hatası artışı var. Birim kod². Her pencerede 25 pikselin aynı yaşta ve aynı karede olması gerekir. Ayrı yöntemlerin en kötü konumları farklı olabilir.

| Ağ ve koşul | Beech | Yarı | Kısmi | Yaş |
|---|---:|---:|---:|---:|
| base düz 30 | 2 / 47 | 1 / 25 | 2 / 25 | 2 / 25 |
| base düz 60 | 2 / 25 | 1 / 25 | 2 / 25 | 2 / 25 |
| base dokulu 30 | 30 / 112 | 48 / 181 | 76 / 197 | 48 / 169 |
| base ışık | 43 / 184 | 129 / 422 | 129 / 422 | 62 / 335 |
| alt düz 30 | 2 / 39 | 2 / 39 | 2 / 39 | 2 / 39 |
| alt düz 60 | 3 / 25 | 3 / 15 | 3 / 23 | 3 / 23 |
| alt dokulu 30 | 13 / 67 | 31 / 158 | 31 / 221 | 19 / 190 |
| alt ışık | 49 / 603 | 49 / 603 | 49 / 603 | 49 / 603 |

* Alt dokuda önceki yarı taşımanın (106,101) penceresi 6. karede +158 kod² iken kısmi destekte +177 ve yaşta +105 oldu. Yeni en kötü pencere ikisinde de (44,80), 2. kare. Merkezinde geçerlilik 0→0, u baytı 0→244 ve n baytı 255→255. İkinci yaştaki hata yarıda (1,2,1), iki tanıda da (0,1,1). Birinci yaşın (1,3,2) hatasından daha hızlı dönmek bu merkezde kare hatayı 2'den 6'ya yükseltti. Pencere artışı yarıda +46, kısmi destekte +221 ve yaşta +190.
* Base dokuda yarının önceki (73,112) penceresi 4. karede +181, kısmi destekte +181 ve yaşta +162. Yeni tepeler kısmi destekte (107,115) ve yaşta (77,75) konumuna kaydı.
* Alt ışıkta (371,207), 7. karede +603 kod² korundu. Merkezde n baytı 10→0, ortak işlem koşulu her iki uçta da kapalı. Beech ve üç taşımanın ilk hatası (−5,3,1), sonraki hata sıfır. Base ışığın önceki (107,71) penceresi 7. karede +422'den yaş sınırlamasıyla +335'e indi.

## Denetim ve yeniden üretim

[Betik](pairage.py), [kayıt](evidence/pairage.json) ve [testler](test_pairage.py) bu tanıya aittir. Yerel Mesa 25.2.8 ve llvmpipe LLVM 20.1.2 ile 384 × 216 çözünürlükte 2 ağ × 4 koşul × 2 eş × 4 yol × 12 kare = **768 yeni kare** işlendi. Dört yol V3, iki tanı ve yalnız işaret döndüren ayrı geçici gölgelendiricidir. İşaret yolu kalite hesabına katılmadı. Önceden kaydedilmiş Beech ve yarı çıktılarına ait ham kanalların SHA-256 özetleri ve tam hata toplamları doğrulandı. Yeni V3'ün 7.497.648 ölçüm kanalı iki eski yerel kayıtla eşleşti. Beech ve V3 için 48 önceki CI satırı ile yarı taşımanın önceki yerel 24 satırı da denetlendi. Olaysız eşlerde veya ortak koşul ve pozitif u dışında Beech'ten ayrılan RGB8 kanalı yoktu.

Normal Vulkan SPIR-V'sinde Beech, kısmi ve yaş için aynı 173 görüntü okuma, 47 yazma ve 18 bariyer var. Matematik komutu sayıları sırasıyla 1.987, 1.995 ve 2.005. Bunlar statik sayımlar. İki tanı yeni geçmiş durumu yazmadı. Ton ve güç yolu korundu.

Kayıtta `strata` her yaş, önceki ve şimdiki geçerlilik, sıfır boşluk, faz, ortak koşul, u ve n sınıfı için sayım içerir. Sınıf 0 sıfır, 1 ara değer, 2 tam birdir. İlk yaşta önceki geçerlilik −1 ile gösterilir. `scores` dizileri bu satırlarda mutlak iz, zamansal kare hata, uzaklaşma ve dönüş toplamlarıdır. `changed` Beech'e, `vs_half` yarıya göre farklı RGB8 merkezlerini kısmi ve yaş sırasında sayar. `at_old` aynı eski penceredeki ham kare hata toplamlarını saklar. `contrasts` sağ yöntem eksi sol yöntem farklarıdır. `spots` tepe merkezlerindeki altı RGB hatası ve işaretleri verir. Konum ve kare sıfırdan, yaş birden başlar.

Kayıt doğrulaması için ilk komut yeterli. Yeniden ölçümde aynı yerel Mesa ortamı ve [Glade](GLADESURFACE.md) ile [Stillpair](STILLPAIR.md) çalışmasının geçici klasörleri gerekir. `v3` dondurulmuş ikilileri, `result` Glade klasörünü, `half` yarı taşıma klasörünü gösterir. Odak dizininden çalıştırın.

```bash
taskset -c 3 python3 -B test_pairage.py
export TMPDIR=/workspace/scratch/pairage
mkdir -p "$TMPDIR"
log=$(mktemp)
taskset -c 3 python3 -B pairage.py --capture "$v3" "$result" | tee "$log"
age=$(head -1 "$log")
taskset -c 3 python3 -B pairage.py --collect "$age" "$result" "$half"
taskset -c 3 python3 -B test_pairage.py
```
