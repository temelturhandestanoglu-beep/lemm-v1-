# Daniel NR hazırlığında gönderilmeyen host kaydı

Tarih: 25 Kasım 2026. Kapsam: Black Flag Resynced kayıtlarının ardından bulunan
Daniel NR hazırlık sözleşmesi hatası. Bu kayıt, fiziksel GPU veya oyun testi değildir.

## Kanıtlanan hata

Önceki `DanielNrBackend::Prepare`, motor geçişini kabul etmeden önce kendi DIRECT
komut listesinde gerçek `RecordOwned` çağrısı yapıyordu. Public kaynak değişimi
görülürse hazırlığı başarılı sayıyor; listeyi her sonuçta kapatıp
`DiscardRecorded` ile GPU'ya göndermeden bırakıyordu. Kaynak görüntü de bu noktada
henüz gönderilmemiş oyun komutlarına bağlı olabilir. Bu listeyi hazırlık içinden
doğrudan çalıştırmak güvenli bir düzeltme değildir.

Sabitlenmiş `neuralhub_host.dll` içindeki NR kayıt yolu yalnız bir yetenek
sorgusu değildir. D3D12 compute dalı process düzeyinde ilerleme seri numarası
artırır ve sonuna GPU tamamlanma işareti kaydeder. Bu yan etkiler taşıyıcının
public context'inden daha geniş ömre sahiptir. Public taşıyıcı API'si, atılan
vendor kaydının bu durumunu geri alma sözleşmesi sunmaz. Tam native destroy
çağrı ağının bütün dalları incelenmiş veya geri alma imkânsızlığı kanıtlanmış
değildir; düzeltme böyle bir varsayıma dayanmaz.

### Exact host kimliği ve statik yol

Host boyutu **15.724.544 bayt**, SHA-256
`2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`.
İmaj tabanı `0x180000000`. Aşağıdaki adresler RVA'dır.

| Sınır | Statik gözlem |
| --- | --- |
| NR kayıt `0xd810`, çağrı `0xd944` | `0x1d40e0` ile dış komut kaydı başlar. |
| `0x1d4324`–`0x1d432e` | D3D12 dalında global `0xf0bd78` sayacı atomik artırılır; yeni seri `0xf0bd7c` içinde tutulur. |
| NR kayıt sonu `0xee50` | `0x1d43a0` dış kayıt sonlandırıcısı çağrılır. |
| `0x1d481c`, `0x1d4885` | `ID3D12GraphicsCommandList2` sorgulanır; vtable slot 66 / `0x210`, `WriteBufferImmediate` çağrısıdır. Kip 2, `MARKER_OUT` değeridir. |
| `0x1e6f00` | Tamamlanma, 1024 slotlu ring içinde sıradaki seri işaretlerini okuyarak ilerler. Henüz yazılmamış bir ara işaret, sonraki işaretler yazılmış olsa da ilerlemeyi engelleyebilir. |
| `0x1d4c00` | Dış kayıt kapsamı dışında bu tamamlanma getter'ını `GetTickCount64` ve `Sleep(0)` ile süre sınırlı bekleyen yol vardır. |
| Create wrapper `0x12450`, context kaydı `0x11190` | İncelenen context oluşturma yolunda dış GPU kaydı/marker çağrısı bulunmadı. Bu yolun tümüyle yan etkisiz olduğu iddia edilmez. |

`host-static-identity.json`, bağımsız incelemenin exact `.pdata` fonksiyon
sınırlarını, bayt hashlerini, IID ve vtable eşleşmesini içerir. Marker/ring
ayrıntısı hostun `0xf16304` bit 0'ının kapalı olduğu D3D12 compute dalı için
doğrulandı. Kullanıcının oturumundaki bu iç seçim eski logda gözlenmedi.

Eksik seri için **sonsuz bekleme** iddiası yoktur. Getter, issued ile beklenen
seri arasındaki uzaklık 511'i aştığında veya slot daha yeni bir değerle
üstüne yazıldığında ilerleyebilir. Statik bekleme yolu, Black Flag'in bu yolu
çalıştırdığını veya logdaki yaklaşık 0,64 saniyelik boşlukların ondan
kaynaklandığını kanıtlamaz.

## Uygulanan değişiklik

`Prepare` artık aynı aygıt, boyut, doku biçimi, carrier hook kapsamı, public
context kimliği ve gerekli çıktı/staging/converter kaynaklarını doğrular.
`Bind`, vendor dispatch veya `RecordOwned` çağırmaz; geçici GPU komut listesi
oluşturmaz. Durumu **“taşıyıcı hazır, gerçek kayıt bekleniyor”** olarak bildirir.

Buradaki `Preparation::Ready`, model çalışması veya public çıktı onayı
değildir. Kullanıcının motor seçimi, taşıyıcı ve kaynaklar hazır olduğunda
Daniel'e aktarılabilir. Bundan sonra gerçek between-submit yolundaki kayıt
kanıtları alınır. Geçerli public kaynak değişimi görülmedikçe kaynak görüntü
korunur; böyle bir kare Daniel çıktısı olarak raporlanmaz. Yetenek/kaynak
hazırlığı başarısızsa önceki motor korunur. Bu, önceki “gönderilmeyen listeden
public çıktı onayı al, sonra motoru değiştir” yaklaşımının bilinçli olarak
kaldırılmasıdır; aynı yaklaşıma sahte bir başarı eklenmemiştir.

Gerçek `RecordOwned`, `Submitted` ve `DiscardRecorded` gövdeleri değiştirilmedi.
Host caller, cookie/context/list/queue kimliği, boyut, public API sonucu,
kopya kaydı ve fence/submission denetimleri aynı kaldı. Geçerli taşıyıcı
kopyası olup henüz kaynak değişimi olmayan gerçek kare, mevcut
`RunDanielOwned` yolunda producer listesiyle gönderilir; görüntüye NR
uygulanmış sayılmaz. Böylece hazırlık için atılan bir kayıt üretilmez.

Pahalı context/kaynak/shader hazırlığı başarısız olursa başarısız çağrı
tamamlandıktan sonra **500 ms** tekrar beklemesi başlar. Bekleme backend
başınadır; kaynak nesnesi, boyut, biçim veya depth anahtarının değişmesi onu
sıfırlamaz. Yeni geçerli anahtar kalan süre kadar ertelenir. Başarılı cache
hazırlığında gecikme yoktur. Busy, eksik hook ve geçersiz doku gibi hızlı
retler bu kaynak hazırlığı beklemesini başlatmaz.

## Regresyon kanıtı

Mevcut `tests/test_nr_prepare2381.py` gerçek üretim `Prepare` ve
`DiscardRecorded` gövdelerini, ayrıca gerçek renk/doku/staging yardımcılarını
derleyip çalıştırır. Windows aygıtı ve vendor API sınırları double'dır.
`HostProgress` double'ı, yukarıdaki exact hostun seri/ring davranışını modeller;
vendor DLL veya GPU çalıştırdığı iddia edilmez.

- `prepare-red.json`: eski üretim gövdesiyle `daniel-ready` gönderilmeyen
  vendor kaydı yan etkisini; `daniel-progress-after-prepare` ise atılan
  hazırlık işaretinin sonraki gönderilmiş kayıt tamamlanmasını engellemesini
  başarısız test olarak gösterdi. Diğer yeni guard/resource vakaları yeni
  hazırlık sözleşmesini denetler; her birini ayrı eski ürün hatası saymayın.
- `retry-red.json`: ilk dar düzeltmede context, Fit, converter ve değişen
  layout başarısızlıklarının kare başına tekrar denemesi dört vaka ile
  yeniden üretildi.
- `prepare-independent-final.json`: son kaynak üzerinde bağımsız
  **34/34 ASan + UBSan** geçişi. Başarısız pahalı hazırlık 200 kez
  sorulduğunda tek deneme yapılır; bekleme sona erince toparlanır.
- `live-adapter-green.json`: Config/Selector/Present owner akışlarının
  **8/8** geçişi; yetenek hazırlığı başarısızlığı, drain, iptal ve source
  retirement senaryoları dahil.
- `record-gate-identity.json`: gerçek `RecordOwned` ve `Submitted` gövde
  hashleri eski ve yeni hazırlık testleri arasında eşit.

WARP fixture'a iki hazırlık çağrısından sonra dispatch sayısı ve çıktı receipt'i
sıfır kontrolü eklendi. Bu oturumda Windows/WARP çalıştırılmadı; eklenen kontrolün
çalıştığı iddia edilmez. Önceki WARP fixture da gerçek vendor hostu yüklemiyordu;
eski yeşil sonucu global host ilerlemesinin discard ile geri alındığını
göstermiyordu.

Yeniden çalıştırma:

```sh
python tests/test_nr_prepare2381.py --out /tmp/daniel-nr-prepare
python tests/test_nr_live_adapter2381.py --out /tmp/daniel-nr-live-owner
```

## Black Flag loguyla ilişkinin sınırı

Girdi hashleri `../2026-11-25-blackflag-logs/inputs-sha256.json` içindedir.
Yeni oturumun `phase=submit reason=record_failed` olayları, gerçek Daniel
`RunDanielOwned → RecordOwned → MustDiscard` dalına özgüdür. Eski log,
hangi public çağrı veya kayıt doğrulamasının reddettiğini adlandırmaz.
Host bootstrap ve dosya doğrulaması, Daniel NR çıktısının çalıştığını
kanıtlamaz. Mochizuki'nin gözlenmiş tamamlanması başka sağlayıcıya ait
kanıttır.

Bu değişiklik, kaynakta bulunan hazırlık yaşam döngüsü kusurunu giderir.
Kullanıcının bütün donmalarının aynı nedenle oluştuğunu, Daniel NR'nin
fiziksel oyunda başarıyla çalıştığını veya FPS kazancı elde edildiğini
göstermez. Model, çözünürlük, kalite ve seçili geçiş sayısı değiştirilmedi.
