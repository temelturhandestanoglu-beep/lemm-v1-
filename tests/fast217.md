# Fast yöntemleri için zamansal karşılaştırma

[Deney](fast217.cpp) gerçek RenoDX Vulkan aşamasını ve derlenmiş SPIR-V programlarını çalıştırır. Her yöntemde aynı [sentetik işlev](fast217.comp) her ağ çağrısında giriş renklerine doğrusal olmayan bir düzeltme ve komşuluk tabanlı kenar düzenlemesi uygular. İşlev yöntem, geçiş sırası ve geçmiş bilgisine bakmaz. Referans, aynı kareyi gerçekten iki kez bu işlevden geçiren Legacy 2 yığınıdır. Interleaved, Feedback ve Hybrid yöntemlerinin kendi geçmiş yönetimi devrededir.

Bunlar 128 × 72 SDR örnekleri ve Lavapipe yazılım yürütücüsü ile yapılan birim karşılaştırmalarıdır. Eğitilmiş model, modelin kendi zamansal geçmişi, fiziksel ekran kartı, D3D12 aktarımı ve oyun sunumu bu deneye dahil değildir. Sonuçlar oyun FPS'i, gecikme, gerçek modelin görüntü benzerliği ya da algısal kalite yüzdesi vermez.

## Yöntem

Her koşuda 12'şer karelik altı dizi var. Düz yüzey, sabit dokulu görüntü, rengi değişen hareketli nesne, ters yöne dönen kamera benzetimi, ön plandaki nesnenin arkasından açılan alan ve bildirilmiş sahne kesimi denenir. Her dizinin başında ve son dizinin ortasında geçmiş sıfırlanır. Geriye doğru piksel hareketleri RG16F, derinlik R32F olarak verilir. Nesne ve arka plan farklı derinliktedir.

- RGB MAE, her piksel ve renk kanalında aday ile Legacy 2 arasındaki mutlak farkın ortalamasıdır. Birim 8 bitlik renk basamağıdır. Düşük değer daha yakın sonuç demektir.
- Zamansal MAE, aynı ekran koordinatındaki iki ardışık karede adayın değişimi ile referansın değişimi arasındaki mutlak farkın ortalamasıdır. Geçmiş sıfırlama sınırları dışarıda bırakılır. Bu ölçüm hareket telafili değildir.
- Bir koşuda 1.990.656 renk bileşeni ve 1.797.120 zamansal fark değerlendirilir. Yeni açılan alan ayrıca bir önceki karede nesnenin örttüğü 4.576 pikselde ölçülür. Bu alt küme genel ortalamada iki kez sayılmaz.
- Fast yöntemleri için hedef iki geçiş, Edit Strength için ayar 2, Interleaved için yuva sayısı 2'dir. Diğer yöntem ayarları RenoDX varsayılanlarında kalır. Interleaved geçmiş sıfırlamasında iki, olağan karede tek ağ çağrısı yapar. 72 karede 79 çağrı oluşur. Legacy 2 aynı dizide 144 çağrı yapar. Çağrı sayısı süre ölçmez.

## Lavapipe sonuçları

| Yöntem | RGB MAE | Zamansal MAE |
|---|---:|---:|
| Legacy 1 | 9,613661 | 1,506078 |
| Interleaved 1 | 0,437552 | 0,385315 |
| Extrapolation | 5,106162 | 1,393464 |
| Feedback | 5,009889 | 1,997485 |
| Hybrid | 4,267696 | 1,755894 |
| Edit Strength | 1,204666 | 0,306222 |
| Interleaved 2, önceki shader | 0,442307 | 0,398371 |
| Interleaved 2, yeni shader | 0,340059 | 0,214671 |
| Interleaved 2, derinliksiz, önceki shader | 0,561286 | 0,484783 |
| Interleaved 2, derinliksiz, yeni shader | 0,404340 | 0,265096 |
| Interleaved 2, her karede iki yeni çağrı | 0,291252 | 0,121814 |

Önceki shader karşılaştırmasında aynı güncel C++ aşaması kullanılır. Önceki shader, `4b70075` kaynağındaki `il.comp` dosyasından derlenir. Düz, sabit ve kesimli dizilerde iki ölçüm değişmedi. Diğer üç dizide de iki hata ölçüsü düştü. Yeni açılan piksellerde RGB MAE 4,753132'den 1,186480’e, zamansal MAE 5,446168'den 1,448208’e indi. Bu alt kümede Edit Strength 1,252477 RGB ve 1,371941 zamansal hata verdi. Hızlı 2 Geçiş RGB’de daha yakın, zamansal değişimde biraz daha geride kaldı. Ayrıca derinlik dokusu olmadan, hareket vektörleri verilerek tekrarlandığında yeni açılan piksel grubunda RGB MAE 6,555580’den 1,065195’e, zamansal hata 8,291375’ten 1,342803’e indi. Genel ortalama her durumu temsil etmez.

## İkinci işlevle çapraz kontrol

İkinci işlev renk tepkisini değiştirip komşulukta keskinleştirme yerine yumuşatma uygular. İlk aday eksik artışın renk doygunluğunu 0,8 ve birinci aşamadan öngörülen kazancı 0,77 ile sınırlıyordu. Bu aday ikinci işlevde hareketli nesne RGB hatasını 0,575114’ten 0,596713’e çıkardı. Bu nedenle küçük değişimlerde renk oranını ve artış büyüklüğünü koruyan, büyük değişimlerde tepe değerine göre en fazla yüzde 35 azaltan tahmin seçildi. Aynı sahnede hata 0,459367’ye düştü. İki işlev de artık sürekli testte kullanılıyor. Seçimde kullanılan bu örnekler bağımsız bir oyun doğrulaması sağlamaz.

| İkinci işlevde yöntem | RGB MAE | Zamansal MAE |
|---|---:|---:|
| Interleaved 1 | 0,397628 | 0,375371 |
| Interleaved 2, önceki shader | 0,405557 | 0,388837 |
| Hızlı 2 Geçiş | 0,340428 | 0,268414 |
| Derinliksiz önceki shader | 0,500155 | 0,453372 |
| Derinliksiz Hızlı 2 Geçiş | 0,398710 | 0,305676 |

## Hareket vektörü kaybı

Aşağıdaki tabloda aynı örneklerle denenmiş iki geliştirme adayı karşılaştırılır. Önceki dağıtımın vektörsüz Interleaved davranışı tek çağrıya iner. Bu örnekte onun karşılığı Legacy 1 satırıdır.

| Durum | RGB MAE | Zamansal MAE |
|---|---:|---:|
| Vektör yok, ilk uzamsal tahmin | 4,679998 | 0,992470 |
| Vektör yok, Edit Strength 1,9 | 1,285669 | 0,324712 |
| Kesintili vektör, ilk uzamsal tahmin | 2,492443 | 2,927912 |
| Kesintili vektör, Edit Strength 1,9 | 0,792223 | 0,795963 |

İlk deneme Extrapolation yolunu, halo sınırlamasını ve 0,9 ince ayrıntı çarpanını kullanıyordu. Güncel test doğrudan ürünün seçtiği tahmini çalıştırır. Kesintili dizide 36 karede vektör eksiktir. Vektörün döndüğü 18 karede taze geçmiş için iki çağrı yapılır. Bu nedenle 72 karedeki toplam çağrı sayısı 96'ya çıkar. Sabit 2,0 Edit Strength ayarı da tabloda verilen 1,9 değerinden daha düşük genel hata verdi. İkinci işlevde ise 1,9 ayarı hem renk hatasında (2,055094 ve 2,234387) hem zamansal hatada (0,439362 ve 0,497345) daha iyi çıktı. İki örnekte daha yüksek olan hatayı sınırlamak için 1,9 seçildi.

## Kontroller

Her sıfırlamanın sonucunun, her kareye iki yeni çağrıyla başlayan Interleaved 2 kontrolüyle birebir eşleşmesi gerekir. İki ayrı Legacy geçişi arasında ara görüntü 8 bite yuvarlanabildiğinden kontrolün Legacy 2 ile ortalama farkı en çok bir renk basamağı kabul edilir. Önceki shader dizini verilen koşuda altı sahnenin her biri, yeni açılan alan ve tüm kareler ayrı ayrı karşılaştırılır. Derinlik verilen ve verilmeyen koşullarda gruplardan birinde bile RGB veya zamansal hata toplamı artarsa test başarısız olur.

Hareket verisi yokken Interleaved 1, Feedback ve Hybrid tek geçişle aynı RGB değerlerini üretmelidir. Extrapolation ve Edit Strength sonuçları hareket bilgisinden bağımsız kalmalıdır. Interleaved 2 için vektörsüz tahmin ile kesintili harekette alınan sonuçlar ayrıca izlenir. Bir, iki ve üç karelik kesintilerde hem bulunmayan hem bağlı olup geçersiz işaretlenen hareket dokuları sınanır. Kesintideki sonuç vektörsüz çalışmayla, dönüşteki ilk sonuç taze iki çağrıyla birebir eşleşmelidir.

İlk ön hazırlık deneyinde olağan iki yuvalı çalışma, hareketin tamamen kesilmesi, aralıklı kesilmesi ve her karede sıfırlama karşılaştırıldı. Dört dizide 2.654.208 pikselin RGB değerleri birebir aynı çıktı. O deneyde her işlev için 23 koşuda 1.656 kare, toplamda 3.312 kare işlendi. Menü durumunu belirleyen yol da her karede denetlendi. O Vulkan çalıştırmasında doğrulama ve eşzamanlama denetimi hata vermedi. Aşağıdaki genişletilmiş denemeler bu sayılara dahil değildir.

## Tekrar

Linux'ta C++20 ve `_Float16` destekleyen bir derleyici, Vulkan 1.3, en az 140 bayt push constant kapasitesi ve `glslangValidator` gerekir. Mevcut ve önceki RenoDX SPIR-V dizinleri [üretim betiğinin](../tools/build-mochizuki-renodx.py) seçenekleriyle hazırlanır. Vulkan doğrulama katmanı ve eşzamanlama denetimi açıkken kaynak ağacının kökünden çalıştırın.

```bash
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
bash tests/fast217.sh ../spv --prior-auto
```

`--prior-auto` seçeneği Git geçmişinden `4b70075` sürümünün iki Interleaved 2 gölgelendirici çeşidini derler. Ayrıca [bağımsız Black Flag karşılaştırması](../evidence/2.1.17/ac-lock.md) için `7c08ee4` sürümünün C++ çekirdeğini, RenoDX gölgelendiricilerini, yapay ağlarını ve sahnelerini kendi kaynaklarından yeniden derler. Bu seçenek için tam geçmiş ve PATH üzerinde Slang 2026.19 gerekir. Doğrudan bir dizin verilirse yalnız ilk referans karşılaştırması yapılır. İkinci parametre verilmezse önceki gölgelendiricilerle karşılaştırma atlanır. Betik Vulkan doğrulama hatası veya test başarısızlığı durumunda sıfırdan farklı çıkış kodu verir. Komut kuyruğunu okumadan önce bekleme sadece test programında yapılır.

## Geçiş gücü

Sürgü için referans Aday 2'deki `7c08ee4` gölgelendiricisidir. Varsayılan 2,00 değerinde dört dizinin bütün çıktı baytlarının bu referansla eşleşmesi gerekir. Hareket ve derinlik birlikte, yalnız hareket, hareketin tamamen kaybı ve kesintili hareket ayrı ayrı sınanır.

Canlı denemede güç her karede 1,00 → 1,50 → 2,00 → 2,50 → 3,00 → 2,00 → 2,00 sırasıyla değiştirilir. Her iki aşamanın da her değeri görmesi için döngü yedi karedir. Hareketli ve hareketsiz veri yollarında ara değerlerin çıktıyı etkilediği, 2,00'a her dönüşte çıktının sabit ayardaki aynı kareyle birebir eşleştiği ve çağrı sayılarının korunması sınanır.

### 2.1.17 için ek denetimler

- Ön hazırlıklı Vulkan koşuları hem işlem hatlarını hem de görüntüleri önceden ayırır. İlk komut tamponunda yapılan geçişlerden sonra aynı çıktı beklenir.
- Güç her karede değiştirilirken bir, iki ve üç karelik hareket kayıplarında vektörsüz karşılık, ilk dönüşte iki yeni çağrının karşılığı aranır.
- Yalnız ek kazancı sınırlayan derinlikte 2,00 sonucu her zaman derinliksiz karşılığıdır. Normal ve ters derinlikte 0,25 ile 0,75 arasında değişen kılavuz, iki geçerli ve üst üste 2,00 üzeri karede ilave kazancı kaldırmalıdır. Eksik derinlikte ve ilk dönüşte temel hareketli yolun çıktısı aranır. En az bir karede etkin bir sınırlama gerekir.
- Yalıtılmış bir piksel ile 8 × 8 bölgede geçersiz hareket vektörleri verilir. NaN ve sonsuzluk aynı çıktıyı vermeli. En büyük sonlu FP16 değerinde de sahne kesiminden sonra bozuk vektörün etkisi kalmamalı.
- Yatay ve dikey tek piksellik parlak çizgilerin kesişim dışındaki merkezleri ve siyah bant, 2,00 üstünde ek kazanç almamalı. Bu koşul her iki hareket yolunda da denetlenir. Çizgi koruması görüntüye yazılan ek katkıyı sınırlar. 2,00'daki sabitleme örnekleri ve ağ geçmişi korunur.

### Ayrı sayısal deney

Yazılım yürütücüsü Mesa llvmpipe 25.0.7, OpenGL 4.5. Üründeki `st_edit`, `pair_boost`, `pair_detail` ve `pair_strength` işlevleri ayrı bir hesaplama gölgelendiricisine aktarıldı. Girdi ve çıktı FP16'ya yuvarlandı. Giriş ve ağ çıktısı her gri basamak için 0–255 aralığından 255'e bölündü. Eski formülde sıfır girişin eşit eşikli `smoothstep` işlemi tanımsız olduğu için karşılaştırmadan yalnızca bu 256 çift çıkarıldı.

| 2,00 ile 3,00 arası, vektörsüz 65.280 gri çift | Mutlak fark > 0,02 | Yeni beyaz | En yüksek fark |
|---|---:|---:|---:|
| Önceki formül | 20.310 | 1.457 | 0,161133 |
| Ek kazanç koruması | 0 | 0 | 0,019776 |

2,00 çıktıları karşılaştırılan tüm gri çiftlerde eşleşti. Yeni kod siyah girdili 256 çiftte sonlu sonuç verdi. 1.048.576 ek RGB çiftinde 2,01, 2,25, 2,50, 2,75 ve 3,00 değerlerinin hiçbirinde 0,02 üstü kanal farkı veya yeni beyaz görülmedi. Aynı girişlerde 2,00'a dönüşte referans korundu. Bu sayılar yalnızca yapay girişlere uygulanan kodlanmış renk hesabına aittir. Vulkan aşamasının tamamını, oyun görüntüsünü veya fiziksel GPU performansını ölçmez.
