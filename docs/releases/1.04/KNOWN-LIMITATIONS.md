# 1.04 rc1 açık sınırları

**Kullanıcının yeni talebiyle teslim edilen 1.04 rc1 deneme adayı; stabil final kabulü yoktur.** 27 Kasım 2026 tarihli deneme talebi, önceki teslim yasağını bu aday için kaldırır. Güncel düzeltmeler ve kapanmamış nedenler `UNRELEASED-LOG-FIXES.md` içinde tutulur. Yerel test, derleme ve kurulum doğrulaması fiziksel oyun kabulünü sağlamaz.

## 27 Kasım kullanıcı düzeltmesi ve yeni günlükler

Mochi'nin hazır olmaması artık ana açık sorun değildir. Yeni birleşik günlükte üç ayrı oturum 16,5 / 14,4 / 1,7 saniyede `ready` durumuna ulaşır. Son Space Marine oturumu ANR / DLSSG replacement yolundadır; 23 özet penceresinde 6138/6138 NR-modified input kaydı vardır. Bunlar modelin ve giriş yolunun çalıştığını destekler; fiziksel görüntülenen FPS ölçümü değildir. Aşağıdaki eski kısa Mochi oturumu tarihsel gözlemdir.

XeMFG açılınca ağır sunum hızı düşüşü ve Black Flag'de Daniel'in çalışmaması açık kalır. Yeni Black Flag oturumundaki 1996 XeFG Present kaydının tamamı unprepared/unmatched, üretilmiş kare ve SDK iç sunum hata sayısı sıfırdır; Daniel Dispatch hataları buna rağmen sürer. Dolayısıyla Daniel arızasını XeFG'nin iç sunum hatasının sonucu saymak için kanıt yoktur. Eski dosya önekleri ve birebir tekrarlar yeni hata diye ikinci kez sayılmaz.

Kullanıcı F5 akıcılığını öncelikten çıkarmıştır. Model/kalite/çözünürlük/pass/Fast/Reset Warm-up seçenekleri ve INI dosyaları değiştirilmez. İzin bu deneme adayının kullanıcıya teslimini kapsar; XeMFG veya Daniel'in oyun içinde düzeldiği iddiasını kapsamaz.

Bu dağıtım stabil final kabulü taşımaz. Raporda istenen Windows/RX 9070 XT, üç oyundaki karşılaştırma, gerçek ekran sınıflandırması, her oyunda 60 dakika koşu ve sürücü/TDR denetimi burada çalıştırılmadı. Fiziksel FPS kazancı, ghosting giderilmesi, beklenmeyen tek kare oranının %1 altında olması ve her normal Present'in 100 ms altında kalması doğrulanmış değildir.

FSR4 AE artık farklı kayıtların Data/Exposure alanlarını ayırır ve temporal geçmişi gerçek Execute sırasında taşır. Normal çoklu-list/replay sorunu kaynakta düzeltilmiştir; kontrollü yöntem testinin kapsamı fiziksel sürücü kabulü değildir. Her AE nesnesinde dört Data/Exposure yuvası ve dört fallback descriptor yuvası vardır; süreçte 64 canlı temporal bağlam ve 2048 tag sınırı uygulanır. Sonsuz sayıda replay edilebilir liste garantisi verilmez. Bağlam başına bir private DIRECT queue/fence/allocator/list ilk checkpoint'i oluşturur; her karede yeni native yardımcı liste oluşturulmaz. Hazırlık reddinde desteklenen current-color fallback kullanılır. Aygıt kaybı veya geçerli çıktı üretilemeyen koşul başarılı kare olarak bildirilmez.

NeuralHub v0.10.0-pre.1 kapalı vendor hostu kendi compute hazırlığını ilk gerçek Present içinde açar. Kontrolümüzdeki NGX Init, NR model/PSO ve geometri hazırlığı işçiye taşınmıştır. Vendor içindeki bu son başlangıç yolu için desteklenen model-ready/pre-open API bulunmadı. Sahte Present veya özel RVA çağrısı eklenmedi.

Daniel'in taşıyıcısı süreç genelinde tek etkin bağlam sunar. İlk canlı kaynak sahibi korunur; ikinci kaynak veya cihaz, ana kaynağın hazırlığını bozmak yerine gerçek kareyi geçirir. Gerçek sahip güvenle emekli olduktan sonra devir yapılabilir. Mochizuki kaynakları ayrı ve sınırlı bağlam yuvaları kullanır. Eski D3D11 köprüsünün ortak geçiş dokusu da ilk canlı kaynağa bağlı kalır. Bu davranış, vendor'ın eşzamanlı bağımsız Daniel bağlamlarını desteklediği anlamına gelmez.

Streamline resource-state alanları API çağrısının beyan ettiği durumdur; bağımsız bütün barrier'ları izleyen bir sürücü trace'i değildir. Adapter descriptor nesli, kapalı SDK'nın tüm özel descriptor heap nesillerini kanıtlamaz. SDK başarılı dönüşü veya vendor sunum sayacı fiziksel ekranda gösterilmiş kare sayısı değildir.

Gözlenen native/proxy kayıtlar ve dönüştürülen shader yardımcıları gerçek gönderim, descriptor/CB değişmezliği ve tekrar gönderim ömrüyle korunur. Buna rağmen dış command-list'in gözlenmeyen arayüzü veya kamuya açık tüketim sözleşmesi bulunmayan private vendor işi tamamlandı sayılamaz. Yaşa bakarak serbest bırakma yerine sınırlı karantina ve etkilenen işte ret uygulanır. Böyle girdilerde bellek, canlı cihazın ömrü boyunca tutulabilir ve baskı sınırında etkilenen yeni tahsis reddedilebilir.

Sınırlı havuzlar bütün oyunların kuyruk derinliğine sınırsız yetişme vaadi değildir. Oyun çok sayıda kapanmış listeyi yeniden gönderilebilir halde tutarsa helper descriptor/çıkış havuzu dolabilir. Kaynaklar korunur; ilgili işlem reddedilir. Ortak takip tablosunda 512 yuva, dönüştürülen yardımcı çıkış havuzlarında dört yuva vardır. Boş kayıt bilgisi geri kazanılabilir; canlı GPU işi atılmaz. Orijinal helper referanslarını ayrı işçi bırakır, ancak kapalı SDK içindeki her native COM çağrısının bloklamadığı iddia edilmez.

Reddedilen her işlem yalnız bir ek FG karesinin atlanması anlamına gelmez. Zorunlu upscaler büyütme/çıktı geçişinde tam boyut, format, cihaz ve state eşleşmesi varsa güncel gerçek girdi kopyalanabilir. Boyut değiştiren zorunlu dönüşüm yapılamıyorsa tam çıktı başarıyla üretildi denmez; NGX hata sonucu oluşabilir. Geçici ret, kullanıcının OutputScaling veya RCAS ayarını kendiliğinden kapatmaz.

Canlı selector'da inşası/Dispatch çağıranı bulunmayan eski `DlssNr_Dx12` private NGX yolu, kaynak yaratmadan ve tarihsel yaşa göre bırakma koduna ulaşmadan açık nedenle reddedilir. Bu eski sınıfın özel tüketim sözleşmesi tamamlandı sayılmamıştır. Aktif pre-SR StageInputSurface, AmdBridge ve Daniel/Mochizuki NR yolları bu retle kapatılmaz.

Yerel oyun motion/depth görünümü yalnız gerçek kaynak, exact kimlik, doğru lifetime ve kullanılabilir biçim kanıtıyla çizilebilir. ONLY_NOW kaynağına callback bittikten sonra yalnız AddRef tutuldu diye yeniden erişilemez. Kaynağı olmayan veya geçersiz görünüm eksik veri olarak kalır.

100/250/1000 ms sentetik gecikmeler, düşük güven ve host ölümü CPU sınırlarında test edilir. Bu testlerden fiziksel sürücü davranışı çıkarsanmaz. WARP aracı derlenmiş olması Windows'ta çalıştığı anlamına gelmez.


ACO derleyici retry yalnız açıkça seçilmiş base FP8 original/small ve bağımsız build için vardır. INT4, experimental/optimized, RDNA3, shared/deferred ve paylaşımlı activation arena değiştirilemez. Native/ACO çıktılarının fiziksel toleransı burada ölçülmedi; bit-identical sonucu iddia edilmez.

Yeni kopya belleği tepe sayaçları yalnız gözlenen, sahip olunan kaynakları kapsar. Model weight upload, toplam adapter VRAM ve proprietary vendor cache bu sayaçlardan çıkarılamaz. Public Daniel ilk dispatch ölçümü, kapalı hostun bütün first-Present iç aşamalarını ayrı ayrı ölçmez.

Native kuyruk senkronizasyonu kalıcı bozulursa bir kapalı kaydın güvenli cross-queue replay'i garanti edilemez. Queue Wait başarısızken önceki yazmayı kapsayan tamamlanmış bir fence veya geçerli yeni Signal üretilemiyorsa, önceden kaydedilmiş GPU işi için completion kanıtı yoktur. Oyun işi tek kez iletilir, kaynaklar tutulur, sonuç unproven işaretlenir ve sonraki Evaluate gerçek-kare fallback'ine yönelir. Bu, hâlihazırda kapalı/pending kaydın güvenli tamamlandığı anlamına gelmez. Normal kuyruk akışında CPU completion beklemesi yapılmaz. Signal en fazla iki kez denenir; failed Wait recovery yalnız mevcut fence completion'ını toplam iki milisaniyelik süre sınırında gözleyebilir. Süre dolması completion sayılmaz; normal kuyruk akışı bu hata sınırından ayrıdır.


## Sonradan gelen 1.03 saha kayıtları

Kullanıcının 26 Kasım 2026 tarihli Resynced ve Space Marine kayıtları 1.03 rc1 / 82267b8a0402 kaynağına aittir. Resynced kaydında yedi Daniel pre-SR Dispatch system_error mesajı ve yayımlanmış 30 NR gönderim kaydının tamamında çıktı/gönderim/kayıt reddi vardır. Gerçek ExecuteExpanded between callback içinden senkron vendor Execute yeniden girişinin 1.03 mutex'inde takıldığı, aynı üretim gövdelerinin 1.04 ortak recursive kilidiyle geçtiği üç regresyonda gösterildi. Logda atma adresi/stack bulunmadığı için bu, gerçek Windows exception'ının kesin kök nedenini kanıtlamaz.

XeFG iç sunum callback'inde Resynced için 21, Space Marine için 10 adet 0x887A000A kaydı vardır; aynı kayıtlarda pozitif dış Present/SDK durum raporları da bulunur. Bu durum SDK sayımının ekranda gösterilmiş kare kanıtı olmadığını ayrıca gösterir. Bu hatanın 1.04'te fiziksel olarak giderildiği iddia edilmez.

İlk kısa tarihsel Space Marine Mochizuki günlüğü CC_SILVER_AARDWOLD_OPTIMIZED, 2560x1440, tek gerçek pass, Fast Strength=2 ve Reset Warm-up=0 seçimini doğrular; weight upload başlangıcından sonra hazır runtime veya tamamlanmış model çıktısı kaydı yoktur. Açık bir ACO uyumsuzluk hatası da yoktur. Kullanıcının optimized seçimi değiştirilmez; base FP8 için sınırlı native compiler retry optimized modele uygulanmaz. Bu kullanıcı logları kontrollü 1.0/1.03/1.04 A/B, 50 döngü veya 60 dakikalık kabul matrisinin yerine geçmez.
