# Son iki geçişi ortaklaştırma

Amaç, 25. seride aynı pikselin iki kez üretilen gösterim çiftini tek kez hesaplamak. Bu bir kaynak dönüşümü. Ağ, ayar, arabellek, saklama ve son gösterim kuralları sabit.

## Neden aynı çıktı bekleniyor?

1. `g_line` sıfırlamasından sonra eski aktarım koşulu ve dört renk eşitliği aynen sınanır. `in_group()` zaten iki geçişi gerektirir. Seçim doğruysa güç farkı 1 ve `g_new>0` olduğundan hem duvar hem kuvvet yolu açıktır. Grup dışında komşu adresleri okunmaz.
2. Aktarımda eski duvar ve Variance yalnız yerel sonuç üretirdi. Aktarım iki sonucu da önceki değerleri kullanmadan yeniden yazardı. Bu durumda duvar ve Variance atlanır. Diğer piksellerde özgün yol korunur. `more` yalnız duvara bağlıdır ve sonradan okunmaz.
3. Her dalda önce özgün birinci katkı seçilir. `post(0,...)` ve kırpma biter, ardından aktarımın ikinci katkısı bu **kırpılmış** renkle hesaplanır. Ardından `post(1,...)` ve ikinci kırpma uygulanır. Relay'in ayrı komşu tonu ile Shear, Gain ve Ridge'in iki noktadaki eğim hesabı korunur. Stil, yoğunluk ve bayraklar için özgün `post` kullanılır.

## Kullanım

`postmerge25.merge(src)` iki ayrı çağrı yeri bırakır. `merge(src, compact=True)` aynı sırayı iki yinelemeli döngüde tek çağrı yeriyle yazar. Her iki biçim de görüntü çiftine iki kez `post` uygular. Girdi, include açılmadan önceki tam `v.comp` metnidir. Variance tabanı ile dokuz tanınan aktarım ifadesinin SHA-256 değerleri ayrı sınanır. Tanınmayan veya zaten dönüştürülmüş girdi reddedilir.

Reach gibi yeni bir adresleme deneyinde önce `src = postmerge25.merge(relay25.laws(plum)['relay'])` uygulanır. Sonrasında yalnız `for(int kL=1;kL<=8;++kL)` döngüsü tekil eşleşmeyle değiştirilir. `locT` ve `posT` o kapsamda hazırdır. Yeni döngünün sınırları ve sonuçları ayrıca doğrulanmalıdır.

## Statik denetim

`taskset -c 1 python3 -B -m unittest test_postmerge25` dokuz ifadeyi, koşul ayrımını, geçiş sırasını ve yabancı kaynak reddini sınar. Yerelde iki biçim ve iki stil derleme seçeneğiyle 36 tam modül glslang ve spirv-val denetimini geçti. Aşağıdakiler ana stil seçeneğinde shaderc düzey 2, Vulkan 1.3 ve SPIR-V 1.6 ile modül başına matematik ve toplam komut sayılarıdır.

| Kaynak | Özgün | Ortak iki çağrı | Döngü |
|---|---:|---:|---:|
| Bridge | 11.943 / 44.004 | 11.217 / 42.383 | 10.855 / 41.598 |
| Relay | 12.328 / 45.260 | 11.602 / 43.639 | 11.240 / 42.854 |
| Shear | 12.744 / 45.949 | 11.292 / 42.725 | 10.930 / 41.940 |

Bu tabloda görüntü okuma, yazma ve bariyer sayıları 674, 131 ve 15 kaldı. Döngü derlenmiş gövdeyi küçültse de iki geçişi çalıştırır. Kaynak düzeyindeki işlem sırası cihazdaki kayan nokta derlemesini garanti etmez. Ağ çalıştırılmadı. Piksel eşliği ile süre ayrı deney gerektirir.
