# Lemmylevni 2.2 · GPU işinin tamamlanması ve kaynakların bırakılması

Temel sürüm 2.1.17, kaynak `51c9e0a75cec923a9ffc1da4ad832c0cd858244f`. Karşılaştırma için [Janblade #469](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/pull/469) ve [D3D12 tamamlanma değeri](https://learn.microsoft.com/en-us/windows/win32/api/d3d12/nf-d3d12-id3d12fence-getcompletedvalue) incelendi.

## Uygulama

- `hooks/Fence22.h` hedefe ulaşmayı GPU sayacından doğruluyor. Eski sinyal geldiğinde aynı hedefi tekrar kaydetmeden kalan süreyle bekliyor. `UINT64_MAX` aygıt kaybı olarak dönüyor.
- `hooks/FgQueues22.h` oluşturma sırasında aynı pencerede görülen doğrudan sunum kuyruğunu ve FG kuyruğunu izliyor. Farklı aygıttan gelen veya aynı COM kimliğine sahip ikinci kuyruk alınmıyor. Her işaret kendi kuyruğunun aygıtından üretiliyor. Adresi aynı olan yeni zincir yeni bir kayıt alıyor. Gerçekten korunan zincir önceki kaydını tutuyor.
- `hooks/FG_Hooks.cpp` yeniden oluşturma, çözünürlük, tam ekran ve son bırakma geçişlerinde işaretleri denetliyor. Geçiş içinde iç içe çağrılar ve iki kuyruk ortak beş saniyelik GPU bekleme bütçesini kullanıyor. Eşleşen iç çağrı tamamlanan kuyruğu yeniden beklemiyor. Bu süre dışarıdaki sürücü çağrıları ve işletim sisteminin planlama süresi için bir üst sınır sağlamaz.
- `with_dx12/dx11_with_dx12_sc.cpp` mevcut komut alanı beklemesini aynı paylaşılan yüzeye ilk yazmadan önce yapıyor. Komutlar gönderilip işaret koyma başarısız olursa alan meşgul kalıyor ve işaret yeniden deneniyor. Önceki GPU kopyasının hedefi doğrulanana kadar kaynaklar korunuyor. Kopyadan sunuma GPU beklemesi aynen duruyor.
- Sağlıklı aygıtta geçiş başarısız olursa boyutlandırma hatayı döndürüyor. Son bırakma bir hata kodu döndüremediği için referans sonraki FG oluşturma girişiminde tekrar deneniyor. Yeni bir girişim olmazsa bu referans süreç kapanana kadar tutulabilir. Aygıt kaybında bekleyen GPU işi başarılı sayılmadan temizlik yolu çalışıyor.
- Normal kare akışına yeni bir CPU beklemesi veya zamanlama ayarı eklenmedi. Sunum kuyruğunu sağlayıcının iç penceresi için gözlemleyemediğimiz durumda yalnız bilinen kuyruklar doğrulanabilir. Kapsam D3D12 tabanlı FG ve D3D11 köprüsü.

## Doğrulama

`python3 -B tests/lemmylevni2/queues22.py` gerçek bekleme, geçiş ve değiştirme işlevlerini sahte COM nesneleri ve kontrollü zamanla çalıştırır. İsteğe bağlı ilk parametre karşılaştırılacak kaynak ağacıdır.

| Deney | Sonuç |
|---|---|
| 2.1.17 ağacında aynı eski sinyal dizisi | Hedef 2 iken 1'de erken başarı, test beklendiği gibi başarısız |
| 2.2, DX11 komut alanı ve tüm kopya kuyruğu | Her iki yolda onar durum geçti. Erken başarı ve başarısızlıkta silinen kayıt yok |
| İki kuyruk, ayrı ayrı 3.000 ms sanal iş | Toplam 5.000 ms'de durdu |
| İki FG kuyruğu ve tamamlanmamış bağımsız DX11 kopyası | 5.000 ms'de durdu, kopya kaydı korundu |
| Aynı veya farklı kuyruk, ayrı aygıt, geçersiz tür, aynı adres, iç çağrı | 20.000 yenileme ve ayrı sınır durumları geçti. Deney sonunda sayaçlar başlangıç değerlerine döndü |
| Aygıt kaybı, sinyal, kayıt, olay, aygıt ve işaret oluşturma hataları | Yanlış tamamlanma yok |
| Başarısız son bırakmayı tekrar deneme | İş bitmeden bırakma ve ikinci kez bırakma yok |

`fg213`, `queue_init`, `nr_fence`, `bridge_rebuild`, `bridge_wait216`, `xefg_rejection` ve `bridge217` ayrıca geçti. Yerel C++ deneyinde ASan ve UBSan açıktı. Konteynerde LeakSanitizer süreç izleme kısıtına takıldığı için yerel çalıştırmada `ASAN_OPTIONS=detect_leaks=0` kullanıldı. Kaynak testinde bu ayar zorlanmıyor.

Bu deneyler CPU üzerinde yapıldı. Windows derlemesi, gerçek XeFG sürücü davranışı, RX 9070 XT üzerinde oyun geçişleri, bellek kullanımı ve giriş gecikmesi için burada ölçüm yok.
