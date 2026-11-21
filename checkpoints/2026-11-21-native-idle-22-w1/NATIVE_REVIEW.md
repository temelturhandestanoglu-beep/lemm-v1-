# W1 bağımsız Windows sonuç incelemesi

**Sonuç** — Windows Server 2025 üzerinde dört olumlu senaryo geçti. İki kasıtlı hata, Q2 hâlâ beklerken oturum silme kararına ulaştı ve beklenen `pending_q2_deleted` nedeniyle 17 ile çıktı. Yerel bağımsız doğrulama aynı sonuçları kabul etti.

| Senaryo | İlk karar ve son durum | Ölçülen süre¹ | Süreç | Çıkış |
| --- | --- | ---: | ---: | ---: |
| Q2 bekliyor | Oturum, modül belirteci ve iki kuyruk referansı korundu. Kapı açıldıktan sonraki kontrolde silme sayısı sıfırdı. | 2000 ms | 2486 ms | 0 |
| Q2 tamamlandı | Tamamlanma değeri 2 iken oturum bir kez silindi, kuyruk referansları bırakıldı. | 0 ms | 74 ms | 0 |
| Üretici çalıştı, tüketici geri çağrısı istisna verdi | Serbest bırakma fonksiyonu çağrılmadı. Okunan sekiz bayt `11223344a5a5a5a5`. | 0 ms | 75 ms | 0 |
| Oluşturucu meşgul | İlk denemede oturum ve iki kuyruk geri alındı. Sonraki denemede oturum bir kez silindi. | 0 ms | 96 ms | 0 |
| Hata kontrolü, Q2 kaydı kaldırıldı | Kapı ve tamamlanma değeri 0 iken oturum bir kez silindi. | 0 ms | 210 ms | 17 |
| Hata kontrolü, ikincil kuyruk denetimi atlandı | Q2 kayıtlıydı. Kapı ve tamamlanma değeri 0 iken oturum bir kez silindi. | 0 ms | 195 ms | 17 |

¹ Üç engellenmiş koşuda üretim fonksiyonu içeren çağrının Windows saatine göre süresi, diğerlerinde ilk boşta kalma kararının süresi. Sıfır değeri saatin ölçüm çözünürlüğüne tabidir. Engellenmiş üç koşuda iki ana makine kilidine de fonksiyon çağrılmadan hemen önce erişilebildi. Altı koşunun sonunda kapı 1 ve tamamlanma değeri 2 idi. İstisna senaryosunda ilk ölçümden sonra gerçek tüketiciyi bilerek çalıştıran iç kontrol de geçti. Diğer beş koşuda okunan değer `1122334455667788` idi.

**Kaynak ve derleme.** CI commit'i `6736a8bb277af516da354fbc0ab376f716341bdc`, test edilen ürün commit'i `6746634143d6690866a6d5a352a854d1686fe65a`. Üç derleme birimi, bağımsız incelemeden geçen `9c6fa4133758217b2c59f04df36f785a54140798` ağacının önceden üretilen karşılıklarıyla bayt bayt örtüştü. Altı tam kaynak dosyasını ürün Git nesneleriyle ve dokuz fonksiyon ile bekleme sabitinin byte aralıklarını üç varyantta karşılaştırdım. Her negatif varyant yalnız belirlenen fonksiyonu değiştirdi. Doğrulama ayrıca gerçek çalıştırılabilir dosyaların SHA-256 değerlerini derleme ve altı süreç kaydıyla karşılaştırdı.

Gerçek derleyici x64 MSVC `14.52.37029.0`, SDK `10.0.26100.0`, WARP bağdaştırıcı kimliği `1414:008c`. Her derleme başarılı oldu ve aynı C4458 uyarısını verdi. Üretim fonksiyonundaki `node` parametresi test düzeneğinin aynı adlı üyesini gölgeliyor. Altı yerel programın stderr kayıtları boştu. Temizlik sonrası altı özette D3D12 ciddi mesaj, geri çağrıdaki ciddi mesaj ve atılan mesaj sayıları sıfırdı. Aygıt kaybı kodları sıfırdı.

**Kanıt bütünlüğü.** Koşu `44952755117`, iş `136994076369`. Ham günlük 1.073.360 bayt, SHA-256 `7c77912a96704c999cefd1286a328dc5abf7c438f109a164c1e184641db31430`. Günlüğü yeniden ayrıştırıp kapsamını başarılı koşu için beklenen bütün dosyalarla karşılaştırdım. 83 dosyanın tamamı mevcut, toplam 1.896.678 bayt; tüm içerikler geri yüklenmiş kopyalarla aynı. Ek kök dosyası veya varyant dizini görülmedi.

**Kapsam.** Test, D3D12 WARP kuyrukları ve çitleri üzerinde ürünün seçili kuyruk kaydı ve serbest bırakma kararını sınadı. Oturum yıkıcısı, gerçek modül sahipliği, Vulkan ve özel sinir ağı işlemleri kontrollü test bileşenleriydi. Fiziksel VRAM boşalması, gerçek DLL boşaltımı ve oyun içi çalışma bu koşuda ölçülmedi.
