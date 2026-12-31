# Neverball 1.6.0 üzerinde D16

Bu klasördeki açık geliştirme deneyleri yayın veya kabul oluşturmuyor. Oyunun kişisel kurulumuna yazılmaz. Linux ölçümleri özel bir Xvfb ekranında, Mesa llvmpipe ve sesi kapalı bağımsız Neverball sürecinde yapıldı. F3 gerçek pencerenin SDL olay kuyruğuna gönderildi. Oyundaki sunum, fizik ve hareket gerçek. Kullanıcı ile etkileşim, fiziksel ekran ve ekran kartı ölçümü açık.

## Görüntü ve koordinat zinciri

- `wire_geo.py` yalıtılmış kaynak ağacında, oyun interpolasyonundan sonraki çizime bağlanır. `geo_begin` ana oyun görünümünü başlatır. Yansıyan dünya çizimini dışarıda bırakır. Pozitif yönlü ana sahnede seviyeye 1, topa 2, toplanabilir eşyalara 3 ve üzeri grup verir. Yalnız birincil üçgen dizinleri yeniden çizilir. VBO ile grup çifti önceki sunumun pozunu seçer. Bir fizik adımı ile bir sunum bire bir eşlenmez.
- `geometry.h` aynı üçgen, model-görüş ve izdüşüm matrislerinden ayrı tek örnekli D24 tamponuna ve RGBA32F dokusuna yazar. Görünür opak örnek için D = −Z göz, piksel hareketi V = önceki − güncel koordinat, son kanal aynı yerel noktanın önceki doğrusal derinliği. Önceki kırpma koordinatını perspektif doğru interpolasyondan sonra kendi w değerine böler. Dizi ve V için +x sağa, +y aşağıdır. GL okumasında satırlar ters çevrilir. Piksel merkezleri CPU tarafında tamsayıdır. Son kanal 0 ise önceki izdüşüm yoktur. D=0 ise derinlik yoktur. Sıfır hız geçerli olabilir. Önceki ekrandan çıkma ve derinlik doğrulaması ayrıca yapılır.
- Tek kare geometri geçmişi `nr_present` içinde, sunum çağrısı sonrasında değişir. Önceki renk tutulmaz. Boyut değişimi, F3, menü ve aralık geçersizleştirmesi uygulanır. `SDL_GL_SwapWindow` fiziksel görüntü teslimini doğrulamaz. MSAA kabul edilmez. Yarı saydam top ve kırpılmış yüzey ölçüme dahil edilmez. `orange` top opak hareket kontrolüdür. `basic-ball` ile karışık örtüşme geçersizliği de sınanır.
- `nr_scene` oyun dünyasından X alır. Öğrenilmiş ağ aynı çözünürlükte, HUD öncesi Y üretir. HUD sonrası Z ile takas sonrası ön tampon P karşılaştırılır. Tanı dışı oynanışta görüntü geri okunmaz. Normal oyunda ikinci ışık açık kalır. Tek ışık yalnız özel karşılaştırma yolunda seçilir. X ile yeniden çizimler, hedef tekrarları ve kamera durumu karşılaştırılır. T ve L kontrollü iki kat örnekli açık oyun referanslarıdır. Silver ölçümü sağlamazlar.
- Dört kanal için iki tam doku 32 bayt/piksel, D24 için 3 ya da yaygın hizalamada 4, RGBA8 X için 4 bayt/piksel gerekir. Yaklaşık 39–40 bayt/piksel, sürücü ve ara kaynaklar hariçtir. Tanıda ayrıca 4 bayt/piksel etiket vardır. İki 8192 kapasiteli poz dizisi toplam 2.228.224 CPU baytı tutar. Bu hesaplar fiziksel VRAM sonucu sağlamaz.
- Son dünya derinliği tanı amacıyla varsayılan tampondan bağımsız okunur. `gprobe.py` FP64 ters izdüşüm ve kayıtlı pozlarla aynı yerel köşeyi önceki kareye taşır. Sıfır vektör, ters işaret, eksen takası, sabit yön, bir sunum gecikme ve UV birim hatası ayrıca ölçülür. Tanıda gölge ve malzeme görünürlüğü aynı pozda çizimi çıkararak sınanır. Işın, parçacık, ekrana dönük yüzey, karışık saydamlık, hareketli gölge ve geçiş solması için tam yüzey güvencesi yoktur. Oyun aynayı ana dünyanın öncesinde ayrı çizer. Bu sınırda saptanan hatalar aşağıda kayıtlıdır.

## Sabit model ve bağımsız yeniden üretme

Linux için G2'nin yalıtılmış Neverball SDK'sı, önceden sabitlenmiş paketler, Xvfb, Xauthority araçları, Mesa, C/C++ derleyicisi ve eğitim çözümleyicileri gerekir. Komutlar `g2` içinden, yerel araştırma ortamının Python'u ile çalışır. `.work/geometry_motion/game` klasörü ayrılmış geçici alandır. Çıktı tanıları aynı adın üzerine yazılmaz. Ayrı çalıştırmalar için yeni bir çıktı etiketi seçin.

```bash
L=s32/next/pixel/geometry_motion/live
M=s32/next/pixel/geometry_motion/models/D16.lnr
python3 -B "$L/unified.py" "$M" MyRun both
python3 -B "$L/unified.py" "$M" MyClean live --clean
python3 -B "$L/unified.py" "$M" MyRun 1080
python3 -B "$L/unified.py" "$M" MyRun 1440
python3 -B "$L/transitions.py" "$M" MyEvents
python3 -B "$L/objects.py" "$M" MyObjects
python3 -B "$L/objects.py" "$M" MyRotate --rotate
python3 -B "$L/stone.py" "$M" MyStone
python3 -B -m unittest discover -s "$L"
```

`D16.json.gz` ve `D16paired.json.gz` aynı Linux kurulumunun günlükleridir. `check_game.assess` aynı model, shader, CPU kodu, paket, sunum sırası, sabit 30 eş ve görüntü farklarını tekrar hesaplar. `D16clean` ayrı temiz derlemedir. Önbellekten kopyalanan değişmiş tüm çizim birimleri, özellikle `share/solid_draw.o`, yeniden derlenir. Temiz ve önbellekli kurulum tanımları ayrıdır. İki derlemede oyun, CPU ve model dosyalarının SHA-256 değerleri bire bir örtüştü. İlk derlemedeki C++ kapsam ve sayaç tanım hataları düzeltildi. Kurulum kilidi tutulurken iki paralel başlatma reddedildi. Kilit boşaldığında yeniden denendi.

Windows araştırma arşivi `D16-win.zip` için yönerge `KULLANIM.md`. Arşivde oyun, ekran görüntüsü, kurulum verisi ve çalıştırılabilir dosya yoktur. Windows'a özgü ikili standart giriş ve çıkış ayarı dışında CPU referansı aynıdır. Model, GLSL ve sabit kimlik Linux ile eşleşir. `D16-checked.json` yerel Windows x64 çapraz derleme, ayrıca Linux PowerShell Core sözdizimi, ayrık kurulum ve yedi olumsuz vaka kaydıdır. PowerShell 5.1, Windows, fiziksel kare hızı ve uzun koşular açık. Tekrar üretmek için yeni çıktı adı kullanın. `cross.sh` daha önce G2 ve S32 için hazırlanmış yerel Zig, SDL ve PowerShell ortamını kullanır.

```bash
W=.work/geometry_motion/game
python3 -B "$L/pack.py" "$M" D16 "$W/rebuild-win.zip" > "$W/rebuild-zip.json"
bash "$L/cross.sh" rebuild
```

## Deney günlüğü

- D05 ilk deneydeki karşılaştırma ve olağan oyun ayrı ikililerdi. Climb sırasında artmayan fizik sayacı nedeniyle üç seri reddedildi. Aynı kurulumla, tek çekirdeğe bağlanmış tekrarda altı ardışık sunumun tümü geçerli oldu. D16'da aynı ikiliyle 30 karşılaştırma karesinin hepsi elde edildi. D16'da 168 oyun karesi, 150 açık, 18 kapalı, 3 F3 ve 0 kaçırılmış uygulama görüldü. Aktif ve eşli örnekler arasında en az 9917 merkez pikseli değişti. CPU ile en büyük ayrım bir renk kodu. Ayrı 1080p ve 1440p tam görüntü tanısında 274678 ve 428784 merkez pikseli değişti. Bunlar hız koşusu değildir.
- Karşılaştırma eşiği +0,001. Tek ışık T farkı +0,0004843. L +0,0070271 ve normal T için X'e göre +0,0069411, F'ye göre +0,0072377. Sonuç KALDI. Ana panelde en az 64 destekli mermer bölgesi yoktu. Ayrı `stone.py` gelişiminde eğitim dışı Museum'da 3 karenin 52829 mermer pikseli doğrulandı. Kare başına doğrusal RGB mutlak hatalarının ortalaması X için 0,00461049, P07m için 0,00834875, D16 için 0,00936506 oldu. Spiralup hareketinde aynı sıra 0,00485342, 0,01170808, 0,00946725 oldu. City'nin cilalı taşında iki karede D tamamen boş ve bir karede D için 1133, V için 1120 aykırı piksel var. City'yi geçerli tam D/V örneği saymadık.
- `objects.py` düz seviye VBO'sunu dünya hareketi olarak varsaymaz. Dünyanın cisimler öncesi dönüşümünü ayrıca okur. Centrifuge 24. sunumda geçerli hareket için 26317 statik, 1625 kayan, 103 dönen yüzey ve 1551 top pikseli vardı. Yalnız kamera ile en kötü yüzey p95 hataları sırasıyla 0,00017 / 6,811 / 17,552 / 41,062 piksel oldu. Tam dönüşümlerle FP64 karşılaştırması tüm görüntüde p95 0,000169 ve en büyük 0,001736 piksel. Geometri açıkken renk yolu atlanan opak Easy'de X, iki yeniden çizim ve Y aynı. Varsayılan yarı saydam topun alanında top D verisi alınmadı. Inferno ilk denemesinde birinci VBO önceki görüşte yoktu. Kayıtçı iki sunumda da bulunan seviye VBO'su ile düzeltildi ve dört sahne tekrarlandı.
- `D16events` 38 oyun sunumunda 320×180 → 400×225 → 320×180, duraklatma, dönüş ve yeniden başlama deneyidir. 7 durum değişikliği, sıfır kaçırma ve yedi seçili karede doğru ön tampon gözlendi. Gerçek odağın pencere yöneticisinde kaybı ile aygıt kaybı sınanmadı.
- `D16rotate` Bumperoo'da aynanın arkasından sızan 230 derinlik ve 230 hareket aykırılığı gösterdi. İlk piksel [0,122], en büyük uç nokta hatası 2,165 piksel. Düşük p95 bu hatayı gizleyebiliyor. Ayrı `mirror.py` ve `mirror_scan.py` son ayna geometrisini geçersiz yüzey olarak tamponda tutar. Aynı sahne içinde özgün D/V ve yeni D/V ayrı hedeflerde tutulur. Ağa yalnız düzeltilmiş hedef beslenir. Aynı zamanda iki geometri yolu çalıştığı için hız adayı olarak kullanılamaz. D16 ve Windows kaynak paketine bu ek deney dahil edilmedi.
- İlk dört ayna denemesinde fazladan aykırılık görülmedi. Aynı tanı kurulumuyla `D16mirrorScan` içinde Bumperoo 18 / 34 / 52 sunumlarında sırasıyla 39 / 70 / 3 hatalı örnek giderildi. Kalan yüzeylerin D/V değerleri değişmedi. City ve Ramps'te bu taramada iki yolun değerleri aynıydı. City'nin 18. sunumunda tek derinlik pikseli kaldı. Aynanın gerisinden hatalı bir yüzey seçmemek ve yeterli yüzey bilgisi elde etmek ayrı sorunlardır.

```bash
python3 -B "$L/mirror.py" "$M" MyMirror
python3 -B "$L/mirror_scan.py" "$M" MyMirrorScan
python3 -B "$L/mirror_scan.py" "$M" MyMirrorEffect --effect
```

## Kısa yazılım maliyeti

İzole Xvfb ve llvmpipe, tek iş parçacığı ve bir CPU çekirdeği. Başka eğitim veya ağır iş çalıştırılmadı. Aynı ikili içinde kayıtlı taban yolunda model kurulumu atlandı. Kapalı modda model kuruldu ama F3 kapalıydı. D/V modunda üçgen ve geometri çizimi açık, renk süzgeci kapalıydı. Tam yolda ikisi de açıktı. Bu dört koşuda GL zaman sorgusu ve ekran okuma yoktur. Geometriyi kapsayan sunum aralıkları kaydedildi. 320 için ek tam yol zaman sorguları yalnız ayrıştırma tanısıdır. Birkaç on nanosaniyelik yazılım sayaçları gerçek ekran kartı aşama süresi olarak yorumlanamaz.

| Çözünürlük | Aralık | Taban | Kapalı | D/V | Tam |
|---|---|---|---|---|---|
| 320×180 | İlk 12 sonrası 83 | 75,13 | 81,40 | 54,25 | 15,25 |
| 1920×1080 | 3 | 5,16 | 6,45 | 4,66 | 0,255 |
| 2560×1440 | 3 | 4,27 | 3,56 | 3,49 | 0,160 |

Tabloda yalnız ilerleyen fizik aralığı sayısı toplam geçen saniyeye bölündü. 320 kapalıda 9 tekrar, diğer üçünde sıfır tekrar vardı. 320 kapalı / tam ilerleyen aralık p99 16,976 / 319,512 ms, %1 düşük 55,369 / 2,661. Kısa seride %1 tek örnektir. Yüksek çözünürlükte tam yol sayaçları 0,15,15,15 ve 0,21,21,21 olarak kaldı. Her birinde yalnız bir ilerleyen aralık vardı. Hız, p99, gecikme, takılma, %1 düşük, VRAM ve uzun oturum kabulünü bu kayıtlar sağlamaz.

```bash
taskset -c 2 python3 -B "$L/pilot.py" "$M" MyPilot 320
taskset -c 2 python3 -B "$L/pilot.py" "$M" MyPilotHD 1920
taskset -c 2 python3 -B "$L/pilot.py" "$M" MyPilotQHD 2560
```

### Ayna düzeltmesinin ekrana yansıması

`D16mirrorEffect` sırf vektör denetimine ek olarak aynı X, aynı D16, aynı önceki pozla iki CPU çıktısı hesaplar. Ağın ekrana gönderdiği düzeltmeli sonuç Y ile kıyaslanır. Bumperoo 18 / 34 / 52 sunumlarında 6 / 0 / 201 aykırı derinlik ve hareket örneği sıfıra indi. İki CPU sonucunun sRGB8 ayrımı HUD sonrasında 303 pikselde görünür kaldı. Bunlardan 166'sında düzeltmeli CPU kodu ekrandakine bire bir eşit, eski yolun hatası bir koddan büyüktü. İlk ayırt edici örnek [205,177]. Hedef görüntüye yakınlık için bu bulgu tek başına yeterli değildir. Centrifuge'un üç eşinde D/V ve tahmin kodu değişmedi. City'nin üç sunumundan ikisinde yalnız bir geçerli D kaldı. Ek ikili aynı arşivden çalışmaz. İki tamponlu deney, D16 paketinin ölçümlerinden ayrı tutulur.
