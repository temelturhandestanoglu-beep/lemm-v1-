# Lemmylevni 2.1.21 çalışma dalı

Taban `ad0e36ff` (2.1.20). Bu dosya geliştirme sırasında yapılan kontrolleri anlatır. Fiziksel ekran kartında oyun testi yapılmadı. Son Windows derleme ve paket kontrolünün sonucu bu dalın GitHub Actions kaydındadır.

## Görüntü

1. Orijinal seçimi elle girilen ayarları korur. Dengeli Sinema ve Full N mevcut Mochizuki denetimlerinin bir kopyasını her kare için yeniden ayarlar. AMDNR’den kod, model veya DLL alınmadı. Bunlar bağımsız yorumlardır. İlk karşılaştırmada Silver Optimized, Sade 2.00 ve aynı sahne sabit kalmalı. Önce Orijinal, ardından yalnız profil gücü değiştirilmeli.
2. Çift taraflı hale azaltma parlak ve koyu kenarları ayrı sınırlıyor. İkinci korumanın o karede devreye girmemesi için motorun kabul ettiği ayar izleniyor. Ayar reddedilirse son kabul korunuyor. Ten koruması bağımsızdır ve sonraki kareleri de etkileyebilir.
3. Yükseltme sonrası otomatik ayrıntı düzeltmesi geçerli hareket verisi ve sıfırdan farklı ölçek gerektiriyor. Elle seçilen Kapalı ve Her zaman ayarları korunuyor. Yeni seçenekler varsayılan olarak kapalı.
4. RE Engine için kenar koruması RGB9E5 girdisini doğrusal okuyor. Sonuç FP16. Bu değişiklik her RE Engine oyununda ve HDR modunda uyumluluk garantisi vermiyor.

## Motor ve kurulum

5. DX11 ve Vulkan ile DX12 arasındaki köprüde üç sınırsız olay bekleyişi kaldırıldı. Süre aşımı GPU işinin bittiğini göstermez. Sinyal, aygıt ve bağlam denetimleri başarısız olduğunda kaynakların erken kullanımına izin verilmez. Vulkan'da ertelenen gönderimin sinyali iki kez reddedilirse hata yolunda en fazla 5 saniyelik bir bekleme olabilir. Aygıt bırakılırken devam eden iş için tamamlanma kanıtı alınamazsa ilgili nesneler süreç kapanana kadar bellekte kalabilir.
6. XeFG, HUD'sız giriş olmadan arayüz birleştirmesini kapatabiliyor. SDK isteği reddederse durum değişmez. Kabul edilen geçişte mevcut koruma süresi korunur.
7. OpenSR, Unreal Engine'de yalnızca okumaya uygun dokuya yazma durumu atamıyor. Elle girilen kaynak durumu tercihleri geçerlidir.
8. AMD ve ReShade için öncelik hatalarında çağıran modül denetlenir. XeSS ve XeFG'nin doğrudan veya doğrulanmış ReShade üzerinden ilettiği isteğe bağlı öncelik isteğinde yalnız E_INVALIDARG özel olarak işlenir. Diğer hatalar iletilir. LemmyResidency221 ilk tanı kaydıdır. Bu denetim bütün ReShade zincirlerinde çalışmayı kanıtlamaz.
9. OpenFG doku grubu büyürken bir tahsis başarısız olursa yeni geçici dokular bırakılır. Önceki grup korunur. Başarısız 9.000 tahsis senaryosu ve 2.000 HUD döngüsü sahte kaynaklarla sınandı. 2.700 hatalı ağ kurulumundaki kaynak sayımı ile 100 değişim için vram220 de geçti. Fiziksel VRAM kullanımı ölçülmedi.
10. KUR ve ONAR, aynı oyun için yarım kalan işlemi bir sonraki çalıştırmada geri alır. Tamamlanmış işlemi tekrar uygulamaz. Kullanıcı değişikliği, geçersiz kayıt veya bozuk yedekte işlem durur ve kurtarma malzemesi saklanır. Windows dışındaki PowerShell 7.5.2 ile on işlem kesintisi, 20 tam çevrim ve eski kurulum senaryoları denendi. Elektrik kesintisi denenmedi.

## 11. Performans karşılaştırması

Aynı oyunu, sahneyi, çözünürlüğü ve FPS sınırını kullanın. Oyunu açacak PowerShell oturumunda aşağıdaki ayarları yapın. Açık bir başlatıcı varsa alt süreçlere yeni ortamın iletildiğini doğrulayın.

```powershell
$env:LEMMY_221_COMPARE = "1"
$env:LEMMY_220_TRACE = "1"
```

Her denemenin OptiScaler günlüğünü ayrı tutun. Depo kökünden çalıştırın.

```sh
python -IB tools/karsilastir221.py once.log sonra.log
```

Her 120 gerçek kare aralığında LemmyCompare221 yazılır. 2 saniyeyi aşan aralık, sağlayıcı değişimi ve sabit çarpan değişimi yeni bir örnek penceresi açar. Dinamik MFG kendi penceresinde karışık sayıda kare üretebilir. Araç ortalama gerçek kare süresini ve pencerelerin en yüksek P99 değerini verir. Eksik eşleşme bulunan pencereler üretilen ve toplam FPS hesabına girmez. Kapsam eksikse tam_gerçek_FPS ile aynı sürenin değerlerini kıyaslayın.

- XeFG için sdk, o kareye bağlanabilen sunum sayısından bir gerçek kare çıkarır.
- OpenFG için present, düzenleyicinin S_OK ile kabul edilen gerçek ve üretilen sunumlarını sayar. Aynı aralıktaki kuyruk_FPS teslim edilen üretilmiş kareleri sayar. Normal geçiş sunumları, arayüz kopyaları ve gerçek sunumun başarısız olduğu gruplar pencereyi keser. Eski deneme günlüklerindeki queue yalnız teslim sayısını verir.
- Bu iki ölçüm noktası farklıdır. Veriler ekranın fiziksel yenileme sayısını vermez. Karşılaştırma aynı sağlayıcı içinde yapılmalıdır.

## 12. Eski Call of Duty oyunlarında süreklilik

World at War için sağlanan 2.1.20 kaydında F5 başlatıldı ve Sade 3.00 kullanıldı. Üç ayrı NR çağrı özetinde 1.706, 2.097 ve 2.342 örnek vardı. İlgili model oturumunda Silver Optimized'dan Small Optimized'a geçiş de var. Özetler efektin göründüğü karedeki son NR sonucunu içermiyor. Bu kayıttan patlama sırasında NR'nin kapandığı veya açık kaldığı sonucuna varılamaz.

`cod220.py` üretim kodunun sahne kesimi kararını CPU'da sınar. Sentetik 100 parlama ile 100 yaralanma bulanıklığının tamamında hem giriş hem çıkışta kesim oluştu. Mevcut isteğe bağlı koruma bu iki türde hiçbir kesimi veto etmedi. İnce perde örneklerinde 100 kesimin 85'ini veto etti. Bu nedenle genel eşiği ve varsayılanı değiştirmedik. Gerçek sahne geçişlerindeki geçmiş temizliği korunmalı.

Araç kesimden önce iki, sonra altı kareyi F5 ve FidelityFX için ayırır. N güncel çıktıyı, R kayıt yapılamamasını, C tüketicinin reddini, U doğrulanamayan sonucu ve G yalnız kılavuzları belirtir. Yalnız R ve C kesinti başlatır. N geri dönüşü doğrular. Kare atlanırsa, NR yeniden başlatılırsa, bağlam, çözünürlük veya motor değişirse aradaki boşluk doldurulmaz. Efekt anı ayrıca işaretlenmeden her kesim bir patlama sayılamaz.

## Eski ve yeni hataların taranması

- Profil gücü sıfırken veya iki kenar koruması etkisizken önceki tek taraflı koruma yanlışlıkla kapatılabiliyordu. Otomatik ayrıntı düzeltmesi de eksik hareket ölçeğini geçerli sayabiliyordu. Geçerli ölçek ve boyut denetimi eklendi. Frame Reuse koruması değişirken eski cevabın üzerine ikinci işlem binmesini engellemek için o geçişte taze çıktı isteniyor. 108 denetim bileşimi, 16 bit eşitliği karşılaştırması ve 57.344 kayıt sınandı.
- OpenFG’de aygıt kaybı, olay oluşturma, tahsis, sıfırlama, komut listesi kapatma ve sinyal hataları sınandı. Tamamlanmamış kopya için yeniden kullanım ve yeniden boyutlandırma reddediliyor. 1.000 başarısız çözünürlük değişiminde eski dokuların erken bırakılmadığı ve yeniden deneme aralığında toplanabildiği denetlendi. Kapanışta tamamlanma kanıtı bulunamazsa sonraki düzenleyici oluşturulurken tekrar denetleniyor. Bu gerçekleşmezse kaynaklar süreç sonuna kadar kalabilir.
- 56.000 çarpan isteği, 7.000 meşgul durumda boyut değişimi ve 4.000 ReShade ayar bileşimi benzetildi. XeFG'de normal arayüz işi devraldığında eski HUD katmanı artık bu ayarı kapatmıyor. SDK reddederse kapatma tekrar deneniyor. İki durum 2.000 kez sınandı.
- DX11 köprüsünde 80.088 denetim, Vulkan'da 10.000 engellenen geçiş ve gecikmiş sinyal senaryoları çalıştırıldı. Geçersiz tanıtıcı ve çağıranın sahip olduğu parametreler ayrıldı. GPU işi belirsiz kaldığında aynı bağlamda birikme önleniyor. Güvenli kapatılamayan köprü yeni köprü kurulmasını engelleyebilir. OpenSR için boş girdi, aynı girdi ve çıktı, eksik yazma izni ve iki başarısız sinyal sınandı.
- Kurulum ve onarım aynı oyun kilidini kullanıyor. Bozuk tamamlanma kayıtları yedeklerin silinmesini engelliyor. ONAR bozuk standart modeli oyun dizininde .invalid- ile başlayan bir son ekle saklıyor. Güncellemede kişisel 32 bit dosyasını geri yükleme, iki ayrı 64 bit proxy adı ve yedekle benzer adlı kullanıcı dizini sınandı.
- NR günlüklerinde 0x10 bayrağı bir yeniden başlatmadır. Önceki kesintiden dönüş sayılmaz. Yeni günlükte stream ayrı bağlamları ayırır. Eski kayıtlarda ilk tek karelik pencerenin 1'e dönmesi yeni oturum sayılır. Çakışan diğer pencereler reddedilir.

Bu sayılar yazılım denetimi ve kontrollü hata benzetimidir. Linux üzerindeki yerel adres ve tanımsız davranış sınamalarında LeakSanitizer kapalıydı. Kaynak ömrü ayrıca oluşturma ve bırakma sayaçlarıyla denetlendi. Gerçek oyundaki kare hızı, görüntü kalitesi, sürücü ve VRAM davranışı bu sayılardan çıkarılamaz.

## OpenFG açık göründüğü hâlde etkisiz kalıyorsa

26 Aralık World at War oturumunun 22.46.43 sonrasındaki iki günlüğü aynı süreç aralığını gösteriyor. İlk 2X oyun bölümünde 1.128 karenin 287’sinde geç başlatma var. Menü açıkken 4 geç kareyle koruma başlıyor. 3X'e geçince ve tekrar 2X’e dönünce sürüyor. 2X’te menü kapalıyken sonraki 2.360 karenin tamamı bekleme döneminde kalmış. Bu bölümdeki ortalama 7,346 ms NR payı bir gecikme kazancı değildir. Aynı kayıtta Anti-Lag 2 sürücü çağrısı doğrulanamıyor.

- 32 bit OpenFG’de menü kareleri artık zamanlama örneği sayılmıyor. Menü kapandığında ölçüm tekrarlanıyor. Oynanışta gerçekten geç kalındığında koruma devam eder. Boşluk yetersizse veya ortalama kare süresi başlangıçta 12 ms altındaysa yeni bekleme başlatılmaz.
- Sabit 2X ve 3X’te düzenleyicinin kendi sunumları 4X korumasını sürekli yenileyebiliyordu. Yüksek çarpan geçmişi ayrıldı. Sürücüye bildirilen kare türleri, çarpan değişimindeki üç saniye, dinamik üretim ve 4X–6X takılma koruması korundu. 4X üzerindeki sürücü beklemesini zorlamadık. Bu koruma 32 bit geç başlatmadan bağımsızdır.
- Geçici kapatma OpenFG’de kullanıcının seçimini ezmiyor. Çıkış başlatılamazsa yedekle çalışıp 10 saniye sonra tekrar deniyor. Düşük gecikme menüsü sürücü çağrısının alınmadığı, reddedildiği veya koruma nedeniyle kapandığı durumu ayrı bildiriyor. Sürücünün isteği kabul etmesi, fareden ekrana gecikmenin azaldığını kanıtlamaz.
- Üretim kodu sanal saatle sınandı. 2X–6X oyun, menü ve oyuna dönüş senaryosu ile sabit 2X ve 3X için 3.600 sürücü çağrısı, 3.000 geçiş adımı, FPS sınırı, uzun duraklama ve tekrar deneme denetimleri geçti. XeFG kontrolünde menüdeki zaman bilgisi korundu.

## MFG Unlocker 1.8.2 ile karşılaştırma

[MFG Unlocker 1.8.2](https://github.com/dashdogy/MFG-Unlocker/releases/tag/v1.8.2) ve [yanındaki OptiScaler derlemesi](https://github.com/dashdogy/OptiScaler/releases/tag/mfgunlocker-v1.8.2) ayrı incelendi. MFG’nin DLL’si veya oyun profilleri pakete eklenmedi.

| Konu | 2.1.21’deki karar ve sınırı |
| --- | --- |
| Eksik nesne hareketi | [Hareket kestirimi](https://github.com/dashdogy/MFG-Unlocker/blob/v1.8.2/source/native/scene_feed/live_compose.cpp#L1191-L1194) güncel gerçek derinlik, derinlik yönü ve parlaklık ister. Son kareden çalışan eski oyun yolunda sabit 0,5 derinlik gerçek yüzey bilgisi sağlamaz. Deneysel LegacyFlowRepair kapalı kalır. Açılırsa yalnız FG kopyasını düzeltir. NR’ye verilen hareket aynı kalır. |
| HUD | [Katman seçimi](https://github.com/dashdogy/MFG-Unlocker/blob/v1.8.2/source/native/scene_feed/layer_policy.h) hazır arayüzsüz görüntüden yararlanabilir. Oyundan yalnız birleşik renk gelirse nişangâh ve yazıları eksiksiz ayırma garantisi yoktur. OpenFG’de yalnız XeFG’nin kullandığı sabit HUD kutusu gizlendi. D3D12 OpenFG geçmişi kurulum ve kapanışta temizleniyor. Arayüzsüz giriş kaybolduktan sonra yeniden kabul için 30 ardışık başarılı kayıt gerekiyor. Reddedilen kayıt seriyi bozuyor. |
| XeFG ve FSR FG menüsü | Menü çizilirken yükseltici serbest bırakılabilir. Yükselticinin sahibi değişmeden kalır, menü ihtiyaç duyduğu değerleri kısa bir okuma sırasında kopyalar. Bırakma ve sağlayıcı değişiminde eski nesne erişimden çıkarılır. Menü çizimi boyunca kilit tutulmaz. |
| Oyunun kendi hareketi | 1.8.2 notlarında adı geçen yeni oyun Rise of the Tomb Raider. Bizde desteklenen yerel girişlerden gelen hareket korunur. World at War DX9 x86 köprüsü yalnız son renkli görüntüyü aktarır. Ona oyun içi derinlik, hareket verisi veya bağımsız HUD eklenmedi. |
| AMD, ReShade ve XeFG | Sürücü aygıtı çalışıyor ve AMD ise Intel çalışma zamanından doğrudan veya doğrulanmış ReShade üzerinden gelen isteğe bağlı öncelik çağrısı ayrıştırılır. Yalnız E_INVALIDARG özel işlenir. Başka eklenti, doğrulanamayan kaynak, eksik aygıt eşleşmesi ve gerçek sürücü hataları korunur. Gerçek oyunda yükleme henüz doğrulanmadı. |
| DX11 | [SceneFeed kuyruğu](https://github.com/dashdogy/MFG-Unlocker/blob/v1.8.2/source/native/scene_feed/bridge_queue.h) için belirtilen DX11 gecikme kazanımı FG kapalıyken geçerli. [Elden Ring ve Sekiro ayar taraması](https://github.com/dashdogy/MFG-Unlocker/blob/v1.8.2/source/native/scene_feed/fromsoft_screen.cpp) da bu projede yok. Genel bekleme veya kare sınırı eklenmedi. |
| Dinamik DLSS | Hedef FPS için DLSS iç çözünürlüğünü değiştirme özelliği AMD/Sade akışına taşınmadı. Oyunun yaptığı çözünürlük değişimlerini izleme desteği korunur. |

`fg221.py` içinde üç ek sınama var. `hud_open221.py` önceki dört HUD hatasını, `residency221.py` öncelik çağrısının kaynağını ve 15.000 değişmeden geçmesi gereken sonucu, `menu_owner221.py` ise yükseltici bırakma ve değiştirme sırasında menünün okuduğu değerleri denetler. Sınamalar hareket hâlindeki karakter izini veya fiziksel giriş gecikmesini ölçmez.

## Yeniden sınama

```sh
python3 -IB tests/lemmylevni2/profile221.py
SANITIZE=1 python3 -IB tests/lemmylevni2/bridge221.py
python3 -IB tests/lemmylevni2/fg221.py
python3 -IB tests/lemmylevni2/cod220.py
python3 -IB tests/lemmylevni2/opensr220.py
python3 -IB tests/lemmylevni2/vram220.py
python3 -IB tools/karsilastir221.py --self-test
pwsh -NoProfile -File tests/installer221.ps1
```

Denetlenen değişiklikler geri çevrildikten sonra zamanlama, yapılandırma, görüntü ve FG dosyaları eski sabit kaynak özetleriyle karşılaştırılır. Bu kontrol, yazılım testleri ve derleme gerçek bir oyundaki kare kalitesini tek başına göstermez.
