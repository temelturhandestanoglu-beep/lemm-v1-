# Geçmişi örnekledikten sonra aynı adresi paylaşan yüzeyleri ayırma

**Araştırma amacı.** Örneğin duvarın yeni açılan pikseli ile yana giden kişinin bir pikseli aynı eski yüzeyi okuyabilir. Eski renk kişinin üzerinde doğru, duvar üzerinde yanlış olabilir. [Deney kuralı](recipient.glsl) aynı geçmiş görüntüsünü değiştirmeden, her alıcı piksel için ayrı karar verir. Tek ana varyant vardır. Burada doğrulananlar kaynak, derleme ve yapay CPU örnekleridir. Gerçek ağ veya Vulkan çalıştırılmadı.

## Gerçek yol

- [Mochizuki kurulum reçetesi](../../../../tools/build-mochizuki-runtime.cmd#L87) RDNA2 için [Linux GLSL kaynaklarına](../../../../third_party/mochizuki/linux/shaders/rdna2/fswin_t.comp) Windows ağ üreticisini, `--tree linux --no-quad` seçeneklerini ve döngü açma betiğini uygular. Kaynak [MIT lisanslıdır](../../../../third_party/mochizuki/LICENSE-rdna3). [Ana lisans](../../../../third_party/mochizuki/LICENSE) ile birlikte korunur.
- Şerit laboratuvarında Small ve Silver için etkin temporal klasör `dlssnr-amd/shaders-rdna2/temporal`. İki ayrı `runtime` dizininde görüntü taşıma ve dönüşüm yordamları var. Beş örnekli Catmull–Rom çözümü [temporal_history.glsl](../../../../third_party/mochizuki/linux/shaders/rdna2/include/temporal_history.glsl#L18) içinde. İlk okuma [image_input.glsl](../../../../third_party/mochizuki/linux/shaders/rdna2/include/image_input.glsl#L139) üzerinden 7…9 numaralı girişlere, diğeri [fswin_imgout.glsl](../../../../third_party/mochizuki/linux/shaders/rdna2/include/fswin_imgout.glsl#L75) üzerinden ağın kendi geçmiş karışımına gider. İlk okuma varsa derinliğe göre bir komşu hareket vektörü seçebilir. İkincisi pikselin kendi vektörünü kullanır. Rehberin RenoDX sahnesine bağlanması, ağın da ayrı bir derinlik gördüğünü kanıtlamaz.
- [Ağ oluşturulurken](../../../../third_party/mochizuki/windows/src/core/nr_graph.cpp#L5801) `nh` uygunluğu ağırlık denetiminden çıkar. [Çalışma zamanı](../../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp#L3315) buna göre iki pre dosyasından birini seçer. Hangisinin açıldığını Small veya Silver adından kestirmiyoruz. Laboratuvar için `max_passes=1`, `history_f16=true`, standart stil 0 ve `NR_HPASS`, `NR_HIST16`, `NR_EXP_NOHI` ortam değişkenleri kapalıdır. Buradaki tek geçiş sınırı, sahnenin iki yuvasından bir ağ çağrısına uygulanan iç sınırdır. Ağın seçilen post yolu `temporal_post_fp32h16.spv` olur.
- [İlk ve son çekirdek seçimi](../../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp#L4647) temporal kipte yapılır. Derecelendirmeli post da önceden yüklenebilir. [Seçim anında](../../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp#L4675) stil bitlerinin dolu olması gerekir. Standart stil dışında, başka bir ağ veya hassasiyet yolunda bu deneyin iki ucu da etkin varsayılamaz.

## Tetikleme koşulu

Bütün koordinatlar çalışma ızgarasında piksel birimindedir. X güncel kaynak rengi, H özgün beş örnekten sonra elde edilen geçmiş, p piksel merkezi, v bu okumanın geriye hareketi, q = p + v. Uzaklık, RGB veya XY bileşenleri arasındaki en büyük mutlak farktır.

1. Özgün geçmiş kapısı açık olmalı. Kaynak boyutu ile geçmiş boyutu aynı, q görüntü sınırlarında olmalı. D = ‖H−X‖∞ için D > 4/2048 gerekir. 1/2048, 1’in hemen altında FP16 adımıdır.
2. Önce bir piksel, sonra bir sekiz piksellik özellik hücresi uzaklığındaki sağ, sol, alt ve üst komşular yoklanır. Komşunun u hareketiyle d = roundEven(v−u) ve olası diğer alıcı c = p+d hesaplanır. d sıfırsa, c dışarıdaysa veya c kendi hareketiyle q'ya her iki eksende yarım pikselden yakın gelmiyorsa bu öneri atlanır. Uygunluk tam yüzey kimliği sağlamaz.
3. Ters tarafta a = p−d ve b = p−2d tanıkları alınır. İki tanık ve geçmişteki karşılıkları içeride olmalı. Her ikisinin hareketi v'ye her eksende yarım pikselden yakın olmalı. Her tanığın kendi beşli örneği ile kaynağının farkı Eᵢ = Hᵢ−Xᵢ bulunur.
4. R, 1/2048 ile ‖Xc−H‖, ‖Xa−X‖, ‖Xb−X‖, ‖Ea‖, ‖Eb‖ ve ‖Ea−Eb‖ değerlerinin maksimumudur. D > 4R ve Ea·Eb ≥ 0 istenir. Dört katsayısı, iki tarafın ikişer sapmasına izin veren ayrık destek koşuludur. Doğru sınıflamanın matematiksel garantisi değildir.
5. İlk uygun öneride X'e renkçe yakın tanığın **işaretli RGB artımı bir bütün olarak** taşınır. Eşitlikte a seçilir. X+Eᵢ bir kanalda bile [0,1] dışına düşerse öneri reddedilir. Uygun öneri yoksa H korunur. Taşınan vektör kırpılmaz veya ölçeklenmez. Eski görüntüye yerinde yazım, renk ortalaması, komşu çıktı filtresi ve güç değişimi yoktur.

Kural pre girişinin geçmiş rengine ve post karışımından hemen önceki geçmiş rengine ayrı uygulanır. Pre, stil ve yapıyı belirleyen giriş kanallarına dokunmaz. Post, ağırlığın sigmoid hesabını, ağ başına geçmiş katsayısını, kullanıcı gücünü ve son renk işleme kodunu aynen tutar. Girdinin değişmesi ağ yanıtını, öğrenilmiş ağırlık çıktısını ve daha sonraki geçmişi değiştirebilir. Bu nedenle aynı güç veya ayrıntının çıktıda korunduğu önceden iddia edilmez.

**Kapsam ve bedel.** Bozuk veya ekran dışına giden vektörler güvenilir bir aktarım kuramaz. Özgün H'nin kendisi tanımsızsa bu ek kural onu onarma iddiasında değildir. İnce bir hareket yüzeyi sekiz yoklama noktasına denk gelmeyebilir. Hatalı ama birbiriyle uyumlu vektörler, ışık değişimi ve tekrarlanan yüzey renkleri yanlış tanığa yol açabilir. İki tanığın çizgi üzerinde olması ve ilk geçerli yönün seçilmesi yön yanlılığı oluşturabilir. Bir tetik için ek depolama veya ağ çağrısı yoktur. Hemen çıkışta ek doku okuması sıfır, eşit vektörlü iç bölgede en çok 8 hareket okumasıdır. Her önerinin tüm kontrollerine erişilirse 4 hareket, 3 güncel renk ve 10 geçmiş okuması eklenebilir. Kaynak düzeyindeki üst sınır geçiş başına 8 × 17 = 136 ek okuma, pre ve post birlikte 272. Bu sayılar zaman ölçüsü değildir. Dallanma ve yazmaç basıncı da artabilir.

## Kimlik ve kullanım

[Üretici](build_tap.py) önce yalnız kaynaklardan üç özgün dosyayı yeniden üretir. [Derleme kaydı](build.json) altındaki `stock` ve `posttap` tam SHA-256 değerleridir. Her özgün dosya iki modelin dağıtımındaki karşılığıyla tüm baytlar üzerinden karşılaştırılır. Ardından yalnız geçici kaynak kopyasının üç GLSL başlığı değiştirilir ve deney ikilileri üretilir. Altı sonuç da spirv-val ile doğrulanır. İkili çözümleme yoktur. Ağırlıklar, orijinal shaderlar ve V3 değiştirilmez.

[Özel kök denetimi](overlay.py) önce özgün `assets.check_tree(stock, model, runtime=True)` denetimini uygular. Geçici ikizde bu denetimin sabit ortak özeti değişeceğinden doğrulanmış özgün envantere göre farkı tam olarak üç ad ve üç yeni SHA ile sınırlar. Silinmiş, eklenmiş veya bağlı dosyaları reddeder. Tek istisna eski denetimin izin verdiği 32 baytlık boş RDNA2 önbellek başlığıdır. Model yükleme boyunca başka okuyucusu olmayan ayrı kökte inotify, açılan model dosyasının ve temporal ikililerin adlarını kaydeder. Dosya açılışı, piksel tetikleme veya shader çağrı sayımı değildir. Kaynak ve standart stil sözleşmesi ayrıca korunmalıdır.

Aşağıdaki bağlayıcı kullanımında `root` yeni ve mutlak bir `/workspace/scratch/mochi40/posttap42/<deneme>/assets` yoludur. `model` small veya silver, `method` chime, aralik veya spar, `power` sırasıyla 1, 2 veya 3'tür. Dış yöntemin iki SPIR-V kimliği, gücü, konumu ve sahnesi ana çalıştırıcı tarafından ayrıca doğrulanır. V3 özgün model kökünde ayrı karşılaştırma koludur. Yeni kökte kullanılamaz.

```python
import overlay as pt
pt.check_job(method, power)
proof = pt.prepare(root, model)
with pt.watch(root) as seen:
    # Yalnız gerçek çalıştırıcının alt süreci burada açılır ve tamamlanır.
    pass
# Gerçek ölçümden sonra uygulanacak kontroller
trace = pt.selection(seen, env, model)
assert pt.verify(root, model) == proof
```

Bu şablon tek başına çalıştırıcı değildir. `pass` ile bırakılırsa seçim doğrulaması boş kaydı reddeder. Alt süreç çalışırken SHA hesapları veya ikinci bir süreç aynı dizini okumamalıdır. Girdi çıkış eşliği için ilk kare, iki tekrar, ağ geçmişi, aynı yöntemle özgün shader karşılığı, kaynak etkisi ve şeritsiz eş ayrıca denetlenmelidir.

## Tekrar üretim

mochi/posttap42 dizininde çalışılır. Özel klasör kuruluysa yalnız CPU denetimi yeterlidir.

```sh
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/mochi40/posttap42
taskset -c 0 nice -n 16 python3 -B -m unittest -v test_posttap
```

Sıfırdan kurulumda önce [CI'daki](../../../../.github/workflows/lemmylevni-2.yml#L110) glslang sürümü özel dizine açılır. Derleyici ve arşiv ayrı SHA ile kilitlidir. Aşağıdaki adımlar boş kurulum içindir.

```sh
mkdir -p "$TMPDIR"
(
  cd "$TMPDIR"
  curl -fsSL https://github.com/KhronosGroup/glslang/releases/download/16.5.0/glslang-16.5.0-linux-x86_64-release.tar.gz -o glslang219.tar.gz
  echo "b9b1f96acb898a62251b171f7695efcecfc206a530299054071919b06820f657  glslang219.tar.gz" | sha256sum -c - && tar -xzf glslang219.tar.gz bin/glslang
)
taskset -c 0 nice -n 16 python3 -B build_tap.py
cmp build.json "$TMPDIR/build.json"
```

[CPU testleri](test_posttap.py) tam piksel örneğinde duran duvarın sekiz açılma adresinde renk artımının taşındığını, aynı eski noktayı kullanan hareketli yüzeyin değişmediğini, ters artım, yanlış hareket, ekran sınırı, doyma, geçersiz yol, değişik ikili ve belirsiz model seçiminin reddini denetler. Bunlar özel örneklerdir. Gerçek görüntüde alt piksel filtre uygulamasına, iyileşmeye veya süreye ilişkin sonuç yoktur.
