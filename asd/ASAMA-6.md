# ASD araştırması · Eksik önbellek ve görülmemiş shader eşleri

**Sonuç** · Eksik bir sentetik önbelleği, oyuncunun kendi bilgisayarında önceden kayıt yapılmadan genişletebildik. Kapsamın maliyetini shader’ların hangi eşlerle kullanıldığı belirledi. En zor rotada denediğimiz üç kümeden yalnız 1.024 adaylı küme 38 hedefin tamamını karşıladı. Gerçek oyunda bu sayılar ve takılma etkisi bilinmiyor.

15 Aralık 2026 · [Başarılı Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49636145649) · [Test edilen kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/3ca031d346192e8b8754214b0e39503f69ad0aa9/asd) · [Ana rapor](RAPOR.md)

[Ortam ve F](kanit/49636145649-F.txt) · [G](kanit/49636145649-G.txt) · [H](kanit/49636145649-H.txt) · [I](kanit/49636145649-I.txt) · [Kombinasyon hesabı](kanit/h-sinir.txt)

## Neyi ölçtük?

Windows Server 2025 Datacenter 10.0.26100, windows-2025-vs2026 görüntüsü 20261207.335.1, INTEL(R) XEON(R) PLATINUM 8573C, Hyper-V Video ve Microsoft WARP kullanıldı. Windows iş akışındaki 22 adımın tümü başarılı oldu. A–E testleri tekrarlandı. F–I içinde 123 AMD derleme çağrısı tamamlandı. Üç hedefte boş cihaz kayıtları ve tekrarlar dahil 13.548 PSO girdisi işlendi. F–I kapsamındaki bu derlemelerde hiçbir girdi reddedilmedi.

Her karşılaştırmada seçiciye verilen veriyle gerçek DirectX çağrılarını yapan sentetik WARP referansı ayrı tutuldu. Her rotada 38 benzersiz tanım var. Aday dosyaları, ham tanımlar ve derleyiciye giden kayıtlar için karşılaştırma öncesinde ve sonrasında özet kontrolü yapıldı. WARP'ın boş cihazda oluşturduğu iki ek kayıt aynı çalışmada doğrulanarak değerlendirmeden çıkarıldı.

Toplam 101 rota ve aday karşılaştırmasının her birinde üç AMD hedefi kontrol edildi. Ham G tanımlarının ortak sayısı ile AMD çıktı anahtarlarının ortak sayısı karşılaştırıldı. Her ortak AMD anahtarındaki iki farklı türün değer içeriği SHA-256 ile karşılaştırıldı. Bu bir küme karşılaştırmasıdır. Her ham kaydın hangi opak AMD anahtarına dönüştüğü ayrıca izlenmedi.

Kapsam, bir rotanın isteklerinin kaçının önceden üretilen kümede bulunduğunu gösterir. Gerçek sürücü isabet oranı değildir. Bir kaydın ilk kez ne kadar takılmaya yol açacağı, kaç kere istendiği ve yükün kare süresine etkisi ölçülmedi.

## F · Başlangıç önbelleğinde hangi bilgi eksik?

[Önceki deney](ASAMA-4.md) verilen kayıtları doğru çevirme sorusunu sınamıştı. Bu çalışmada kasıtlı olarak eksik bir başlangıç kümesi kullandık. Sekiz vertex shader ve sekiz pixel shader ürettik. Başlangıçta bunlardan altı eş ve her eşe ait iki grafik durumu biliniyor. İki vertex ve iki pixel shader’ın kodu yerel katalogda mevcut, ancak eşleri kayıtlarda yok. Her shader çifti için dört ikili seçimden oluşan 16 durum var. Renk biçimi, MSAA, alfa karıştırma ve derinlik ayarlarını değiştirip geri kalanını sabit tuttuk.

Tüm shader’lar bu deneyde ortak bir gömülü kök imzası ve aynı giriş düzenini kullanıyor. Kök imzaları farklı olan shader’ların birlikte çalışabilirliği bu deneyin dışında kaldı. [Seçici](f_select.py) yalnızca sentetik v28 verisini, sırası karıştırılabilen yerel shader kitaplığını, derleme kimliğini, aday sınırını ve varsa doğrulanan profili alıyor. Shader dosya adları, hangi VS ile PS’nin eş olduğu, rota veya test tohumu verilmedi. PS eşlerini bağımsız bir permütasyonla değiştirdik.

### Başlangıç verisi ve ayrı profilden öğrenilenler

1. S12 yalnızca dosyadaki 12 tanımı alıyor.
2. N24–N96 bilinen altı çiftteki durumları genişletiyor. Her çifte sırayla aday veriyor. Önce en az sayıda ayarı değişenleri, eşitlikte de mevcut kayıtlara toplam uzaklığı en düşük olanları seçiyor. Eşit kalan durumlar için sabit bir özet kullanılıyor. N96 bu altı çiftin 16 durumunun tamamı.
3. Ayrı bir sentetik WARP oturumunda 26 PSO oluşturduk. Bunların altısı dosyadakilerle ortak. C++ programı `CreateGraphicsPipelineState` başarılı olduktan sonra çağrıya verdiği tanımı 764 baytlık G gövdesinde kaydediyor. [Profil kodu](f_recipe.py) gövdeleri tekilleştirip sıralıyor. Profilin içine shader veya kök imzasının baytları girmiyor. Kimlikler ve sabit durum alanları giriyor. Bu deneyde eğitim oturumunu laboratuvarda ürettik. Gerçek oyunlar için böyle bir profil mevcut varsayılmıyor.
4. T26 yalnız bu profili kullanıyor. U32, dosya ve profil birleşimindeki 32 ayrı tanımı kullanıyor. U40–U128 aynı birleşimi yeni durumlarla genişletiyor. U128 profilin tarif ettiği sekiz çift için tüm durumları içeriyor.
5. P40 ve P104 sırasıyla N32 ve N96’nın her kaydını koruyor. Yalnız yeni çiftlerden doğrulanmış sekiz tanım ekleniyor. Sekiz kayıt için yeterli yer yoksa temel kümeyi aynen bırakıyor. Sınır 39 olduğunda çıktı N32 ile bayt bayt aynıydı. Bu koruma yalnızca **aday kümesi** için geçerli. Bellek, açılış süresi veya oyun akıcılığı konusunda güvence sağlamaz.

T26 profilinin boyutu 19.940 bayt. 26 tanımın tümü yerel shader’larla tekrar oluşturuldu. Her AMD hedefinde aynı 26 anahtar ve 52 değer elde edildi. Bu, aktarım kontrolü. Yeni bir sahneyi tahmin etme başarısı ayrı ölçüldü.

Profilin başlığında biçim sürümü ve sentetik derleme özeti var. Derleme özeti tüm yerel shader’lar, aşama türleri, imzaları ve test kimliğine bağlı. SHA-1 yalnızca eski kayıt biçiminin başvuru alanında kullanılıyor. SHA-256 bütünlüğü kontrol ediyor. Başka bir kanaldan doğrulanmış profil özeti bulunduğunu varsaydık. Sayısal imza, güvenilir dağıtım kanalı veya oyun kimliği çözümü geliştirilmedi. Testler bozuk ve eksik girdiler, yanlış shader, farklı derleme, tekrarlı kayıt, farklı kök imzası ve yetersiz bütçe dahil 19 biçim ve 10 seçim hatasını reddetti. Profil kabul edilmezse otomatik kurulum yapacak bir kod yok.

### Aday seçiminde kullanılmayan rotalar

Her rotada 38 benzersiz tanım var. Bilinen 12’ye, altı bilinen çiftten 18 ve iki yeni çiftten 8 tanım ekleniyor. İlk 14 aday grubunun tüm PSDB’leri üretildikten sonra ham teklifler, derleyici girdileri ve dosya özetleri sabitlendi. Ardından Windows çalışma numarasından test tohumu türetilerek dört rota üretildi. Bu denetim, test programını seçicinin girdilerinden ayırıyor. Ticari bir oyunda deneme yapılmadı.

- **Yakın** rotada bilinen çiftlerin yeni durumları, verilen ayarlardan yalnızca bir bit farklı. Ayrı profil de yakın durumlardan örnek alıyor.
- **Uzak** rotada bilinen çiftlerin ek durumları en az iki bit farklı. Yakın ve uzak rotanın yalnızca başlangıçtaki 12 durumu ortak.
- **Rastgele** rota kalan durumlardan eşit olasılıkla örnek alıyor.
- **Eşler değişti** rotası rastgele rotanın durumlarını koruyor. Başlangıç dosyasına girmeyen iki PS’nin yerini değiştiriyor.

Tablolardaki sayılar sentetik rotanın gerektirdiği 38 ayrı kaydın kaçının karşılandığıdır. Günlükteki `first8` rastgele sıralanmış ilk sekiz ayrı çağrıya bakar. Kare süreleri ve kullanım sıklığı ölçülmedi.

| Deney | Yakın | Uzak | Rastgele | Eşler değişti |
|---|---:|---:|---:|---:|
| S12 | 12 | 12 | 12 | 12 |
| N32 | 20 | 12 | 13 | 13 |
| T26 | 13 | 9 | 9 | 8 |
| U32 | 19 | 15 | 15 | 14 |
| N96 | 30 | 30 | 30 | 30 |
| U96 | 35 | 26 | 28 | 23 |
| P104 | 30 | 33 | 31 | 30 |
| U128 | 38 | 38 | 38 | 30 |

### 1.024 farklı örnekte sınama

[F senaryo üreticisi](f_scenarios.py) gerçek derleme testine ek olarak her dağılımda 1.024 farklı başlangıç kümesi, eğitim profili ve rota oluşturdu. Bu bölüm yalnız küme hesabıdır. HLSL derlemesi veya WARP ölçümü sayılmıyor. Tohumlar Windows sınama rotalarından farklı. Aşağıdaki sayılar 38 üzerinden ortalama eşleşmeler.

| Yöntem | Yakın | Uzak | Rastgele | Eşler değişti |
|---|---:|---:|---:|---:|
| N32 | 21,145 | 12,000 | 16,282 | 16,282 |
| U32 | 19,551 | 14,034 | 16,534 | 14,553 |
| N96 | 30,000 | 30,000 | 30,000 | 30,000 |
| U96 | 35,286 | 26,966 | 31,001 | 24,951 |
| P104 | 32,027 | 32,034 | 31,981 | 30,000 |
| U128 | 38,000 | 38,000 | 38,000 | 30,000 |

U96 aynı bütçedeki N96’ya göre yakın dağılımda 1.022 örnekte daha iyi, eş değiştiğinde 1.023 örnekte daha kötü çıktı. P104 önce N96’yı aynen tuttuğu için gerilemedi. Ek sekiz kayıt eşler değişince hiçbir fayda sağlamadı. Benzer biçimde P40, N32’yi hep korudu. Ancak aynı bütçeyi kullanan N40, yakın dağılımda P40’tan 755 kez daha iyi sonuç verdi. Ek kayıt maliyeti ile gerilememe koşulunu ayrı değerlendirmek gerekiyor.

## G · Profil olmadan yereldeki shader’ları eşleştirme

[DXC yansıma denetimi](e_reflect.h) aşama, gömülü kök imzası, girdi düzeni, etkin anlamsal adlar, kayıt konumları, bileşen maskeleri ve çıktı hedefini sınadı. Sekiz VS ile sekiz PS arasında 64 eşin tümü bu özel veri kümesinde uyumluydu. COLOR0 yerine NORMAL0 bekleyen kontrol shader’ı sekiz kez reddedildi. Bu denetim bir çiftin gerçekten birlikte kullanılacağını göstermez.

[G seçicisi](g_select.py) altı bilinen çiftin 96 durumunu tutuyor. Başlangıç dosyasında bulunmayan iki VS ve iki PS arasındaki dört olası eşe sırasıyla ikişer, sekizer veya on altışar durum ekliyor. Bu işlemde eğitim profili kullanılmadı. Dört eşten az kapasite tanındığında ve 99 kayıtlık sınırda temel 96 aday aynen korundu. Geçerli bağlantı kanıtı bulunmadığında genişletme reddedildi. Aşağıda her sütunun referansı 38 kayıt.

| Deney | Yeni eşler | Eşler değişti | PS yeniden kullanıldı |
|---|---:|---:|---:|
| N96 | 30 | 30 | 30 |
| G104 | 31 | 32 | 30 |
| G128 | 34 | 35 | 30 |
| G160 | 38 | 38 | 30 |

Yeni VS ile hiç kullanılmamış PS’leri eşleştirmek, iki aşama da başlangıç dosyasında yoksa bu dar örnekte yeterli. Bir materyal yeni bir VS ile daha önce görülen bir PS’yi kullanırsa G160 sekiz ek tanımı kaçırıyor. 160 adayın 38’i eşleştiğinde dahi o rotada gereksiz 122 aday var.

## H · Aynı aday sayısında dağıtım farkı

SCSKiller’ın [Unreal okuyucusu](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/src/SCSKiller.Core/Unreal/UnrealReader.cs#L665-L676) aşamaları shader haritaları içinde grupluyor. [Planlayıcı](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/src/SCSKiller.Core/Planning/Planner.cs#L10-L20) imzaları bağlanabilen aşamalar için grup içi ve bazı gruplar arası eşleri değerlendiriyor. H bu fikirden yararlanıyor. Buradaki iki grup etiketi tamamen sentetik. Gerçek shader haritası okumadık. Hiçbir oyun arşivi kullanılmadı.

- **Eşit 160** bilinen 96 durumu tutuyor. İki yeni VS’nin sekiz PS ile 16 olası eşine dörder durum veriyor.
- **Gruplu 160** aynı toplamda grup içindeki eşlere altışar, dışındakilere ikişer durum veriyor. Ters kontrol bu tercihi değiştiriyor.
- **Eşit 184** önce G160’ı eksiksiz tutuyor. İki yeni VS ve bilinen altı PS arasındaki 12 eşe ikişer durum ekliyor. Gruplu 184, aynı ek bütçeyi grup içi üçer ve dışı birer olarak ayırıyor.

Aşağıdaki ortalamalar [H senaryo üreticisinin](phase8.py) ayrı bir tohum aralığında yaptığı 1.024 küme denemesinin sonucudur. Yeniden kullanım sütunları yeni VS ile daha önce kullanılan PS’nin birleşmesini ifade ediyor.

| Aday politikası | Yeni VS ve yeni PS | Aynı gruptan | Başka gruptan | Grup bağımsız |
|---|---:|---:|---:|---:|
| G160 | 38,000 | 30,000 | 30,000 | 30,000 |
| Eşit 160 | 31,960 | 32,021 | 32,006 | 32,037 |
| Gruplu 160 | 32,042 | 32,982 | 31,010 | 32,002 |
| Ters 160 | 31,966 | 31,022 | 32,968 | 32,002 |
| Eşit 184 | 38,000 | 31,022 | 31,010 | 31,013 |
| Gruplu 184 | 38,000 | 31,536 | 30,521 | 31,034 |

Gruptan bağımsız koşulda 160 adayla grup tercihinin ortalama etkisi −0,035 kayıt oldu. Önceki G160 durumlarını tutmak için 24 ek kayıt ayrıldığında, yeniden kullanım rotalarında eşit dağıtım ortalama yaklaşık bir yeni eşleşme kazandırdı. Bu oranların gerçek oyunlarda tekrarlanacağını bilmiyoruz.

Windows'taki ayrı sınama rotasında görülen sonuçlar aşağıda. Günlükte flat eşit dağıtımı, hint grup tercihini ve flip ters grup tercihini gösteriyor.

| Deney | Yeni eşler | Aynı grup | Başka grup | Grup bağımsız |
|---|---:|---:|---:|---:|
| G160 | 38 | 30 | 30 | 30 |
| flat160 | 34 | 32 | 34 | 31 |
| hint160 | 31 | 33 | 32 | 33 |
| flip160 | 36 | 31 | 35 | 30 |
| flat184 | 38 | 31 | 32 | 30 |
| hint184 | 38 | 31 | 32 | 30 |

## I · Hangi koşulda tam kapsam garanti edilebilir?

[Sayısal sınır kontrolü](kanit/h-sinir.txt) yalnızca sekiz VS, sekiz PS ve 16 durumdan oluşan bu laboratuvara ait. Girdi düzeni, kök imzası ve bağlantı koşulları daha önce doğrulananlarla sabit. Başlangıçta bilinen altı çiftin 96 durumunu tutuyoruz. İki yeni VS’nin farklı iki PS seçebildiği ve her birinin 16 durumdan dördünü gerektirdiği bir alt problem kurduk. Yalnız bu alt problemde 8 × 7 × C(16,4)² = 185.494.400 farklı seçim var. Bu sayı formülle hesaplandı. Bu kadar oyun rotası çalıştırılmadı.

184 adayla 96 durum tutulduğunda geriye 88 aday kalıyor. Bir çiftte dört durumun herhangi birinden en az birini yakalamayı garanti etmek için 13 durum hazır olmalı. 88 kayıt en fazla altı çifti bu eşiğe çıkarır. Bu yüzden her yeni VS için en az iki PS seçeneğinde en az dört durum açık kalır. İki farklı PS seçip her birinde bu dört açığı kullanmak mümkün. Veri olmadan belirli bir rotada sekiz yeni durumun tümünü kaçırmak hâlâ mümkün.

Olası eşleri genişlettikçe üç farklı aday sayısına ulaşıyoruz.

- **I352** bilinen altı çiftin 96 durumuna, iki yeni VS’nin sekiz PS ile tüm 256 durumunu ekliyor.
- **I544** altı bilinen VS ile iki yeni PS’nin 192 durumunu da ekliyor.
- **I1024** bilinen altı VS ile bilinen altı PS’nin başlangıç dosyasında olmayan 30 eşini de kapsıyor. 480 kayıt daha ekleniyor. Böylece 8 × 8 × 16 olasılığın tamamı var.

Bu üç sayı, üretim kurucusuna önerilen aday sınırları değildir. [Stres deneyi](phase9.py) yalnız bu sayıları kabul eden özel bir komut kullandı. Normal B/G okuyucusunun 192 kayıtlık sınırı korunuyor. İlk 30 hedef sabit. Kalan sekiz tanımın eş türü değişiyor. Her sütunda 38 hedef var.

| Deney | Yeni VS, bilinen PS | Bilinen VS, yeni PS | İkisi de biliniyor, eşleşme yeni |
|---|---:|---:|---:|
| I352 | 38 | 30 | 30 |
| I544 | 38 | 38 | 30 |
| I1024 | 38 | 38 | 38 |

İlk durumda 352 aday hedeflerin tümünü karşıladı ve 314 aday kullanılmadı. İkincide 544 adayla 506, üçüncüde 1.024 adayla 986 ek kayıt oluştu. Bu sayılar yalnız ilgili rotada kullanılmayan kayıtları gösteriyor. Başka bir rota bu kayıtları gerektirebilir.

## Boyut ve süre

Hedef hücreleri PSDB baytı ve o çağrının saniye cinsinden süresini gösteriyor. Her sayı son CI çalışmasından tek bir gözlem. Süreye AMD derleyici işleminin başlatılması dahil. SODB oluşturma, shader çıkarma, tüm kurulum, oyun yükleme veya kare çizme süresi bu tabloda yok. Aşağıdaki kümelerde girdi sayısı ile benzersiz derlenmiş anahtar sayısı eşleşti.

| Deney | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|
| S12 | 479.232 | 151.552 / 0,1059 | 159.744 / 0,1108 | 176.128 / 0,1270 |
| U32 | 503.808 | 315.392 / 0,1243 | 335.872 / 0,1266 | 380.928 / 0,1621 |
| N96 | 495.616 | 839.680 / 0,1587 | 897.024 / 0,1677 | 1.036.288 / 0,1941 |
| P104 | 516.096 | 905.216 / 0,1726 | 966.656 / 0,1658 | 1.118.208 / 0,2034 |
| U128 | 520.192 | 1.110.016 / 0,1885 | 1.187.840 / 0,1931 | 1.372.160 / 0,2228 |
| G160 | 532.480 | 1.372.160 / 0,2257 | 1.466.368 / 0,2225 | 1.699.840 / 0,2556 |
| hint184 | 552.960 | 1.576.960 / 0,2151 | 1.687.552 / 0,2195 | 1.953.792 / 0,2715 |
| I352 | 598.016 | 2.985.984 / 0,3370 | 3.194.880 / 0,3262 | 3.706.880 / 0,4005 |
| I544 | 651.264 | 4.603.904 / 0,4686 | 4.915.200 / 0,4897 | 5.709.824 / 0,5633 |
| I1024 | 782.336 | 8.601.600 / 0,8416 | 9.195.520 / 0,8391 | 10.690.560 / 0,9597 |

RDNA 4 hedefinde 544 adaydan 1.024 adaya çıkınca derleyici 3.997.696 bayt daha büyük PSDB üretti. İki çağrının süre farkı 0,3730 saniyeydi. Bu 480 aday, üçüncü rotada eksik sekiz kaydı tamamladı. İlk iki rotada ek eşleşme sağlamadı. Üçüncü rotada kullanılmayan 986 adayın tek başına maliyetini ölçmedik. Süre farkı tek çalışmadan geldiği için oyun boyutuna göre bir kurulum süresi tahmini yapmıyoruz.

## Ürün açısından karar

1. **Doğrulanmış kayıtlar önce gelmeli.** İleride yalnız sınırlı ek süre ayrılabiliyorsa, ek profildeki öneriler temel PSO’ları listeden düşürmemeli. Bu laboratuvarda mevcut adaylar korunarak yeni çiftler eklenebildi.
2. **Tüm kombinasyonları varsayılan olarak derlemeyi önermiyorum.** Bir eşin bağlanabilir olması kullanılacağı anlamına gelmiyor. Özellikle gerçek oyunlarda durum ve shader sayısı, uygun eş sayısı, gerekli verilerin erişilebilirliği, ayar profili ile bellek ve zaman maliyeti bilinmiyor. Burada şifreli içerik veya oyun arşivi açılmadı.
3. **Bir sonraki karar için sürücünün gerçekten önbelleği kullandığı gösterilmeli.** Aynı AMD donanımı, sürücü ve soğuk önbellek koşullarında ayrı süreçlerde devre dışı ve etkin durumlar karşılaştırılmalı. Yalnız sentetik karşılaştırmada bile PSDB kullanım sayısı ile ilk PSO oluşturma süreleri ayrı ölçülmeli. Gerçek oyun için aynı rotada kare süresi dağılımı, uzun kareler ve yükleme süresi gerekiyor. Bu ölçümler yapılmadı.
4. **Kullanıcı kiti hazırlanmadı.** Lemmylevni 2.1.9’a, kurucuya, gecikme ayarlarına veya diğer ürün özelliklerine müdahale edilmedi. Kurulumda tek bekleme, sürücü güncellemesinden sonra yeniden kullanabilme, RX 9070 XT üzerinde isabet, FPS ve takılma etkisi bilinmiyor.

## Tekrarlanabilirlik

[Araştırma iş akışı](../.github/workflows/asd.yml) yalnızca `arastirma/asd` dalındaki kod değişikliklerinde çalışıyor. Önceki A–E adımlarını izleyerek aynı geçici dizinde `phase6.py`, `phase7.py`, `phase8.py` ve `phase9.py` çalışıyor. Dosya adları, tam komutlar, parametreler, derleyici çıkışları, süreler ve SHA-256 özetleri üstteki kayıtlarda. Günlüklerde F ve sonraki deneylerde de ortak [derleyici yordamı](phase4.py) nedeniyle `D BUILD` satırı görülür. Aynı türdeki başarılı ham kayıt doğrulama satırları sayıyla özetlendi.

[NOTICE](NOTICE) ve [ana rapor](RAPOR.md) sabit kaynaklar, sürümler ve lisans koşullarını içeriyor. F–I yeni dış ikili veya paket getirmedi. Microsoft.Direct3D.D3D12 1.621.0, AMD.ASDCompilerPlugin 32.0.32029.2010 ve 32.0.21045.29003 önceki SHA-256 değerleriyle doğrulandı. AMD hedefleri NAVI48, NAVI31 ve NAVI21. SCSKiller 1.4.10 kaynak commit’i `70aa79d9222f8a2c659872a5df1ff519d2ae9674`. Yeni deneylerde özgün shader’lar ve şema uyumluluğu için bağımsız yazılmış laboratuvar kodu kullanıldı. Kaynak oyun, shader baytları, ikililer veya veritabanları depoya ya da indirilebilir CI çıktısına eklenmedi.
