# İlk iki görünür kare • V3 araştırması

Amaç, bir nesnenin arkasında yeni açılan yüzeyi yalnız ilk iki karede onarmak. Ürünleştirilmeyen, kaydedilmiş ağ çıktılarının üzerinde çalışan deneylerdir. Birinci referans V3 2.00. Her güç yalnız kendi V3 karşılığı ile kıyaslanır. V3 kodu ve FPS ayarları değişmez. Onarım V3 geçmişine yazılmaz. Kaynak [893643c6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/893643c64a5e2bc5eddf53a68085bb364ae68736).

[Ölçümler ve karar](SONUC.md)

## Deneyler

- **depth2**. Normal ve tam derinlik hesabının iki bağımsız kaydı alınır. Yeni açılma algılandığında iki kare boyunca tam derinlikli görüntünün o pikselini gösterir. Normal V3 kaydına geri besleme yapılmaz. İki kayıt kullanan bir teşhis deneyidir. Tek ağ çağrısının maliyetini temsil etmez. Ağın kendi içindeki derinlik rejimini değiştirip iki kare sonra eski durumuna döndüren bir uygulama sınanmadı.
- **local2**. Ön plandaki nesne ile açığa çıkan yüzeyin aynı eski adrese yönelmesini, ham renk değişimini ve varsa derinliği kullanır. Yüzeyin sağlam noktalarındaki V3 parlaklık katkısını ağırlıklı medyan ile tahmin eder. Aykırı katkıyı RGB8'de en çok bir kod değiştirir, üç kanala aynı farkı ekler. İnce çizgi ve taşma denetimi vardır. `local2_noz` derinlik kullanmaz.
- **same_surface**. Statik zeminin daha önce görüldüğü iki karenin rengi, hareketi ve derinliği tutarlı ise açılıştan sonra parlaklığı en çok bir kod düzeltir. En çok 12 kare geriye bakar. Bu yöntem için geçmiş maliyeti ayrıca değerlendirilmelidir.
- **V3 ve V3_noz**. Ürün kısıtına sahip derinlikli kontrol ile derinliksiz kontrol. 1.00 ve 2.00'da motor kılavuzu ağa bağlamadığı için aynı kayıt kullanılır. 3.00'da kılavuzsuz kayıt ayrıca alınır.

- **donors**. Aynı karede 3 × 3 ham renk ve yuvarlanmış derinlik yaması eşleşen sekiz durağan nokta arar. Sekizinin de işaret ettiği yönde, eski nesnenin renk farkının en büyük olduğu kanala bir kod uygular. Tekrarlı duvarı olan ilk test sahnesi bu yöntemin lehinedir.
- **region ve region_pair**. Durağan ve birbirine bağlı, benzer derinlikte en az 64 piksellik yüzeyler için düzeltme yönü tahmin eder. Aynı karede benzer ham renk ve derinlikteki noktaların V3 katkısıyla karşılaştırır. region_pair daha düşük eşik kullanır ve ters sapma gösteren ikinci bir kanala da dokunabilir.
- **guard ve guard_flat**. Her iki model ve üç güçte aynı kuralları kullanır. Yüzeyin en az %90'ı için 16 veya daha çok destek pikseli arar. Eski nesne renginin baskın kanalındaki sapmayı, diğer iki kanaldaki yönü ve dağılımı denetler. Güven yeterliyse tek kanala bir RGB8 adımı uygular. Birbirine komşu düzeltmeler çizgiyi yok edecekse veya yönünü çevirecekse geri çeker. guard_flat, ham görüntüde ve V3'te aynı kalan kanalın iki komşu arasında ayrılmasını da engeller. Bu korumalar şeritsiz referansı göremez. Kusursuz koruma sağladıkları varsayılmaz.

Hiçbir düzeltici şeritsiz ikizi, gelecek kareyi, sentetik şeridin koordinatını veya hareket hızını girdi olarak almaz. Bu bilgiler yalnız sahne üretimi ve puanlamada kullanılır. Onarım ağa geri beslenmez. Bazı yöntemler ikinci karede işareti ters çevirmemek için ilk karenin düzeltmesini kontrol eder. İlk iki yaştan sonra V3'e dönüş sıçraması, değişen piksel sayısı, yeni renk olayı, yeni hale, kenar kaybı, yönlü ve ters iz ayrı tutulur. Sabit ve hiç kapanmamış alanlarla ön planın korunması zorunludur.

## Yeniden çalıştırma

Debian 13, x86-64. Depo kökünden ve yalnız deney için oluşturulmuş boş, tek kullanımlık bir ortamda çalıştırın. İlk adım paket yükler. Özel Vulkan sürücüsü sistem sürücüsünün yerini almaz.

```bash
set -euo pipefail
d=arastirma/sade-v4/mochi/ilkiki
sha256sum -c arastirma/sade-v4/v3.sha256
export SADE_SECOND=0
# İkinci sahne için üstteki değeri 1 yapıp yeni bir lab diziniyle başlayın.
scene=()
if [[ $SADE_SECOND == 1 ]]; then scene=(--second); fi
lab=$(mktemp -d)
bash "$d/mesa_ci.sh" "$lab" deps
bash "$d/build_net.sh" "$lab"
bash "$d/mesa_ci.sh" "$lab" driver
bash "$d/mesa_ci.sh" "$lab" probe
(cd "$d" && python3 -B -m unittest -v test_alici test_metrics test_guard test_second test_motion)
for model in small silver; do
  bash "$d/capture.sh" "$lab" "$model"
  mv "$lab/clips" "$lab/$model"
  python3 -B "$d/analyze.py" "$lab/$model" --out "$lab/$model.json" "${scene[@]}"
done
python3 -B "$d/archive_scores.py" "$lab" "$lab/evidence" "${scene[@]}"
```

[İlk kayıt koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52131778678). Sürücü ve eğitimli ağ çalıştırıcısı, bu dalın dayandığı [laboratuvar kaynaklarından](../README.md) derlenir. 2.1.19 arşiv kimliği, ilgili tek ağırlık, 133 ortak dosya ve V3 shader çifti doğrulanır. İlk sahnede ağ başına 14 blok vardır. [İkinci koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52136080408) yalnız normal V3 üzerinden altı blok çalıştırır. Yalnız test girdisindeki üç RGB ifadesi değiştirilir. İki sahnede de koşular bağımsız birer süreçte tekrarlanır. Blok başına sekiz kare, dokuz ağ değerlendirmesi ve yedi geçmiş okuması beklenir. Her güçte hareketli kayıt ve şeritsiz ikiz vardır. İlk kare iki çağrı, sonraki kareler birer çağrı alır. Tekrarlar aynı çıktıyı vermedikçe puanlama yapılmaz.

Önceden kaydedilmiş çıktılardan yeniden puanlamak için arşivi açıp `python3 -B analyze.py AÇILAN_DİZİN --out yeni.json` kullanılabilir. İkinci sahne için `--second` eklenir. İlgili modelin iki süreç kaydı, günlükleri ve ilk sürecin RGBA dosyaları gerekir. Ham kayıtlar kısa süreli Actions çıktısıdır. Sonuç dosyalarında kaynak ve çıkış kimlikleri vardır. Yeni koşunun birincil referansı daima kendi V3 kontrolüdür. `prior.json` aynı temel kayıttaki [önceki deneylerden](../SONUC-42.md) alınan mevcut dosya özetlerini ayrıca karşılaştırır.

## Sınırlar

İki test de 320 × 320 çözünürlükte sekizer karelik yapay hareket dizileri kullanır. Aynı geometri ve hız tutulur. İlk sahne turuncu nesne ve desenli koyu duvar, ikincisi mavi nesne ile düz koyu, ince desenli ve damalı üç yüzey içerir. Aynı sahne içinde ilk iki karede 27.976 ve altı yaşta 58.104 piksel-kare ölçülür. Bir halo sayımı bir insanın ekranda gördüğü ayrı bir kusur sayılmaz. Başarı için tek bir ortalamanın düşmesi yetmez. Özellikle V3 2.00'ın korunması, ters iz, yeni hale ve kenar kaybı önemlidir. Fiziksel RX 9070 XT, oyun, NVIDIA, XeMFG ve zamanlama sınavları bu çalışmanın dışındadır.


## Sonuç dosyaları

[İlk sahne](evidence/warm-1.csv) ve [ikinci sahne](evidence/cool-2.csv) tablolarında her güç için ayrı V3 kontrolü bulunur. [Yüzey ayrımı](evidence/materials.csv) yalnız ikinci sahneye aittir. Şerit ve şeritsiz ikiz, aynı anda ve aynı konumda karşılaştırılır. Ölçüm kodu [stripe.py](../stripe.py) ile aynıdır. İkinci sahnede yalnız hareketli nesne ve duvar renkleri eşlenir.

- `first2_` ilk iki görünür kareyi, `frame1_` ve `frame2_` her birini, `all_` ilk altı görünür kareyi kapsar. Görünürlük yaşı her yüzey noktası için ayrı başlar. `trail` artığın duvardan eski nesnenin rengine doğru bileşeni, `reverse` ters yöndeki bileşenin büyüklüğüdür. İkisi de küçüldüğünde daha iyidir. Bunlar bütün oyun için ghosting yüzdesi değildir.
- `first2_higher/lower` şeritsiz ikize mutlak RGB uzaklığı artan ve azalan piksel-kareleri sayar. `frame1_changes` ve `frame2_changes` değişimin uygulandığı 279 satırın tamamına bakar. Hata ölçümü üst ve alt sınırdan beşer satır çıkararak 269 satır kullanır.
- `halo` değeri, şeritsiz ikizin 3 × 3 parlaklık aralığının bir koddan fazla dışına çıkan merkezleri sayar. `new_halo` daha önce eşiği aşmayan merkezlerin sayısıdır. Toplam azalırken yeni bir yerde hata oluşabilir. Yüzeylere ayrı bakarken malzeme sınırını geçen 3 × 3 pencereler çıkarılır.
- `rms_1_2` ve `rms_2_3` şeritsiz ikiz çıkarıldıktan sonraki kareler arası değişimin kareli ortalamasının köküdür. `all_new_colour`, V3'te renk farkı sabitken bir kodu aşan yeni R−G veya B−G sıçramalarını sayar. Bu sayının sıfır olması tüm renklerin korunduğu anlamına gelmez.
- `texture_` aynı anda açılmış komşuları, `boundaries_` farklı yaşlardaki komşuları karşılaştırır. `added_lost` yeni kayıp, `added_reversed` yeni yön değişimi, `added_weaker` yeni zayıflama ve `added_new` şeritsiz ikizde bulunmayan yeni kenar sayısıdır. Bir çift birden fazla ölçüte girebilir. RGB ile renk farkı için ayrı sayılır.
- `output_sha256` onarımdan sonra sekiz RGB8 karenin özetidir. [İlk](evidence/warm-1.json) ve [ikinci](evidence/cool-2.json) kayıtlar RGBA8 ve derinlik girdisi özetlerini, günlük kimliklerini, yürütme sayılarını ve tam analiz JSON özetlerini içerir. İki tekrardan tek bir puan çıkar. Ayrı bir sahne olarak sayılmazlar.

## Hedef model ve derinliksiz çalışma

Asıl hedef **CC_SILVER_AARDWOLD_OPTIMIZED, Quality, Sade 2.00**. Burada `silver` olarak etiketlenmiş her ölçüm standart `CC_SILVER_AARDWOLD` sonucudur. Small yalnız karşılaştırma içindir. Bu ölçümler Optimized için kabul kanıtı sayılmaz.

[Deney çalıştırıcısı](../../real/trained.cpp) standart Silver ve Small kullanır, `rt.optimized()` doğru ise çalışmayı durdurur. [Ürün kodunda](../../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) Silver Optimized için 3 numaralı seçim, RDNA4 mimarisi, ACO işlem yolu, özel shader dosyaları ve üretilmiş `r4-silver.nrb` paketi aranır. İstek karşılanmadığında standart Silver'a geçilebilir. Bu nedenle gelecekteki donanım ölçümünde yalnızca menü seçimi yetmez. Gerçekleşen ağ adı, `optimized()` durumu, etkin katman profili, geri dönüş olup olmadığı ve V3 shader kimlikleri kayıtla birlikte doğrulanmalıdır. Standart Silver kaydına farklı bir etiket verilmemelidir.

[Hareket deneyi](motion_only.py) yüzeyin açılmasını, durağan bir pikselin değişmesi ve doğru izlenmiş hareketli bir pikselin aynı eski adrese gitmesiyle belirler. Birden fazla hareketli tanık varsa ilk kareye izin vermez. İkinci kare için yakınında hâlâ izlenebilir hareket bulunmalıdır. Sıfır, geçersiz veya kayıp hareket alanında onarım durur. Doku karşılaştırmasında derinlikten yararlanmaz. Kamera hareketi olan sahneler için güvenilirlik gösterilmedi.

İlk ve ikinci sahneyi ayrı dizinlerde oluşturduktan sonra ek deneyler aşağıdaki komutlarla tekrar edilebilir. FIRST ve SECOND değişkenleri kendi small, silver dizinleri ile JSON ölçümlerini içeren laboratuvarları gösterir.

```bash
python3 -B "$d/alternatives.py" "$SECOND" "$SECOND/alternatives.csv"
python3 -B "$d/motion_check.py" "$FIRST" "$SECOND" "$SECOND/motion.csv"
```

[Alternatifler](evidence/alternatives.csv) ikinci sahnenin esas testinden sonra, ilk sahnedeki beş ayrı kural değiştirilmeden çıkarılmıştır. [Derinliksiz sonuçlar](evidence/motion.csv) yalnız ağın derinlik bağlamadığı kayıtlardan gelir. İkinci sahnedeki 3.00 bu şartı sağlamadığından buraya katılmaz. `motion_gap_noz` kaydedilmiş V3 çıktısını sabit tutup yalnız onarımın hareket verisini 3 ve 4 numaralı karelerde sıfırlar. V3 ağının bu kesintideki kendi tepkisini ölçmez.

[Ek kanal denetimleri](evidence/channels.csv) yalnız standart Silver 2.00'da, iki ana deneyden sonra yapıldı. Yeniden üretim için `python3 -B "$d/channel_check.py" "$FIRST" "$SECOND" "$SECOND/channels.csv"` kullanılabilir. Her sahnede aynı temel hareket yöntemi ve üzerine eklenen dört koruma raporlanır.

[Ek sıralı Silver kontrolü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52140636544) uzun süren ikinci koşu sırasında başlatıldı. Ana sonucun dayandığı iki bağımsız tekrar ilk iki koşuda eksiksiz alındı. Ek kontrol ana puanlara katılmadı. Dalın son Actions tanımı yalnız ikinci sahnenin standart Silver kontrolünü çalıştırır. İki sahne ve iki model için yukarıdaki yerel komutlar geçerlidir.
