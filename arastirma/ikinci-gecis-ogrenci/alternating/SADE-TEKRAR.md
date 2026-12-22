# Sade ölçümünü tekrarlama

Bu çalışma [sabit araştırma dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/22eaa00ccb5d7a6d80fa14952490fb30080a2743/arastirma/ikinci-gecis-ogrenci/alternating) üstünde yürütüldü. Aday [Claude'un 41f5f013 sürümündeki orijinal Sade](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/41f5f01395b56c863d442646bf54c48f5689cfde/arastirma/claude-ogrenilmis-gecis/model/sade.py). [Ön karar ve kapsam](SADE-PLAN.md) ilk sınav açılmadan sabitlendi.

## Ağ bağlantısı

[sade_run.py](sade_run.py) dışarıdaki tek dosyayı özetiyle doğrular ve doğrudan çağırır. `Sade.kare` girdi ve çıktı için 0–255 RGB, hareket için geriye doğru piksel kullanır. `ag(girdi, gecis)` içinde bu RGB 0–1'e çevrilir. Ağ çıktısı Sade'ye 255 ile çarpılıp verilir. Kayan noktalı ara değerler sekiz bite yuvarlanmaz.

- Büyük Silver, otomatik maske açık, SDR, stil yoğunluğu 1. Öğretmen önceki çalışmanın CPU uygulamasıdır. Ağ geçmişi [Motion.align](input_gate.py) üzerinden önceki ham ağ yanıtından kurulur. Güven, dolgu, 0,6 düzeltmesi ve ekran bu geçmişe yazılmaz. Her dizi ayrı başlatılır. t=0'da iki çağrı, devamında birer çağrı vardır.
- A ve B sayaçları birbirinden bağımsızdır. Sıra A0+B0, B1, A1, B2, A2 olarak ilerler. Gerçek 2 referansları her karede iki yuvayı da çalıştırır. Her referansın kendi geçmişi vardır. Sınavda eski çalışmayla aynı R0 ve bağımsız R1/R2 kayıtları kullanılır. t+1009 ve t+2027 kaydırılır. Ana hata kod² olarak `ortalama((M−R1)×(M−R2))`. Negatif değerler korunur. Claude'un imzalı karekök tablosuna çevirmek için `sign(E) × sqrt(abs(E))` kullanılır.
- Ortak kaynaklarda geriye hareket üreticinin kaydıdır. Yerelde arka ve ön plan konum farkı piksel bazında kullanılır. Önceki çalışmanın yerel öğretmeni koordinatları sarar. Sade'nin kendi OpenCV ekran dışı ve güven kuralları olduğu gibi bırakılır. İki yöntemin kenar davranışının birebir aynı olması beklenmez.
- Eğitim koşusunda Sade'nin taze ve taşınan katkıları ayrı tutulur. Taşınan, güvenin düşük olduğu alanda çevreden doldurulmuş olabilir. Ekrandaki 0,6 terimi bunlara dahil değildir. Çözümleme için kırpma öncesi toplam aynı `hazirla` fonksiyonuyla tekrar kurulur ve aday ekranıyla 0–1 ölçeğinde en fazla 0,000002 fark şartı aranır.
- Öğretmenin çalışması için model dosyası ve PyTorch gerekir. Sade'nin birleştiricisi NumPy ve OpenCV kullanır. Daha önceki 486 parametreli tahminci çalıştırılmaz.

## Aynı yüzeyi nasıl izledik?

Eğitim 0–7 için [sade_age.py](sade_age.py) her açılma anındaki arka plan noktasını sonraki 11 kareye tam sayı hareketiyle taşır. Yeniden örtülen veya kaynak RGB değeri değişen noktayı bütün yaşlardan çıkarır. Böylece 1. ve 12. yaşta aynı noktalar karşılaştırılır. Bu ileriye bakan filtre yalnız araştırma ölçümünde kullanılır. Sade'ye veya ağ girişine verilmez.

İki eğitim koşulu ayrıdır. Hareketli koşuda özgün 256×256 dizinin ilk 10 karesi korunur. Son karenin sabit 11 tekrarı sayesinde son açılmalar da 12 yaşa ulaşır. Sabit koşuda 128×128 üzerinde aynı dokunun önündeki nesne bir tekrarda t=3, diğerinde t=4'te kaldırılır. Her biri 12 görünür kareyle biter. Bu koşulda kameranın, zeminin ve aydınlatmanın etkisi sabittir. İki faz aynı eğitim kaynağı sayılır.

Yaş a anında yeni ölçülen geçiş o yüzeyi ⌈a/2⌉ kez gözlemiştir. Üç karşılaştırma aynı piksellerde, o geçişin Gerçek 2'de a, en az 1 olmak üzere a−1 ve ⌈a/2⌉ yaşındaki katkılarını kullanır. İkinci geçişte dolgunun etkisini incelemek için 0,1,3,5,… karelerden ayrı, normal bir Gerçek 2 akışı da kurulur. Bu kontrolün B'si her çağrıda kendi taze P1'ini alır. B sayacı ve örnekleme takvimi Sade B ile aynıdır. Bu kontrol kendi önceki yanıtını taşır. B'nin girdi farkının birikmiş etkisini de içerir.

İki hakemin ayrı katkıları Aᵢ=P1ᵢ−x ve Bᵢ=P2ᵢ−P1ᵢ. Sıralı katkı M için k = Σ[M × (R1+R2)/2] / Σ[M²]. Toplam, ilgili yaşta tüm RGB kanallarında alınır. Bu yönlü kazancın 1'e yakın olması iki görüntünün aynı olduğunu kanıtlamaz. Ek enerji oranı, çapraz fark ve işaretli sapmalar JSON'da saklanır. Havuzda her piksel eşit ağırlıktadır. Düzenlilik kapısında ise her eğitim kaynağı bir oy kullanır. Küçük veya sıfır katkıları tek tek bölmekten kaçınılır.

## Sınav bölgeleri ve iz

[sade_eval.py](sade_eval.py) yalnız son ekranları karşılaştırır. Önceki [ölçü sözlüğü](GIRDI-YONTEM.md) ile aynı olay, renk, çizgi, leke ve zamansal fark kullanılır. Ortak dizilerin x ve mv özetleri hem girdi okumasında hem geometrik katmanları geri alırken denetlenir.

- Olay maskesi hızlı değişimleri ve ekran dışını kapsayabilir. Geometrik açılma hesabında yalnız ön plandan arka plana geçen noktalar kullanılır. Ortak dizilerde önceki katman ve sonraki yaşların hareketle taşınan payı >0,999 olmalıdır. Komşu yaşlar birbirine karıştırılmaz. Yerel dizilerde tam sayı hareketi ve özgün `exposed` etiketi vardır.
- Yaş 1–6 için sınavda mevcut tüm uygun örnekler sayılır. Son yaşlarda örnek sayısı azalır. 4–6 toplamı piksel sayısına göre ağırlıklıdır. Eğitimdeki 12 yaşlık sabit grup ile doğrudan birleştirilmez.
- 20, 21 ve 24'te nesneli ve nesnesiz tekrarlar, aynı yüzeyde kaynak RGB eşitliği kontrol edilerek karşılaştırılır. Her iki Gerçek 2 artığının koşullar arası farkları çarpılır. İz ölçüsü çevrenin tona etkisini içerebilir. 27'nin özel bir nesnesiz tekrarı yoktur. İz orada eşlenmiş gibi raporlanmaz.
- 27'nin olay rengi R−G ve B−G hatalarının çapraz ortalamasıdır. Önceki 811 değeriyle aynı 4 px sonuç yeniden hesaplanır. Görünür yüzde veya algısal renk uzaklığı değildir.

## Komutlar

Başlangıç konumu `arastirma/ikinci-gecis-ogrenci`. [Önceki deneyin ortamı ve sınav önbelleği](GIRDI-YONTEM.md) gereklidir. `D` önceki deneyin referans ve ölçüm dizini, `CLA` sabit Claude klasörü, `SOURCES` dört özgün görselin yeridir. `S` yeni ve boş bir yerel çalışma dizinidir. Python 3.12, NumPy 2.3.5, OpenCV 5.0.0, PyTorch 2.16.0 CPU ve SciPy 1.17.0 kullanıldı.

```bash
export OPENBLAS_NUM_THREADS=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
S=local/sade
mkdir -p "$S/out"
args=("$D" --cla "$CLA" --clips "$D/clips" --local local/alt --names witcher3 satranc kar alien)
teacher=(--source "$CLA/model/sade.py" --weights "$NR_BIG")
python -m pytest -q alternating/test_sade.py
python -m alternating.sade_run "${args[@]}" "${teacher[@]}" --train --cache "$S/train"
python -m alternating.sade_age "$S/train" "$CLA/model/sade.py" "$S/out"
python -m alternating.sade_tables "$S/out" age
```

Sınava geçmeden `age_decision.json` içindeki kararı kaydedin. Deneyde iki ayrı CPU işi için `--shard 0` ve `--shard 1` kullanıldı. Her işlem dört iş parçacığıyla, [önceki CPU hızlandırması](GIRDI-YONTEM.md) ve `--accelerated` seçeneğiyle çalıştı. Hızlandırmasız tekrar için bu seçenek gerekmez.

```bash
python -m alternating.sade_run "${args[@]}" "${teacher[@]}" --cache "$S/exam"
python -m alternating.sade_eval "${args[@]}" --sources "$SOURCES" --cache "$S/exam" --out "$S/out"
python -m alternating.sade_tables "$S/out" exam
```

Ham NPZ, kaynak görüntüler ve öğretmen ağırlıkları GitHub'a dahil edilmez.
