# Lemmylevni 2.3.8.2 kare üretimi uyumluluğu

FG ve NR ayrı seçimlerdir. Mochizuki ve Daniel arasındaki NR motoru
geçişi, gerekli çalışma zamanı ve model hazırsa mevcut oyun oturumunda
uygulanır. Menüde geçişin tamamlanma durumunu izleyin; **Ayarları Kaydet**
tercihi sonraki açılışa saklar.

| Yol | Gereken çalışma yolu |
| --- | --- |
| XeFG / MFG | Uyumlu D3D12 yolu, Intel bileşenleri ve MFG Unlocker 1.7.2 |
| DLSS-G uyumluluğu | Streamline uyumluluk yolu ve paketlenmiş NVIDIA bileşenleri |
| FSR FG | Uyumlu swapchain ve kullanılabilir FSR sağlayıcısı |
| Daniel FG | Doğrulanmış `[fg]` modeli ve uyumlu host. Daniel NR ile birlikte 0.10.0-pre.1 ve iki kaydı içeren ortak veri klasörü |
| 32 bit D3D9, DXGI, OpenGL | Oyun içinde x86 vekil ve ayrı x64 yardımcı süreç |

KUR temiz kurulumda NVIDIA FG 310.9.16.0 dosyasını özel `[fg]` kaydına bağlar. Mevcut geçerli FG modeli önceliklidir. Daniel NR kullanırken XeFG seçebilirsiniz. Bu seçimde kare üretimini XeFG üstlenir. Daniel FG'ye geçiş menüden kaydedilir ve oyun yeniden başlatılır.

ANR B20 ve F5 hareket kılavuzu korunur. XeFG'nin eski oyun yolu aynı
kareye ve aygıta ait geçerli kılavuz ister. Kılavuz yoksa veya kimlik
uyuşmuyorsa yol güvenli biçimde kapanır. Geçerli düşük güven ve sahne kesimi
durumları geçmişi sıfırlar. Sonraki uygun karede kılavuz yeniden
değerlendirilir. Kayıt, reddedilme nedenini incelerken kareyi ve kaynağı
ilişkilendirmeye yardım eder.

Native DLSSG/ANR yolunda geçici kılavuz kaybı, başarılı SDK kapatma
kanıtıyla kaynakları iki saniyelik geçici bekleme boyunca korur. Yeniden
açma o girdinin zorunlu etiket ve sabitlerinin kabulünü bekler. Bu kanıtlar
eksikse sahip Present/Present1 çağrısı `DXGI_ERROR_WAS_STILL_DRAWING` ile
ertelenir. Bekleme süresi dolunca mevcut kaynak bırakma yolu devreye
girer; GPU tamamlanma kanıtı olmadan kaynaklar serbest bırakılmaz. Yabancı
zincir kuralları korunur; bu bekleme geçersiz bir kılavuzu kullanılabilir
yapmaz.

Anti-Lag 2 için XeFG ve Streamline D3D12 üretici rolü, yalnız incelenmiş
paket DLL'si ve ilgili kod gövdesi doğrulandığında okunur. Rol aynı zincir
kimliğine, nesline, iş parçacığına ve tek native sunum denemesine bağlıdır. Farklı
DLL, geçersiz kayıt veya eşleşmeyen kaynakta rol bilinmeyen kalır. Bu
durumda çarpandan ya da tekrar eden kare kimliğinden tahmin yapılmaz.

Oyunun API'si, bağımlılıkları ve ayarları kullanılabilir sağlayıcıları
belirler. SDK sayaçları sağlayıcının işlediği olayları gösterir.
Monitöre ulaşan kareler için ayrı fiziksel sunum ölçümü gerekir.

2.3.8.2 için F5 kaynak ömrü, Daniel aşama tanısı ve kare rolü değişikliklerinin
aynı kaynak revizyonundaki kabul koşulları **OLCUM.md** içindedir. Daniel
MFG'nin gerçek oyunda etkinleşmesi, sürekli F5/FG FPS davranışı ve fiziksel
gecikme sonucu bu kayıtlardan kanıtlanmış sayılmaz.
