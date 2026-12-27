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
8. AMD ve ReShade için öncelik hatalarında çağıran modül denetlenir. Yalnız doğrudan XeSS veya XeFG'nin isteğe bağlı öncelik isteğindeki E_INVALIDARG özel olarak işlenir. Diğer hatalar iletilir. LemmyResidency221 ilk tanı kaydıdır. Bu denetim bütün ReShade zincirlerinde çalışmayı kanıtlamaz.
9. OpenFG doku grubu büyürken bir tahsis başarısız olursa yeni geçici dokular bırakılır. Önceki grup korunur. Başarısız 9.000 tahsis senaryosu ve 2.000 HUD döngüsü sahte kaynaklarla sınandı. 2.700 hatalı ağ kurulumundaki kaynak sayımı ile 100 değişim için vram220 de geçti. Fiziksel VRAM kullanımı ölçülmedi.
10. KUR, aynı oyun için yarım kalan işlemi bir sonraki çalıştırmada geri alır. Tamamlanmış işlemi tekrar uygulamaz. Kullanıcı değişikliği, geçersiz kayıt veya bozuk yedekte işlem durur ve kurtarma malzemesi saklanır. Windows dışındaki PowerShell 7.5.2 ile sekiz işlem kesintisi, 20 tam çevrim ve eski kurulum senaryoları denendi. Elektrik kesintisi denenmedi.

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

Her 120 gerçek kare aralığında LemmyCompare221 yazılır. 2 saniyeyi aşan aralık ve üretici değişimi örnek toplamayı yeniden başlatır. Araç ortalama gerçek kare süresini ve pencerelerin en yüksek P99 değerini verir. Eksik eşleşme bulunan pencereler üretilen ve toplam FPS hesabına girmez. Kapsam eksikse tam_gerçek_FPS ile aynı sürenin değerlerini kıyaslayın.

- XeFG için sdk, o kareye bağlanabilen sunum sayısından bir gerçek kare çıkarır.
- OpenFG için queue, hız düzenleyicisine teslim edilen üretim işlerini sayar. Ayrı geçiş sunumlarını saymaz. Daha sonra düşürülen kareler bu ölçümde görünebilir.
- Bu iki ölçüm noktası farklıdır. Veriler ekranın fiziksel yenileme sayısını vermez. Karşılaştırma aynı sağlayıcı içinde yapılmalıdır.

## 12. Eski Call of Duty oyunlarında süreklilik

World at War için sağlanan 2.1.20 kaydında F5 başlatıldı ve Sade 3.00 kullanıldı. Üç ayrı NR çağrı özetinde 1.706, 2.097 ve 2.342 örnek vardı. İlgili model oturumunda Silver Optimized'dan Small Optimized'a geçiş de var. Özetler efektin göründüğü karedeki son NR sonucunu içermiyor. Bu kayıttan patlama sırasında NR'nin kapandığı veya açık kaldığı sonucuna varılamaz.

`cod220.py` üretim kodunun sahne kesimi kararını CPU'da sınar. Sentetik 100 parlama ile 100 yaralanma bulanıklığının tamamında hem giriş hem çıkışta kesim oluştu. Mevcut isteğe bağlı koruma bu iki türde hiçbir kesimi veto etmedi. İnce perde örneklerinde 100 kesimin 85'ini veto etti. Bu nedenle genel eşiği ve varsayılanı değiştirmedik. Gerçek sahne geçişlerindeki geçmiş temizliği korunmalı.

Araç kesimden önce iki, sonra altı kareyi F5 ve FidelityFX için ayırır. N güncel çıktıyı, R kayıt yapılamamasını, C tüketicinin reddini, U doğrulanamayan sonucu ve G yalnız kılavuzları belirtir. Yalnız R ve C kesinti başlatır. N geri dönüşü doğrular. Kare atlanırsa, çözünürlük veya motor değişirse aradaki boşluk doldurulmaz. Efekt anı ayrıca işaretlenmeden her kesim bir patlama sayılamaz.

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
