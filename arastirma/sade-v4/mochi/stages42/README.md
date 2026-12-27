# İz hangi aşamada beliriyor?

Sekiz karelik hareketli şerit ve şeritsiz karşılığı aynı ağırlıklarla çalışır. Görüntü girişini, ağ geçmişini, gerçek ağ yanıtını ve görüntüye yazılan sonucu ayrı tutuyoruz. **Yalnızca gözlem ve müdahale amacıyla** ek kopyalar kullandık. Bu kod oyuna bağlanmaz. Ürün dosyalarını, çağrı sırasını, güç ayarlarını veya sürücüyü değiştirmez.

## Ne ölçüyoruz?

[Ayrı C++ çalıştırıcı](build_trace.py) önceki [toplu deney kodu](../batch/README.md) ile aynı sabit nesneleri bağlar. [Kayıt işlemleri](taps.inc) ağdan önce ve sonra aynı komut tamponunda yer alır. Sekiz karede dokuz çağrının her birinden üç RGBA16F düzlemi alınır. İlk kare sıfırlamayla iki çağrı yapar, ikisinde de geçmiş yoktur. Sonraki karelerde 1, 0, 1, 0, 1, 0, 1 yuvası ve her karede tek geçmiş tüketimi zorunludur.

1. **Girdi P** ağın o çağrıda aldığı görüntüdür. Çift karede birinci, tek karede ikinci geçişe aittir. Her normal karede iki değerlendirme yapılmaz.
2. **Geçmiş H** [Sade adım 0'ın](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp) hazırladığı, [çekirdeğin](../../../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) zamansal kaynak olarak okuduğu önceki kare koordinatlarındaki görüntüdür. Sıfırlamada izi sıfır kaydederiz. Bu kayıt hareketle örneklemeden önceki görüntüdür. Geçmiş görüntüsünde önceki nesnenin bulunması tek başına hata kanıtı vermez.
3. **Yanıt N** eğitilmiş ağın o çağrıdan sonra bıraktığı görüntüdür. N−P geçişin katkısıdır. Ayrı bir toplam olarak izlenir.
4. **Görüntü Y** gösterimin kaydettiği son RGBA8 görüntüdür. P, H ve N renkleri 255 ile çarpılır. Düzlemler farklı işleme aşamalarındadır ve aralarındaki farklar birbirine eklenemez. Aynı aşama şeritsiz karşılığı ile kıyaslanır.

## Deney

İlk iki blok temiz ikiz ve özgün olaydır. Her ikisinin son RGBA baytları ve sayaçları [bağımsız koşulara](../evidence/real) uymalıdır. Sonraki dört blokta yalnız fiziksel kare 3'te, şeridin açtığı 8 × 279 piksellik alana müdahale edilir. Bu koordinatlar tanı için kullanılır. Hiçbir aday yönteme testin geometrisi verilmez.

| Blok | Değiştirilen kayıt | Ölçümün sınırı |
|---|---|---|
| history | H | Geçmiş koordinatı başka güncel nesnelere de örnek olabilir |
| input | P | Geçiş girdisi ile N−P hesabı birlikte etkilenebilir |
| both | H ve P | Ağın çevredeki nesneyi görmeye devam ettiği unutulmamalı |
| answer | N | Son hesap hâlâ giriş, çevre ve taşınmış katkıları kullanabilir |

[Doğrulayıcı](observe.py) kaynak ve shader özetlerini, model ve sürücüyü, 32 şeritli çalıştırmayı, eşzamanlama doğrulamasını, geçiş öncesi kare eşliğini ve müdahale alanının baytlarını denetler. [Analiz](score.py) iki bağımsız işlem ve her iki kontrolü gerektirir. 3. karedeki müdahale 4. kare ve sonrasını etkileyebileceği için bunlar yeni bağımsız müdahaleler gibi sayılmaz. İz yönü [şerit tanımındaki](../STRIPE.md) gibidir. Ölçüm bölgesi her karede yeni açılan 8 × 269 merkezdir. Müdahaleyle aynı geçmiş adresini kullanan ön nesne ve diğer alanlardaki değişim ayrıca sayılır.

## Yeniden üretim

[Özel ortam](../README.md) ve toplu deney derlemesi hazırken, mochi dizininde aşağıdaki komutlar kullanılır. Var olan deneyleri denetlemek için başlatıcıdan `--execute` kaldırılır. Derleme yeni özel klasör ister.

```bash
# python3 -B stages42/build_trace.py "$lab"
(cd stages42 && python3 -B -m unittest test_trace)
for model in small silver
do
  for suffix in a b
  do
    python3 -B stages42/observe.py "$lab" "$model" v3 3 "trace42_${model}3${suffix}" --execute
  done
  python3 -B stages42/score.py "$lab" "$model" v3 3 "trace42_${model}3a" "trace42_${model}3b"
done
```

İlk derlemede C++ dosya akışı için eksik başlık eklendi. Tekrar derlemede `std::fclose` şablon özniteliği uyarısı kaldı. [İkili kayıt](build.json) nihai derlemeye aittir. Bu müdahaleler temiz oyun karesine erişen tanı kontrolleridir. V4 olarak sunulamaz, FPS çıkarmak için kullanılamaz.
