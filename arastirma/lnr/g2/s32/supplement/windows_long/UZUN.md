# G32 için ayrı Windows dayanıklılık deneyi

Bu ek yalnız SHA-256 değeri `a598fe85a91d77830dd16aa3ca069f16ba4f6ac84e9df0102b4d50fc1cc7205d` olan `g32-win.zip` kaynak paketiyle kullanılmak üzere hazırlanmıştır. Aday ağırlığının SHA-256 değeri `6d1486568826a21e54b4f2e0cd16f349b11158f278bf8927685f654833756afe`. İlk kurulum ve bu ek ayrı kalır. Ek derleme veya indirme yapmaz. Yalnız bu deneyde açtığı oyun için özel oturum dizinleri kullanır.

**Durum** — Linux'ta dokuz Python birim testi sentetik kayıtlarla geçti. Windows'ta betik, Job Object, gerçek oyun, sürücü ve 1.800 saniyelik koşular henüz sınanmadı. Bu dosya fiziksel kabul kanıtı içermez.

## Kullanım

1. Ana paketi boş bir dizine açın. Örnek dizin `C:\LNR\G32`. İlk kez kullanıyorsanız ana paketin `KULLANIM.md` belgesindeki kurulum ve kısa tanı adımlarını uygulayın.
2. Bu eki ayrı bir dizine açın. Örnek dizin `C:\LNR\Süre Deneyi`. Eki ana paketin içine koyarsanız dosya denetimi yabancı içerik algılar.
3. Oyun, eğitim, derleme ve diğer ölçümleri kapatın. Aynı sürücü ve grafik ayarlarını koruyun. 2560×1440 pencereyi, geçici 2624×1476 boyutunu ve en az 4 GiB boş disk alanını hazırlayın. Yeniden boyutlandırmaya alan yetmezse ilgili denetim başarısız olabilir.
4. 64 bit Windows PowerShell 5.1 üzerinden ayrı oturumları tek komutla başlatın. İlk koşuda F3'e dokunmayın. İkinci koşunun ilk iki dakikasından sonra bir kez duraklatma menüsünü açıp oyuna geri dönün. Pencerenin odağını değiştirip geri getirin. Menü ve odak sonuçlarını ayrıca kaydedin.

```powershell
Set-Location -LiteralPath 'C:\LNR\Süre Deneyi'
.\LNR-UZUN.ps1 -Kok 'C:\LNR\G32' -Mod Iki
```

Tekrar için `-Mod Surekli` yalnız sürekli açık koşuyu, `-Mod Dongu` yalnız geçiş ve yeniden başlatma koşusunu seçer. Betik öncesinde ana paketin çevrimdışı `Dogrula` komutunu çağırır. Süre boyunca kurulum kilidini tutar. İkinci bir denemeyi eşzamanlı çalıştırmayın. Oyunu normal yoldan kapatmak mümkündür. Erken kapanış eksik kanıt olarak kalır.

Geri alma için sürecin kapanmasını bekleyin ve ana paketin komutunu kullanın. Ek kendi dizini dışında program kurmaz.

```powershell
& 'C:\LNR\G32\LNR.ps1' -Action GeriAl
```

## İki ayrı koşu

- Sürekli açık denemede özgün istemcinin 2 numaralı rotası, ilk oyun karesi çevresinde F3'ü bir kez tetikler. İlk etkinleştirme sonrasında kapanma, kaçan düzeltme, boyut değişimi veya birden çok ilk kapalı oyun karesi denetimi düşürür. İstemci hedef süresi 1.860 saniye.
- Geçiş denemesinde 4 numaralı rota F3'ü yaklaşık her 20 saniyede değiştirir. 45 saniye sonrasında pencereyi büyütür, 90 saniye sonrasında geri alır. Yeniden giriş komutu oyun içi 14. saniye çevresinde tetiklenir. İstemci hedefi 1.950 saniye. Ardından yeni süreç ve ayrı profilde `fence` bölümü 12 saniye çalıştırılır. Bu kısa yeniden açılış ilk iki koşunun süre hesabına girmez.
- Her iki uzun koşuda ilk bölüm `easy`. İstemcinin 120 saniyelik hız koşusu sınırı `G2_FULL=0` ile devre dışıdır. Tanı, kare kaydı ve GPU zaman sorgusu kapalıdır. Her uzun koşunun süre sınırı 4.800 saniye ve kapanış payı 90 saniyedir. Koşul sağlanmazsa otomatik tekrar yoktur.

## Kanıtın sınırları

Ana paket altındaki `local/long-*` dizinleri istek, günlük, CSV ve sonuç kaydını tutar. Hata durumunda `incomplete.json` veya başarısız sonuç kaydı incelenir. Yeni koşular yeni dizinler kullanır. Sonuçların özeti `local/plan-long-*.json` dosyasında bulunur. Kayıtları yerelde tutun.

`credited` yalnız ardışık iki geçerli oynanış sunumu arasındaki süreyi kabul eder. Bir saniyeyi aşan aralıklar dışarıda bırakılır. Her kesintisiz bölümde geçen süre ile fizik sayacı farkının 90'a bölümü arasındaki küçük değer alınır. Bu sabit, sabitlenen Neverball sürümünün `ball/game_common.h` dosyasındaki UPS değeridir. İki uzun koşu da birbirinden bağımsız en az 1.800 saniye gerektirir. Beklenen ve işlenen kare sayıları, sunum sırası, model kimliği, hareket, geçişler, bölümden ayrılma ve oyuna dönüş, boyut değişimi, bildirilen GL hataları, takılma kümeleri ve yaklaşık dakika başına RSS özeti kaydedilir.

`trace_checks` yalnız bu ölçülebilen koşullara aittir. İz, menünün kimliğini veya pencere odağını ayırmaz. Özellikle koyu ya da siyah kareleri bu akışla doğrulamak mümkün değildir. VRAM, tahsis sayısı, çözünürlük sonrası GPU kaynaklarının ömrü, RX 9070 XT eşleşmesi, gerçek monitör ve giriş gecikmesi açık bırakılır. `native_acceptance` boş kalır. Hız sınavı için ana paketin `Olc` komutunu ayrı kullanın.

Python, CSV'yi satır satır okur. Yüzdelikler 0,01 ms aralıklı histogramdan yaklaşık hesaplanır. Bir saniyenin ötesindeki yüzdelik boş gösterilir. Özgün istemcinin bellek içi kare listesi büyüyebilir. Windows Job Object yalnız başlatılan oyunun özel bellek taahhüdünü 3 GiB ile sınırlar. Bu sınır döngüsel kayıt veya bellek sızıntısı testi sağlamaz. Atama başarısız olursa yalnız başlatılan süreç kapatılır ve koşu tamamlanmamış sayılır. RSS'nin son beş örnek farkı ayrıca verilir. Buradan VRAM veya fiziksel kart kararı çıkarılmaz.
