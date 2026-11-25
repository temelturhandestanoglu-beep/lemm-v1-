# Daniel NR hazırlığı — bağımsız kaynak ve ikili incelemesi

## Sonuç

İncelenen `Prepare` değişikliğinde açık kritik bulgu yok. Hazırlık artık ürün kodundan `RecordOwned`, Bind veya Dispatch çağırmıyor; komut listesi üretip kaydetmiyor ve atılan bir hazırlık kaydını başarı kanıtı saymıyor. Doğrulanan taşıyıcı bağlamı, renk/cihaz/boyut/format koşulları ve kaynak hazırlığı için Ready dönüyor. Durum metni gerçek kaydın beklendiğini söylüyor. Gerçek model çıktısı yalnız actual-frame makbuzunda kalıyor.

Bu incelemenin kaynak anlık görüntüsü `DanielNrBackend.cpp` SHA-256 `1a19aa24f01f4faf40101b8220396e32cb583869c168bbdefe2c6a4b6f7e4774`; temel Git kimliği `b3327ed3adf1a177d1e7f2fe4b363a048979b1f5`. Bu, sonraki tanı düzenlemelerini veya derlenmiş teslim paketini onaylayan bir makbuz değildir.

## Exact pre.1 host üzerinde doğrulanan ilişki

İncelenen dosya `recovery-assets/fixtures/neuralhub_host.dll`: 15.724.544 bayt; SHA-256 `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`. İşlev sınırları PE `.pdata` kayıtlarından alındı; ayrıntılı aralık/hash listesi `independent-static-binary.json` içindedir. DLL çalıştırılmadı.

| Kanıt | Doğrudan görülen davranış | Çıkarımın sınırı |
| --- | --- | --- |
| NR işlevi `0xd810`; çağrı `0xd944 → 0x1d40e0` | External recording başlıyor. D3D12 dalında `0x1d4324` atomic `xadd`, `f0bd78` seri sayacını artırıyor; yeni değer `f0bd7c` konumuna yazılıyor. | CPU sayacı GPU gönderiminden önce ilerliyor. Kullanıcı sürecinin bu dala girdiği logdan kanıtlanmadı. |
| `0xee50 → 0x1d43a0`; `0x1d481c`, `0x1d4885` | QI IID `38c3e585-ff17-412c-9150-4fc6f9d72a28`; vtable `+0x210` çağrısı seri değerini `serial & 0x3ff` slotuna kaydediyor. Yerel Agility SDK bu IID'yi `ID3D12GraphicsCommandList2`, slot 66'yı `WriteBufferImmediate`, mode 2'yi `MARKER_OUT` olarak tanımlıyor. | Bu çağrı komut listesine işaret kaydeder. Liste gönderilmediyse GPU'nun o işareti yazdığı söylenemez. |
| `0x1e6f00` | Tamamlanma değeri sıradaki seri slotlarından ilerler. Eksik önceki slot, daha sonraki slot yazılmış olsa da ilerlemeyi durdurabilir. | Yalnız `f16304` bit 1 clear dalının getter'ıdır. Uzaklık 511'i aşınca veya slot daha yeni seriyle üzerine yazılınca ilerleme mümkün; sonsuz kilit kanıtı değildir. |
| `0x1d4c00` | Aktif external-recording TLS yokken tamamlanma getter'ı, `GetTickCount64`, `Sleep(0)` ve timeout döngüsü vardır. Doğrudan `0x183439` çağrısı 5000 ms bütçe verir. | Bu tüketicinin Black Flag'de çalıştığı veya yaklaşık 640 ms log aralığını oluşturduğu kanıtlanmadı. |
| Eski ürün `Prepare` ve `DiscardRecorded` | Prepare gerçek `RecordOwned` çağırıp listeyi kapatıyor ve gönderilmeden atıyordu. Discard ürün taşıyıcı bağlamını yeniden oluşturmak üzere işaretliyor. | Public carrier destroy API'sinin vendor process progress/history için rollback sözleşmesi yok. Native destroy çağrı ağının tamamının hiçbir şeyi sıfırlamadığı iddia edilmiyor. |

Kaynak taşıyıcı `DanielNrFfxIdentity.cpp::ffxCreateContext/ffxDestroyContext` kendi Context kaydını, id ve COM referanslarını yönetir. Native create wrapper'ın da config/log/TLS/registration yan etkileri vardır; yeni Prepare genel olarak tamamen yan etkisiz diye tanımlanmamalıdır. Kaldırılan davranış, ürünün gönderilmeyecek bir liste üzerinde neural-frame kaydı yapmasıdır.

## Kaynak değişikliği ve güvenlik kapıları

- `Texture`, `ColourFormat`, `StagingFormat`, `Fit` ve gerekirse `ColorEncoding` hazırlığı, gerçek kayıt yoluyla aynı boyut/format sözleşmesini kullanıyor. NR çözünürlüğü, model, pass sayısı veya kalite ayarı değiştirilmiyor.
- Tamamlanmamış gerçek recording varsa Prepare Deferred dönüyor. API mutex'i beklemeden alınmaya çalışılıyor; makbuz veya GPU fence completion uydurulmuyor.
- Başarılı hazırlık anında Ready döner. Pahalı EnsureContext/Fit/converter hatasından sonra, başarısız işlem tamamlandığında backend başına 500 ms tekrar sınırı kuruluyor. Layout/depth/renk değişimi kalan beklemeyi aşmıyor. Ucuz geçersiz girdi/hook/busy korumaları bu süreyi başlatmıyor.
- `RecordOwned`, `Submitted` ve `DiscardRecorded` gövdeleri incelenen temel HEAD ile aynıdır; içerik hashleri JSON makbuzdadır. Host kaynak değişimi, caller, cookie, bağlam, boyut, copy, queue ve gerçek fence kanıtları bu hazırlık değişikliğinde gevşetilmedi.
- Ready burada carrier/resource hazırlığıdır. Eski owner capability hazırlığı başarısızsa korunur; başarılı carrier hazırlığının gerçekleşmiş model çıktısı anlamına geldiği söylenmez. Tam model-trial/old-engine-handover tasarımı bu değişikliğin kapsamında değildir.

## Bağımsız doğrulama

`tests/test_nr_prepare2381.py`: 34/34, ASan + UBSan, derleme ve çalıştırma exit 0. Gerçek üretim Prepare/Discard gövdeleri ile gerçek texture/format helper'ları çıkarılıp yürütüldü. Native progress davranışı açıkça bir protocol double olarak modellendi; DLL ve GPU yürütülmedi. Pahalı hatada 200 tekrar, layout değişimi, sürenin sona ermesi, başarılı cache, kaynak/format reddi ve tamamlanmamış makbuz korunması kontrol edildi.

`tests/test_nr_live_adapter2381.py`: 8/8, derleme ve çalıştırma exit 0. Gerçek seçim ve Present-owner gövdeleri; failed-target, fence drain, source retirement ve seçim çiftleri kontrol edildi. Bu testte backend hazırlığı double'dır; actual host aktivasyonu kanıtlamaz.

Eski `tests/daniel_nr_backend_warp236.cpp` gerçek public carrier ve WARP işlerini çalıştırabilen bir harness olsa da `Fixture::Dispatch/Observe` ve `DanielRuntime` mock'ları kullanır; yorumunda vendor library bulunmadığı açıkça belirtilir. Eski discard/context-generation testlerinin geçmesi, vendor global ilerleme sayacının geri alındığı kanıtı değildi. Bu oturumda Windows WARP çalıştırılmadı.

Fiziksel oyun kilitlenmesi yeniden üretilmedi. Daniel modelinin Black Flag'de başarıyla çalıştığı, FPS artışı veya kullanıcının log aralıklarının kesin sebebi bu CPU/statik incelemeden çıkarılamaz.
