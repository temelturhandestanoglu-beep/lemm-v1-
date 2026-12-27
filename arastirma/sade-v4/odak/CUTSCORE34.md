# Cut 33 · 34. tur için bağımsız CPU puanlayıcısı

[Ön kayıt](CUT33-PLAN.md) · [Üretici](cut33.py) · [Koşucu](cutrun34.py) · [Hesap](cutscore34.py) · [Yapay sınamalar](test_cutscore34.py)

**Hazırlık aşamasında yalnız küçük yapay diziler kullanıldı.** Tam oyun girdisi, ağ çağrısı, görüntü yakalama veya aday puanı yok. Aşağıdaki tam ölçüm komutları tek aday, kontroller, kaynaklar, iki derleme ve iki ağ sabitlendikten sonra oluşacak ilk kayda aittir.

## Çalışma sırası

`odak` dizininde bugün uygulanabilen komutlar

```bash
source /workspace/scratch/env.sh
taskset -c 2 python3 -B -m unittest -v test_cutscore34
```

Tam çekimden sonra `ROOT` ham kayıt dizini, `PREP` hazırlıkta kaydedilmiş SHA-256, `RECORD` ilk yakalamanın kaydedilmiş SHA-256 değeri olacak. Bu iki değer dışarıda sabitlenmeli. Başka bir içerikle değiştirilen dosyanın yeni özetini kendi doğrulama girdisi olarak kullanmayın.

```bash
taskset -c 2 python3 -B cutscore34.py "$ROOT" --prepared-sha "$PREP" --record-sha "$RECORD" --draft "$ROOT/score.json"
taskset -c 2 python3 -B cutscore34.py "$ROOT" --prepared-sha "$PREP" --record-sha "$RECORD" --verify "$ROOT/score.json"
```

Taslak yalnız yeni dosyaya yazılır. İkinci komut aynı ham veriden tekrar hesaplar ve JSON baytlarının tamamını karşılaştırır. İlkinde RGB ve karşıt renk vektörlerinden kareler ve ön ek toplamlarından 5×5 alanlar bulunur. İkinci geçiş kanalları tek tek açar, kareleri doğrudan toplar ve her pencereyi beş satır ile beş sütun üzerinden tekrar hesaplar. Adres eşlemesi, aralık tanımları, sıralama ve çıktı biçimi ortaktır. İkinci geçiş eşleşmeden taslak sonuç kaydı olarak kullanılmamalı. CPU hesabı ağları veya Vulkan'ı çalıştırmaz.

## Geçerlilik

* Puanlayıcı `cutrun34.verify_capture` sonucunu ilk kayıt özetiyle eşler. Üretici ve planın sabit kimliklerini, puanlama kodunun hazırlıktaki kimliğini, sürüm 3 ve güç 3,00 değerlerini, yöntem sırasını, aday adını, iki ağı, yöntem ve ağ başına 768 kare ve 773 çağrı toplamını denetler. Yöntem listesinde V3 ilk sırada, aday ondan farklı olmalıdır. Sayısal çekirdek V3 ve tek adayla da çalışır. Gerçek çalışmada [seçim listesindeki](SELECT34.md) kontrolleri koşucu belirler.
* Ağa gösterilen ara girdiler ve çağrı dizisi RGB8 çıktısından geri çıkarılamaz. Bu eşlik koşucunun yakalama sırasındaki tam karşılaştırmasına, sürüm ve yuva denetimine ve doğrulanan kayıt zincirine dayanır. Her kolun aynı yöntemler arasındaki oyun ve ağ girdileri eşleşmelidir. Farklı geçmişli kolların ara ağ girdilerinin özdeşliği aranmaz.
* Puanlama her benzersiz oyun tarifinin üç düzlemini CPU'da doğrular, bütün karelerin SHA-256 değerlerini karşılaştırır. Koşucu tam ham dosyayı ve A ile A′ çıktılarının tümünü denetler. Puanlayıcı her ağdaki 66.060.288 bayt/yöntem uzunluğunu, dosya ve kol özetlerini ve A/A′ tam eşliğini sınırlar dahil 160 karede yeniden denetler. Sıra veya kapsam, kontrol, özet ya da yeniden puanlama uyuşmazlığı hata verir. Başarısız çağrının hata çıktısını saklayın. Eksik kayıt sıfır hata sayılamaz.
* Sayısal alan x = 5…218, y = 5…122, toplam 25.252 merkez. 5×5 pencerenin tamamı bu alanda kalır. Kollar ve ağlar ayrı. Aynı adresin farklı zamanları bağımsız sahne sayılmaz. A′ sonuçları zorunlu eşlik nedeniyle A ile aynıdır. İkinci kez ağırlık almaz.

## Sonuç dosyasını okumak

`records[ağ][yöntem]` altında her alan kendi yönteminin çıktılarıyla oluşturulur. Her yöntemin V3 karşılaştırması aynı ağ, kol, kare ve adreste V3'ün kendi karşılaştırmasına göredir.

| Alan | Anlamı |
|---|---|
| `pairs.b-a` | Ana fark. Ortak oyun dizisinden önce görülen renk geçmişinin toplam etkisi. |
| `pairs.join-a`, `pairs.b-join` | Son ön kare eşitken eski geçmiş ve yalnız son ön kare değiştiğinde gözlenen fark. B−A = (B−J)+(J−A) her RGB bileşeninde sınanır. Mutlak değer ve RMS toplanmaz. |
| `pairs.a-cold`, `b-cold`, `join-cold` | Aynı yöntemin temiz başlangıcıyla fark. C ilk karede iki ağ çağrısı alır. Başlangıç biçimi de değiştiği için salt geçmiş ölçümü vermez. |
| `effect[kol]` | Çıkış eksi oyun girdisi. Ön bölüm ve ortak bölüm ayrı tutulur. Etkinin azalması tek başına iyileşme sayılmaz. |
| `new_colour[kol]` | V3 çıktısında R−G ve B−G değişmezken yöntemin en az birinde bir kodu kesin aşan değişim. Her merkez ve geçiş bir kez sayılır. Kare satırı [sabit V3, yeni adım]. |
| `cycles[kol].previous`, `.first` | j = 16…95 için aynı kolun j−16 ve j mod 16 konumuna göre iki ayrı işaretli farkı. Altı çevrimin ilkinden sonraki beşini, ayrıca her q konumunu verir. |
| `repeat_a` | Bütün çıktıları ve ön bölümüyle A'ya eş negatif kontrol. |

Her ölçüm dizisinde `frames` satırlarının mutlak zamanı `offset + satır sırası`. Ön bölüm yerel 0…31, ortak bölüm 0…127. İşaretli fark z, karşıt renk O(z) = (R−G,B−G). `signed_sha256` sayısal iç alanın kare, y, x ve RGB sırasında 16 bit işaretli fark özetidir. Her sayıda düşük anlamlı bayt önce gelir. `columns` sırasıyla işaretli R, G, B toplamı, mutlak kanal toplamı, RGB kareler toplamı, mutlak karşıt renk toplamı, karşıt renk kareler toplamı, kanal tepe farkı sıfırı, biri ve ikiyi kesin aşan merkez sayıları, ardışık işaretli farkın değişiminin RGB kareler toplamı ve en büyük mutlak kanal farkını içerir. Girdi RGB8 değerleri çıkarma öncesinde genişletilir. Enerjiler 32 bit, kare toplamları en az 64 bit tamsayıyla hesaplanır.

`periods` ortalamaları tamsayı paylarından hesaplanır. N merkez-kare, T merkez-geçiş için MAE paydası 3N. RGB RMS için 3N, karşıt renk RMS için 2N ve hareket RMS için 3T kullanılır. Karesel ortalamalarda son işlem kareköktür. İlk karede adım yoktur. Hareketi olmayan aralığın zamansal RMS değeri boş bırakılır. Adımın zamanı ikinci karesidir.

* 0, 1–5, 6–15, sonraki beş tam çevrim, 96–103 ve 104–127 ayrık aralıklardır. Toplamlar `travel` 0–95 ve `stop` 96–127. `entry` yalnız 95→96, `still` 96→97 ve sonrasıdır. Bu özetler tekrar toplanmaz.
* Çevrim karşılaştırmasındaki `step`, iki ardışık j'deki **çevrim farklarının** değişimidir. j = 16'da yoktur. `phases[q]` ilgili beş j satırını toplar. 16 karelik fark gerçek ardışık görüntü hareketiyle birleştirilmez.
* `local` içinde iz, karşıt renk ve adımın yerel değerleri sırasıyla Σ|z|, ΣO(z)² ve Σ(z(t)−z(t−1))². `peak` yöntemin, `delta` yöntem eksi V3'ün en yüksek olduğu adrestir. `peak_columns` piksel ve pencere merkezini, aynı adresteki yöntem ve V3 değerlerini verir. `frame_mean` her karenin merkez başına yöntem, V3 ve fark sırasındaki değerleridir. `worst` tüm zamanın en yükseğini ayrıca saklar. Eşitlikte erken kare, küçük y, küçük x seçilir. Maksimum farkın negatif çıkması mümkündür.
* `pairs.b-a.decay` ana farkın en son görüldüğü ortak kareyi ve duruş karesini ayrı verir. Duruşta hiç fark olmayanlar, 32 karenin tamamında fark görülenler ve duruş içinde fark → sıfır → fark görülenler ayrıdır. `returns_including_travel` ilk farkı hareket sırasında başlayanları da kapsar. `stop_first_nonzero_after_zero` ilk görünümden önce sıfır olanları da sayabilir. Konum maskelerinde `bits` onaltılık baytlar, bayt içinde düşük bitten başlayıp x hızlı ilerler. i numaralı bit ekranda (5 + i mod 214, 5 + ⌊i/214⌋) adresidir. `stop_last_histogram` 96…127 son görünüm sayılarını taşır.

On küçük test kırpımı, 5×5 toplamlarını, işaret ve eşitlik sırasını, uç kodları, çevrimi, 95→96 ayrımını, geri belirmeyi, renk eşiklerini, tek adaylı karşılaştırmayı ve değiştirilmiş denetim kayıtlarının reddini kapsıyor. Tam yakalamanın süresi ve fiziksel donanım davranışı bu testlerle belirlenemez.
