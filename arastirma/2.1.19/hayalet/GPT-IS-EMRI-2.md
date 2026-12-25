# İş emri 2: "Hayalet izini azalt (test)" seçeneği. Yeniden sına, gerekirse düzelt, olmazsa çıkar

Depo sahibi: Mustafa. Yazılış: 25 Aralık 2026. Depo: `temelturhandestanoglu-beep/lemm-v1-`. Dal: `work/lemmylevni-2.1.19`, uç `b6de8325`.
Bu iş emri [birincisine](../mochi/GPT-IS-EMRI.md) (Mochizuki'nin yeni sürümü) ektir. Oradaki dal, CI, lisans ve dil kuralları burada da geçerli. Baştan sona uygula, ara onay isteme, yayımlama.

## 1. İstenen

Mustafa'nın sözü: "belki o ghostingi düzeltebilir, düzeltirse dursun pakette."

Sade'de karakter yer değiştirince, arkasından açılan düz zeminde birkaç kare kafa ya da kask biçiminde bir iz kalıyor. Ekstrapolasyon'da ve Gerçek geçişlerde yok. Bunu azaltan seçenek pakette var ve kapalı geliyor. Sınavda iki sınırı tutmadı, ama sonradan bakınca iki kalışın da ölçünün kendi oynaması içinde olduğu görüldü (5. bölüm).

- **Yeni sınavı geçerse** (bugünkü hâliyle ya da düzelttikten sonra) seçenek pakette kalır, yine kapalı gelir.
- **Üç adayda da geçemezse** 9. bölümdeki hazır yamayla bütünüyle çıkarırsın.
- **Gerçek NR modelini çalıştıramıyorsan** sınav yapılmış sayılmaz. O zaman seçeneğe dokunma, test paketinde kapalı kalsın, raporun ilk satırına "hayalet izi sınavı yapılmadı, ana sürümden önce yapılmalı" yaz.

## 2. Sıra

1. Önce birinci iş emri. Bu iş Mochizuki eşitlemesini bekletmesin.
2. Burada en çok **üç aday** var. Birincisi bugünkü program, hiç değiştirilmeden.
3. İki iş tek pakette teslim edilir.

## 3. İzin sebebi

Sade modeli her karede bir kez çalıştırır ve ona taklit bir geçmiş verir: önceki karenin resmi + taşınan artışlar. Yeni açılan zeminde hareket vektörü, karakterin önceki karede durduğu yere gider. Model o karakteri cevabına bir miktar geçirir (en koyu yerde −9 kod, Ekstrapolasyon'da −2,8). Bir sonraki karede ikinci geçişin dolgusu izi ters işaretle sürdürür. Öbür iki yöntemde geçmiş modelin kendi çıktısı olduğu için iz kalmaz.

## 4. Bugünkü seçenek (`b6de8325`)

Program `third_party/mochizuki/windows/shaders/renodx-fast/il.comp`, `LEMMY_SADE_GHOST` blokları. Motor `nr_renodx.cpp`, `fast_sade == 4`. INI anahtarı `MochizukiRenoFastLessGhost`.

1. **Adım 0, `hidden()`** pikselin geçen karede örtülü olup olmadığını hareket vektörlerinden bulur. Derinlik istemez, çünkü Cronos'un derinliği motora ulaşmıyor.
2. **Adım 0, `even()`** açılan dört pikselden birinde çevredeki 24 yere bakar. NR'nin geçen kare orada yaptığı değişiklik 2 koddan az ayrışıyorsa çevre denktir, 3 koddan çoksa değildir.
3. **Adım 6, `even_last()`** denk olanların payını 128×128'lik bölgelerde toplar.
4. **Adım 4, `even_here()`** çevredeki bölgelerin payı %55'i geçiyorsa geçmişe bu karenin 5×5 yumuşatılmışını ve çevredeki artışları koyar. Geçmiyorsa yayımlanan Sade'nin geçmişi **bit bit** kalır.

Seçenek kapalıyken Sade'nin iki programı yayımlanan 2.1.18'dekiyle bayt bayt aynıdır (`9ecd609f…`, `78e55fef…`). Bu hiçbir durumda değişmeyecek.

## 5. Sınavın sonucu

24 sahne, gerçek model, 640×384, güç 2,00 ve 3,00, her sahne bir kez. 11 sahnede seçenek hiç açılmadı, 10'unda iz azaldı (ortalama basamak iki güçte de düştü), 2'sinde neredeyse değişmedi, 1'inde arttı. Tam tablo: [SONUC.md](SONUC.md#sınav-ek-7-24-sahne).

| Kalan sınır | Sahne | Değer | Sınır |
|---|---|---|---|
| İz hiçbir sahnede artmaz | `r-lamba`, 2,00 | iz payı %1,15 → %1,74 | en çok +0,20 puan |
| İnce ayrıntı her sahnede en az ×0,98 | `g-duz`, 3,00, duvar | ×0,978 | ×0,98 |

Tutanlar: kask arkasındaki ton 1,135 (sınır 1,351), kenar izi 2,138 (2,836), açık duvar izi 0,130 (1,000), perdede iz %6,2 → 0,9 ve %7,2 → 1,0, titreme, öbür sahnelerin hepsi, `ghost219`.

### İki kalış da ölçünün oynaması içinde

Sınavdan sonra bu iki sahne ikişer kez daha koştu. Tek fark: ilk karenin tek bir pikselinde tek kanal bir kod oynatıldı. Model bu kadarcık farkı bütün resme yayıyor. "Kapalı", aynı programın kapısı hiç açılmayan hâlidir (`even_here()` hep `false`).

| Ölçü | | 1. koşu (sınav) | 2. koşu | 3. koşu | Ortalama |
|---|---|---:|---:|---:|---:|
| `r-lamba` 2,00, iz payı % | kapalı | 1,15 | 1,49 | 1,97 | **1,54** |
| | açık | 1,74 | 1,42 | 1,40 | **1,52** |
| `r-lamba` 3,00, iz payı % | kapalı | 1,21 | 1,13 | 1,73 | **1,36** |
| | açık | 1,26 | 1,22 | 1,55 | **1,34** |
| `g-duz` 2,00, duvarın ince ayrıntısı | açık / kapalı | ×0,988 | ×0,991 | ×0,993 | **×0,990** |
| `g-duz` 3,00, duvarın ince ayrıntısı | açık / kapalı | ×0,984 | ×0,988 | ×0,990 | **×0,987** |

- `r-lamba`'da kapalı program tek başına %1,15 ile %1,97 arasında oynuyor. Ortalama basamak üç koşuda da düşüyor (2,00'de 0,469 → 0,450 kod).
- `g-duz`'de sınavdaki ×0,978, yayımlanan programın eski bir koşusuna göreydi. Aynı motorun kapalı hâline göre üç koşu da sınırın üstünde. Kayıp gerçek ama küçük: %1 civarı, sebebi geçmişin yumuşatılması.
- **Bu sonradan bakılmış bir teşhistir. Sınavın "kaldı" sonucunu değiştirmez ve sınavın yerine geçmez.** İki sahne de artık görülmüş sahnedir. Beklenti, bugünkü programın üçer koşuluk yeni bir sınavı geçmesidir. Beklenti sonuç değildir.

## 6. Denenenler: bunları tekrar etme

| Deneme | Sonuç |
|---|---|
| Açılan yeri iki karenin derinliğinden bulmak | dört sınır kaldı; Cronos'ta derinlik yok |
| Geçmiş = bu karenin kendisi, yumuşatmadan | karakterin ince ayrıntısı iki karede bir %4-8 düşüyor |
| Yalnız renk testleri | sisli sahnede miğferin ayrıntısı %8-14 azalıyor |
| 3×3 düz çekirdek; 5×5, komşu sınırı 0,10 | `ghost219` 2,60 ve 2,05; sınır 2 |
| Her yerde açmak (`1a4c3323`) | sert dokuda iz artıyor, Mustafa istemedi |
| Yumuşak kapı, pay %55-70 arasında yarım açılıyor (`e1ccdf85`) | yarım geçmişe model güveniyor: kask arkasındaki ton 3,25, sınır 1,351 |
| Az farklı pikselde hiç sormamak (10-20 kod) | ton 1,377 |
| Aynısı, 30-45 kod | `ghost219` 2,11 |
| "Yerinde duran" geçmişi her yerde kabul etmek | mermerde ortalama basamak 2,29 → 2,76 |
| Soruyu dokuya göre seyreltmek | perdede iz +0,32 puan, `g-duz` ayrıntısı ×0,975 |
| Açılan yerde Ekstrapolasyon'un hesabı | birinci geçiş iki karede bir ölçülüyor, iz öbür karede dönüyor |
| Yalnız ikinci geçişin dolgusunu düzeltmek | izin yarısı modelin geçmişinden, kalıyor |

Sebepleri: [SONUC.md](SONUC.md) ve [ON-KAYIT.md](ON-KAYIT.md).

## 7. Nereden başla

**Birinci aday bugünkü program, değiştirilmeden.** Yeni sahneleri hazırla, 8. bölümdeki sınavı önceden yaz, `b6de8325`'i koştur. Geçerse iş biter ve kod değişmez.

Kalırsa kalan yere göre ilerle. Bunlar öneri, **hiçbiri sınanmadı**:

- **Düz duvarda ayrıntı kalırsa:** 3×3 düz çekirdek karakterin ayrıntısını iyi koruyordu (×0,990) ve yalnız karakterin kenarında renk bulaştırdığı için kaldı. Kenara yakın yerde 5×5, uzakta 3×3 denenmedi.
- **Kazanç olmayan yerde açılıyorsa:** kararı pikselde değil bölgede ver. Yayımlanan geçmiş ile önerilen geçmiş bölge genelinde az ayrılıyorsa bölge kapalı kalsın. Piksel düzeyindeki kısayol, açık bölgenin içinde karakterin geçmişini bıraktığı için tonu bozdu; bölge düzeyinde bu karışım olmaz.
- **Bir sahnede iz gerçekten artarsa:** kapının kareden kareye titremesine bak. `r-lamba`'da payın ortancası 1-6. karelerde %33-55, 7-10'da %62-82, 11'de %44. Eşiği yükseltmek bunu ayırmaz, çünkü perdeninki de %67-97. Birkaç karelik geçmişe bakan bir karar denenmedi. Araç: `lab/kapanan/nerede.py`.

Ek yük artmasın (kartta ölçüldü, 8a'ya bak): seçenek oyun resimlerinde piksel başına ortalama 3,6-21,5 doku okuması ekliyor. Kural genel olsun, sahne adına, oyuna ya da kaska özel koşul yazma.

## 8. Sınav

Mustafa'nın şartları, kendi sözleriyle: "Ghosting'i azaltmak için görüntüyü bulanıklaştırma, NR etkisini azaltma, keskinliği düşürme, genel renkleri değiştirme veya geçiş gücünü gizlice düşürme." "Bir yöntemin diğerinin oluşturduğu hatayı gizlemesini istemiyorum." "Hiçbir çözüm yeterince başarılı olmazsa bunu dürüstçe bildir."

**Sıra:** kuralı dondur, `il.comp` özetini, sahneleri ve sınırları `evidence/2.1.19/hayalet/ON-KAYIT.md`'ye yaz, commit'le (`[skip ci]`), ancak ondan sonra koştur. Sonucu ne çıkarsa çıksın yaz.

**Sahneler**
- Bugünkü 24 sahnenin hepsi görülmüş sayılır: geliştirme ve gerileme denetimi. Tarifleri `lab/hayalet_veri.py`'de (`h2`, `h4`, `h5`, `h6`). Kaynak resimler depoda yok, kendi resimlerini kullan.
- Sınav için **en az sekiz yeni sahne**: en az üçü düz ve desenli zemini birlikte içeren oyun resmi (`r-lamba` türü), en az ikisi düz duvar (`g-duz` türü), biri sis, biri kumaş, biri sert doku.
- Her sahne iki kez çizilir: karakterli ve karaktersiz, aynı kamera, aynı gren. Güç 2,00 ve 3,00, derinliksiz, en az 12 kare.
- Düzelttiğin her yeni aday için yine yeni sahneler gerekir.

**Sınırlar, hiçbiri gevşetilmez.** Karşılaştırma yayımlanan Sade iledir, yani seçenek kapalıyken oyuncunun gördüğüyle:

1. İz hiçbir sahnede artmaz: pay en çok +0,2 puan, ortalama basamak en çok +0,05 kod.
2. İzin olduğu kumaş sahnesinde pay en çok yarısı.
3. Titreme hiçbir sahnede ×1,03'ü geçmez.
4. İnce ayrıntı, duvarda ve karakterde, her sahnede en az ×0,98.
5. Ton: karakterden uzakta ortalama en çok 0,3 kod, bir sahnede en çok 0,6; karaktersiz resimde en çok 0,15.
6. Üç zorunlu Sade sınırı, seçenek açıkken: ortalama kenar izi ≤ 2,836, açık duvar izi ≤ 1,000, kask arkasındaki ton ≤ 1,351.
7. `bash tests/ghost219.sh` değişmeden geçer: en zor yer 2, uzak 1,5 kod. Bu sayıları yükseltme.
8. Seçenek kapalıyken Sade, Ekstrapolasyon ve Gerçek geçişler bayt bayt aynı.

**Seçenek açıldı mı?** Kapısı hiç açılmayan programla da koştur (`even_here()` hep `false`). Adayın çıktısı onunla bit bit aynıysa seçenek o sahnede hiçbir şey yapmamıştır; iz artmamış sayılır ve tek koşu yeter.

**Ölçünün oynaması hesaba katılır, sınır yerinde kalır.** Seçeneğin açıldığı her sahnede aday da yayımlanan Sade de **en az üçer kez** koşar: aynı sahne, her koşuda ilk karenin başka bir pikselinde tek kanal bir kod farklı (`lab/kapanan/dagilim.py`). Ortalamalar karşılaştırılır. Koşu sayısını sınavdan önce yaz, sonuca bakıp artırma.

Ölçü programı `lab/sinav_h2.py`, zorunlu sınırlar `lab/zorunlu.py`, koşturan `lab/hayalet.cpp` ve `lab/agk.sh`. Betiklerdeki `/home/claude/...` yolları benim çalışma alanımındır, kendine göre değiştir. Bir koşu yaklaşık 2,3 GB bellek ister; iki çekirdekte, iki koşu yan yana, 48 kare 6 dakika sürdü.

Modeli depoya koyma. Yazılımsal sürücü sonucunu RX 9070 XT ya da oyun sonucu gibi yazma.

## 8a. Oyunda ölçülen bedel (25 Aralık 21.31'de eklendi)

Mustafa `b6de8325` paketini Cronos'ta denedi ve seçeneği oyun sırasında açtı. [Rapor](../oyun-2026-12-25-aksam.md).

| RX 9070 XT, girdi 1705×960, Sade 3,00 | Kapalı | Açık |
|---|---|---|
| NR, ekran kartı, yaklaşık 600 karelik ortalamalar | 5,37 / 5,46 / 5,51 ms | 6,56 / 6,56 ms |
| İki gerçek kare arası | 24,3 ms | 25,3 ms |

İki şart eklendi. Görüntü sınırları olduğu gibi kalır.

1. **Bedel.** Seçenek açıkken NR, yayımlanan Sade'ye göre en çok 0,15 ms uzar. Bu, aynı oturumdaki kapalı blokların kendi oynaması ve Mustafa'nın "FPS'i düşürmeyecek" şartının karşılığı. Bugünkü program 1,1 ms uzatıyor, yani **birinci aday görüntü sınavını geçse de bu şartta kalıyor**.
   - Doku okuması bunu açıklamıyor: piksel başına ortalama 3-4,5 okuma bu çözünürlükte kartın doku hızıyla 0,1 ms'nin altında. İlk şüpheli dal ayrışması: tek piksel 480 okumaya kadar çıkıyor, aynı gruptaki pikseller onu bekliyor. Kanıtlanmadı, önce bunu ayır.
   - Denenebilecek yol: ucuz bir ilk geçiş, kuralın gerçekten sorulacağı karoları bulsun; pahalı program yalnız onlarda çalışsın (dolaylı dağıtım). Öbür karolar yayımlanan Sade programını koşar ve resim orada bit bit aynı kalır.
   - Gerçek kartın yok, bu şartı ölçemezsin. Rapora pahalı programın çalıştığı karo payını ve karo başına okuma sayısını yaz, "geçti" yazma. Son sözü Mustafa'nın günlüğündeki `NR perf per thread … gpu=` alanı söyler.
2. **Donma.** Seçenek oyun sırasında açılınca oyun 1,66 saniye dondu. `Stage::prepare_fast` hayalet programını yalnız açılışta seçenek açıksa hazırlıyor; sonradan açılınca sürücü programı ilk karede derliyor. Seçenek kalacaksa program arka planda hazırlansın, hazır olana kadar yayımlanan Sade çizsin. Sınaması: oyun sırasında açınca hiçbir kare derlemeyi beklemez.

**Mustafa'nın gözü:** izin oyunda azalıp azalmadığını henüz söylemedi. Fark görmediyse hızlandırmaya başlama, seçeneği çıkar (bölüm 9).

## 9. Karar

**Geçerse**

- Seçenek aynı adla, kapalı ve "(test)" ekiyle kalır. Açık gelmesine Mustafa oyunda denedikten sonra karar verir.
- Bugünkü program geçtiyse hiçbir dosya değişmez. Program değiştiyse `tools/renodx217.py` (üç özet) ve `tests/lemmylevni2/delta219.tsv` (iki satır) güncellenir. `ghost219`, `sade217` ve `fast_controls217` geçer. Davranış değiştiyse ipucu ve kılavuz cümlesi de değişir.

**Kalırsa**

```
git fetch origin arastirma/claude-ogrenilmis-gecis
git show origin/arastirma/claude-ogrenilmis-gecis:arastirma/2.1.19/hayalet/secenegi-sok.patch > /tmp/sok.patch
git apply --3way --index /tmp/sok.patch
```

- Yama `b6de8325` üstüne temiz uygulanıyor. Menüyü, INI anahtarını, motor kodunu, iki programı, `ghost219`'u ve kılavuz maddesini çıkarır. Bu seçenek dışında bir şeye dokunmaz.
- Yamalı ağaçta geçenler: `run.py` 36/36, `smooth_lock`, `nr_menu218`, `menu_tr210`, `menu_pages`, `fast_controls217`, `fast_warm217`, `baseline217` ve altı programın derlenmesi (dördü yayımlananla aynı). Windows derlemesi ve paket denenmedi.
- NR klasöründeki dosya sayısı 2094 yerine 2092 olur. Yama bunu `installer_test.ps1`'e yazıyor.
- Başarısız adaylar ve sebepleri `evidence/2.1.19/hayalet/SONUC.md`'de kalır.

## 10. Rapora ekle

1. Seçenek kaldı mı, çıktı mı. Bir cümlede sebebi.
2. Yeni sahnelerin tablosu: iz payı ve basamak, seçenek kapalı ve açık, iki güçte.
3. Her sınırın sonucu, tutmayanlar dahil.
4. Mustafa'nın Cronos'ta bakacağı yer: düz bir duvarın önünde karakteri sağa sola oynat, seçeneği aç ve kapat, kafanın arkasındaki ize ve NR süresine bak.
