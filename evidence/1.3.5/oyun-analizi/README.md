# Kane & Lynch: Dead Men · Lemmylevni 1.3.5

**D3D9 · NR ve XeFG 2× açık · Flip queue kapalı**

Kesintiler yaklaşık iki saniyede bir tekrarlanıyor. Kaydedilen 63 olay aralığının 57’si 1,9–2,1 saniye. Ortanca aralık 2,009 saniye. Başlangıçtaki model hazırlığı bittikten sonra da bu örüntü görülüyor.

## Olaylar ve sayaçlar

| Ölçüm | Sonuç | Sınır |
|---|---|---|
| Ayrıntılı `pacing_hitch` satırları | 64 olay, 29’u en az 100 ms | Son `pacing_stats` kaydı 9.000 iş grubunda 67 olay saydı. İki sayaç ayrı tutuldu. |
| En kısa, ortanca ve en uzun olay | 30,637 / 52,836 / 153,966 ms | Köprü tarafındaki iş grupları arasındaki süre. Tüm karelerin dağılımı veya ekran süresi ölçülmedi. |
| İki uzun boşluk | 7,621 ve 6,956 saniye | Yükleme, duraklama ve odak değişimi ayırt edilemiyor. |
| NR açılışı | 14,5 saniyede 1.015 çağrı atlandı | Hazırlıktan sonra atlama sayısı artmadı. |
| NR son sayacı | 9.607 çağrı, 8.592 gerçek geçiş, 1.015 atlama | `off=0`, `zeroPass=0`. Tekrarlanan model kurulumu görünmüyor. |
| NR işlemci süresi | Açılış sonrasındaki örneklerin ortancası 0,432 ms, en yüksek pencere değeri 12,154 ms | GPU işi ve çağrı dışındaki sunum süresi kapsam dışında. |
| D3D9 aktarımı | 600 karelik gruplarda ortalama 0,436–0,731 ms | Bir grupta 29,469 ms tepe görüldü. |
| Sahne derinliği | İki ayrı 3.600 karelik kontrolde sıfır yeni derinlik | INTZ seçilmiş ancak paylaşılabilir görüntü hedefi oluşturulamamış. Oturum sentetik derinlik kullanıyor. |

OptiScaler günlüğünde hata düzeyinde kayıt yok. Son köprü satırı iletişim kanalının kapandığını bildiriyor. Bu kayıt, kapanışın nedenini açıklamıyor.

## Bekleme nerede oluşuyor?

`post-to-Ack` süresi, karenin gönderilmesinden oyunun yanıtı topladığı ana kadar geçiyor. Arada oyun yeni kare hazırlayabiliyor. Bir örnekte yanıtın en yüksek yaşı 116,394 ms iken `Collect` içinde en uzun gerçek bekleme 17,817 ms. Ölçümler, beklemenin tamamını iletişim kanalına veya NR işlemci süresine bağlamayı desteklemiyor.

İki saniyelik aralıklarla çalışan NR istatistik yazımı, RTSS modül kontrolü ve dinamik MFG yenileme sorgusu kaynakta bulunuyor. Oturumda dinamik MFG’nin etkin olduğu doğrulanmadı. RTXMFG işçisi de açılmış. Hangi çağrının beklediğini gösterecek bir iş parçacığı kaydı yok.

## Açık hipotez

Oyunun ana iş parçacığında DirectInput aygıtlarını tekrar tekrar taraması olası nedenlerden biri. [İncelenen dinput8wrapper kaynağı](https://github.com/geeky/dinput8wrapper/tree/4d810626d083c0d9039accdf27558cf578234108) bu oyunda klavye ve fare için farklı bir aygıt listeleme yolu sunuyor. Oturumda `EnumDevices()` süresi ölçülmedi. Bu nedenle asıl neden ve 1.3.6’daki isteğe bağlı giriş düzeltmesinin etkisi açık kalıyor.

Karşılaştırma için önerilen dört koşul, aynı sahnede NR ve FG’nin ayrı ayrı açık ve kapalı olduğu tüm birleşimlerdi. Model hazır olduktan sonra koşul başına en az 90 saniyelik karşılaştırma bu incelemede yapılmadı.

*Kaynak · Kane-1.3.5-Inceleme.md, Kasım 2026. Yerel zaman bilgileri çıkarılmış oyun analizi.*
