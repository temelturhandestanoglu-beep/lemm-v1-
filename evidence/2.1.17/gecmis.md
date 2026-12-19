# 2.1.17 · Yerel oyun geçmişi ve takılma analizi

[Cronos dahil dört oyunun kayıtlarıyla sınanan araç](../../tools/history217.py) günlükleri çevrimdışı okur. Ağ bağlantısı açmaz. Oyunun ayarlarına, kare üretimine, gecikme politikasına ve önbelleğine yazmaz. Python standart kütüphanesi yeterli. Varsayılan olarak sonucu yalnız ekrana JSON olarak basar. İstenirse `--db` ile yerel SQLite dosyasına oturum başına bir özet kaydeder.

## Kullanım

Komutları kaynak ağacının kökünden çalıştırın. Günlükleri kendi yerel dosyalarınızla eşleştirin.

```bat
python -I -B tools/history217.py --opti OptiScaler.log
python -I -B tools/history217.py --opti OptiScaler.log --mochi mochizuki_nr.log --db history.sqlite3
python -I -B tools/history217.py --opti OptiScaler.log --mochi mochizuki_nr.log --host dx9-host.log --transfer dx9-transfer.log --db history.sqlite3
python -I -B tools/history217.py --opti OptiScaler.log --mochi mochizuki_nr.log --etw D3D12-217.txt --db history.sqlite3
python -I -B tools/history217.py --db history.sqlite3 --list
```

- Tek seferlik okumada son OptiScaler açılışı seçilir. Aynı dosyadaki bir önceki açılış için `--from-end 2` ekleyin. Dosya sonundaki tamamlanmamış satır bekletilir.
- İsteğe bağlı `--watch` ve `--db` birlikte kullanıldığında araç açık kaldığı sürece son oturumu izler. Dosyalar 15 saniye arayla iki kontrolde aynı kaldığında değişmiş içeriği okur. Oturum uzarsa özetini günceller. Kapatmak için Ctrl+C kullanın. Arada silinen veya birden fazla kez değiştirilen günlüğün eski oturumlarını kurtaramaz. ETW içe aktarımı tek seferlik çalışır.
- Özetlerde dizin, yürütülebilir dosya, işlem ve kare numarası saklanmaz. `game` kurulum ve yürütülebilir dosyadan, `environment` ayrıca kaydedilmiş oyun sürümü, GPU, sürücü ve API yolundan, `profile` bunlara ek olarak mod sürümü ve derleme kimliğinden üretilir. Bu özetler aynı kurulumu tanımaya yarar, anonimlik garantisi vermez. Veritabanını yerel tutun.
- Mochizuki eşleşmesi için çalışma klasörü ve açılış zamanı birlikte aranır. İki saniyelik toleransta eşsiz eşleşme veya tek sürücü kaydı bulunamazsa donanım grubu boş kalır. DX9 host eşleşmesinde süreç numaraları ve zaman kontrol edilir. Kayıtlar yalnız gün içi saat içerdiğinden aynı günlüğe farklı günlerden çakışan oturumlar eklememek gerekir. Gece yarısı geçişi desteklenir. Oyun sürümü yoksa `game_version_known=false` olur.
- `--list` kayıt sırasıyla geçmişi gösterir. Aynı `environment` içinde çözünürlüğü, modeli, Frame Reuse durumunu, XeFG çarpanını ve oynanan rotayı da doğrulamadan sürümler arasında hız farkı çıkarmayın. `inspect` yalnız inceleme önerileri içerir.

## Dört 2.1.16 günlüğünde görülenler

Tablo 2.1.16'nın `1a44bfe` derlemesine ait. Bunlar 2.1.17'nin fiziksel kartta ölçülmüş sonuçları olarak kullanılamaz.

| Oyun | NR GPU örneği | XeFG giriş aralığı | 50 ms üzeri | İlk pencereden sonra | DX9 aktarımı, her uçta |
|---|---:|---:|---:|---:|---:|
| Black Flag | 5.708 | 5.542 | 10 | 3 | — |
| Call of Duty 2 | 50.612 | 19.981 | 16 | 11 | 52.200 |
| Cronos | 17.008 | 17.134 | 47 | 5 | — |
| World at War | 11.428 | 6.639 | 8 | 2 | 11.400 |

**Cronos.** İlk 653 aralıkta 42 uzun aralık görüldü. Ayar geçişlerine yakın iki penceredeki 2.429 aralıkta sıfır, geçiş gözlenmeyen 14.052 aralıkta beş tane var. Bu son grupta 4× için 1.073 aralıkta bir, 3× için 12.979 aralıkta dört tane görüldü. Farklı sahneler ve örnek sayıları nedeniyle buradan bir çarpan önerisi çıkarılamaz. XeFG zamanlama raporlarındaki kaynak FPS medyanları sırasıyla 36 ve 43,6. NR GPU ölçümlerinin örnek sayısıyla ağırlıklandırılmış ortalaması yaklaşık 4,65 ms. Bu değer saf model süresini veya ekrana geliş gecikmesini vermez.

Bu kayıtta XeFG serisinin `joined` sayısı sıfır. Aynı kaynak kareye kesin bağlanmış NR süresi ve XeFG gönderim işareti yok. XeFG ve NR serisinde aynı sayıda uzun aralık görülmesi tek başına eşleşme kanıtı sağlamaz. Son XeFG özetinden sonra günlük 13,492 saniye daha devam etmiş. Bu süre için eksik sayıları sıfır kabul etmiyoruz.

**DX9.** Call of Duty 2 ve World at War'da `LockRect` ölçüm ortalamaları sırasıyla 4,295 ve 4,015 ms, CPU kopyası 0,613 ve 0,618 ms. Önce kilitteki bekleme incelenmeli. Açık menü ve görülen mod geçişleri elendiğinde FG açık 600 karelik host aralıklarında medyan 72,003 ve 65,782 FPS ölçüldü. Sırasıyla 25 ve 5 pencere var. Host sunum çağrılarının hızı ekranda görülen üretilmiş kareleri saymaz. İki kayıtta da XeFG'nin ilk pencereden sonraki uzun aralıkları geçiş gözlenen pencerelerde toplanıyor.

## UE5 ve diğer DX12 oyunlarında sonraki ölçüm

1. Önce aynı sahnenin ilk ve tekrar geçişini, aynı çözünürlük ve sabit modlarla karşılaştırın. Günlükteki Unreal etiketi motorun ana sürümünü belirlemiyor. DX12 etiketi gözlemlenen aygıt oluşturma yolundan geliyor. Yalnız Cronos kaydından tüm UE5 oyunları için kazanç oranı çıkarılamaz.
2. Cronos'taki 74 renk biçimi değişiminde günlükten en az 64 tampon isabeti doğrulanıyor. Yeni sürümde [tampon sayaçlarını](bellek.md), özellikle bütçe kaynaklı tahliyeleri, boyut reddini ve azami yedek boyutunu karşılaştırın. 4K için aynı sonucu varsaymayın. Günlükteki bellek örnekleri gerçek zamanlı minimum ve maksimumu garanti etmez.
3. [Zaman eşleştirme ölçümünü](oyun-kaynaklari.md) ayrıca açarsanız `--etw` seçeneğine metin çıktısını verin. Uzun kaynak oluşturma ve PSO çağrılarının aynı aralığa denk gelip gelmediğini, ardından gerçek ekran sunum izini inceleyin. `etw_status`, eşleşmeyen olay ve kayıp sayaçlarını kontrol edin. Bir örtüşme tek başına takılmanın nedenini belirlemez.
4. 2.1.16 ve 2.1.17'yi aynı rota ve ayarlarla, ilk çalıştırma sırasını değiştirerek tekrarlayın. Modun oyunun kendi takılmalarına etkisi için aynı rotada modsuz ölçüm de gerekir.

## Ölçüm sınırları ve test

`LemmyFrame213` her seri için yaklaşık 30 saniyelik toplu pencere verir. İlk pencere ayrı tutulur. İki yazım arası 32 saniyeyi geçiyorsa pencere gecikmiş sayılır. Diğer pencerelerde önceki yazımdan iki saniye öncesine kadar görülen ayar değişimleri kontrol edilir. Bu kaba sınıflandırmada `steady` yalnız kayıtlı değişim görülmediğini, `nr_req` istenen NR durumunu gösterir. `joined` ve `gpu_samples` eşleştirilen örnekleri ayrı sayar. Seriler toplanmaz.

`LemmyHitch217` kaydı varsa olay süresi yazım saati yerine başlangıç ve bitişten gelir. Aynı seri, dönem ve bitiş anı tek sayılır. Her dönemin ilk 30 saniyesi ayrı izlenir. `active` bir menü veya yükleme ekranını kendi başına dışlamaz. Kuyrukta kalan son 16 örnek, henüz yazılmamış olaylar veya tamamlanmamış özetler eksik olabilir. Gözlenen tepe süreleri üst üste binebilir. Bunları toplayarak kare süresi hesaplamayın.

[Otomatik sınama](../../tests/lemmylevni2/history217.py) gece yarısını, eklenen oturumları, sürücü ve derleme ayrımını, ACO kapalıyken eşleşmeyi, bozuk kayıtları, tekrarları, veri kaybını, özel alanların dışarı çıkmamasını, ETW eşleşmesini ve izleme döngüsünü kapsar. Mevcut başka bir veritabanına veya daha zengin bir kaydın üzerine eksik iz yazılması da sınanır. İkinci komut yalnız dört kaynak günlüğü grubunun bulunduğu yerel ortam içindir. Ham günlükler depoya eklenmedi.

```bat
python -I -B tests/lemmylevni2/history217.py
python -I -B tests/lemmylevni2/history217.py --logs ../upload
```
