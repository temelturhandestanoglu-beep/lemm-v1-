# 2.1.22 geliştirme geçmişi

Bu döküm [2.1.21 kaynağından](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a) [devralma kaydına](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4da4433bf5f70c583b177ea99a228ad29c3026a8) ve oradan [kılavuz ve menü denetimine](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) kadar izlenebilen işleri ayırır. GitHub kayıtları kodun sırasını gösterir. Ortak çalışmalarda tek tek yazar ataması yapılmadı. Bir test, belge veya araştırma kaydı yeni bir ürün özelliği sayılmadı. Son paket ve test durumu [doğrulama kaydında](README.md) yer alır.

## Kaynak karşılaştırması

Devralınan 111 kayıtta 299 yol değişti. Bunların 118’i OptiScaler klasöründe, 113’ü testlerde ve 36’sı kanıt belgelerindeydi. Sonraki 17 kayıt 67 yolu etkiledi. İki dönemin birleşiminde 329 ayrı yola dokunuldu. GitHub uzun bir karşılaştırmada yalnız ilk 300 dosyayı gösterebildiği için beş aralık ayrı sayıldı. Aynı dosya birden fazla aralıkta değişebilir.

| Aşama | İlk kayıt hariç, son kayıt dahil | Kayıt | Değişen yol |
|---|---|---:|---:|
| İlk ürün ve deneyler | [9532cdcd → d0cff786](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/9532cdcd5d791e10b106ff6b1c886a3a044bd35a...d0cff7863364c86dece00a3cd44921d6da5492aa) | 39 | 171 |
| Filtre maliyeti, menü ve DX9 | [d0cff786 → 61846f32](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/d0cff7863364c86dece00a3cd44921d6da5492aa...61846f325a507993dc4e08cc1cfc097a398b3105) | 29 | 125 |
| Sekiz düzeltme | [61846f32 → 780a7420](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/61846f325a507993dc4e08cc1cfc097a398b3105...780a74201156f2295a0f7774d1ee16286f46c2bd) | 18 | 115 |
| Son denetim ve W3 tanısı | [780a7420 → 4da4433b](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/780a74201156f2295a0f7774d1ee16286f46c2bd...4da4433bf5f70c583b177ea99a228ad29c3026a8) | 25 | 95 |
| Devir sonrası çalışma | [4da4433b → 63312fbb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/4da4433bf5f70c583b177ea99a228ad29c3026a8...63312fbb6eed0e4ce8f803119dc171c88f5ac9be) | 17 | 67 |

## Boiling ve #503 için hangi iş ne zaman yapıldı?

| Sınanan yol | Daha eski uygulama | Devralma noktasında | Son Boiling düzeltmesi |
|---|---|---|---|
| Kapalı | 0 hesaplama geçişi | 0 | 0 |
| Sadece Boiling | 17 kaynak tanımı ve 3 küme sorgusu | 3 ve 0 | 3 ve 0 |
| Boiling görünüm yazımı ve bariyer çağrısı | 11 ve 8 | 11 ve 8 | 3 ve 3 |
| Sadece #503 | 14 kaynak tanımı, 7 görünüm yazımı | 4 ve 4 | 4 ve 4 |
| İkisi açık | 28 kaynak tanımı, 18 görünüm yazımı | 4 ve 15 | 4 ve 7 |
| İkisi açık, GPU hesaplama geçişi | 3 | 3 | 3 |
| Boiling, tam geçmişli 8×8 grupta üç kaynaktan okuma | 2.880 | 2.880 | 396 |

Sayılar ısınmış bir görüntü yoluna aittir. Boiling iki aşamayı da korur. Görünüm yazımları sekiz yuva dolduktan ve aynı geçmiş yönüne dönüldükten sonra azalır. Filtreye ait ekran kartı belleği azaltılmadı. Çok az geçerli hareket bulunan gruplarda ortak yükleme ek iş yapabilir. [Önceki sayaçlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4da4433bf5f70c583b177ea99a228ad29c3026a8/evidence/2.1.22/OLCUM-503.md) ve [son karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/GHOST-HIZ.md) gerçek FPS ölçümü içermez.

[E deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4da4433bf5f70c583b177ea99a228ad29c3026a8/evidence/2.1.22/GHOST-LAB.md) iki filtreyi birlikte üç yerine iki hesaplama geçişinde çalıştırmayı araştırdı. Bu birleşim pakette yok. [2.1.19 Cronos ölçümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a6137128610d755a4e1cf4bc10827eaf0eaf1ce1/arastirma/2.1.19/oyun-2026-12-25-aksam.md) daha sonra kaldırılan başka bir filtreye ait. Eski 1,1 ms farkını bu iki filtreye yüklemek doğru olmaz.

## Görevlerin sınırları

- OpenFG tercih kaydı, geçerli oturum ve gerçek FPS gösterimi düzeltildi. Her çarpanda giriş gecikmesinin düştüğü ölçülmedi. Eski oyunların Game32LateStart ayarı 2.1.22’den önce de vardı.
- CoD2 geçişleri ve aynı boyutta DX9 yeniden oluşturma sınandı. World at War yaralanma ve patlama sahnelerinde NR sürekliliği ile Cronos gerçek kare zamanları donanımda ölçülmedi.
- Sade V4 ve ilk iki kare araştırmaları bu sürümün Sade 2,00 algoritmasının yerine geçmedi. #502 için genel geçmiş süresi artırılmadı.
- Harici kişi modeli pakette yok. Kullanıcı ayarlarının taşınması ve modelin gerçekten hazır olması ayrı değerlendirildi.
- OpenSR 0.1.6 korundu. Ayrı 0.1.7 ACO dağıtımı dahil edilmedi. Dallar ve geçici dosyalar için envanter, silme kanıtı sayılmadı.

## Devralınan 111 kayıt

### İlk ürün ve deneyler

| Sıra | GitHub | Alan | Yapılan iş |
|---:|---|---|---|
| 1 | [4668f791](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4668f791e5fad54232e2cca7ef24401907bc5ce1) | Deney | XeFG’de yenileme sınırında en düşük dinamik hedefe dönüşü sınadı (#496). |
| 2 | [d01a2be4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d01a2be4947d4e2134276a0a5673c5605da65f92) | Ürün | İkinci yönlendirme dosyası ve Agility’nin geç hazırlanması sırasında açılışı düzenledi. |
| 3 | [df35d960](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/df35d9607636b50e297857e0db976ab215c8871c) | Kurulum | Türkçe I dönüşümünün dosya listesini bozmasını önledi. |
| 4 | [2324cdaa](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2324cdaae3ca3e96bff7999ae49053e6fe51d191) | Ölçüm | Ölçüm taslağını ve ilk CPU denetimlerini aldı. |
| 5 | [26250fd2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/26250fd2ac3ad0c194fb49973987219601027859) | Paket | Kullanılmayan iki deneysel aydınlatma dosyasını ve kopyalama adımını çıkardı. |
| 6 | [53d4e9e7](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/53d4e9e7b9b5cf26df95edfc082c08b162e10fff) | Paket | Ürün sürümünü, hesaplama programlarını ve üç yükseltme kaynağını eşleştirdi. |
| 7 | [4e714be1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4e714be19d1855e7fb9f30ece74a454a7308a077) | Test | Dinamik çarpan izlerini ve önceki görüntü ile zamanlama referanslarını denetledi. |
| 8 | [20b4a17c](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/20b4a17c07fd6f5ec1a7b7210469d5138aaa6f09) | Test | Önceki kurulum yollarını Türkçe ve İngilizce Windows kurallarıyla sınadı. |
| 9 | [824fa86e](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/824fa86e76eb975a46f1e1dd1ab06cbc98930afa) | Deney | OpenNR Boiling ve Janblade #503 için ürün dışı WARP karşılaştırmasını kurdu. |
| 10 | [8fc8c40a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8fc8c40ab0a3230cd2a99a6eb03a5d9bbbb4e900) | Test | Windows derlemesinde max adıyla çakışmayı giderdi. |
| 11 | [775fc399](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/775fc399f5108f40bb61b66e9f4d6dd748050a61) | Ürün | Açılış, yığın ve aygıt kaybı kaydını düzenledi. #502 için ayrı yaş deneyi ekledi. |
| 12 | [ffaea19b](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ffaea19b4b5e369cfdd86e5431eaaf975ffef5f4) | Ürün | Menüye süreli ölçümü ve aynı karede önce/sonra karşılaştırmasını ekledi. |
| 13 | [641511e6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/641511e6dd7e9e7d283510c01f30e0e1006a2649) | Test | Karşılaştırma çizgisini sunulan karenin kimliğine bağladı. |
| 14 | [d443d583](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d443d583d2f79fe5b939e5bf7fa1a163d78ffea7) | Ürün | OpenSR 0.1.6 ve OpenFG 0.1.5 arayüzlerini, Vulkan ve model seçimini güncelledi. |
| 15 | [2c5e9213](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2c5e9213424809d3faa423114d5290db167ad28a) | Ürün | Vulkan bağlamını menüden ayırdı ve eski çalışma zamanı karışımlarını reddetti. |
| 16 | [88974cea](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/88974ceacf4f0c1fce3686f860f735670e8d56f0) | Ara adım | Eski kopyalama yardımcısını paket geçişine kadar tuttu. Sonraki adımda kaldırıldı. |
| 17 | [145c9a08](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/145c9a089fed5d74f8c99b73d62a10e3ed3a00da) | Ürün | Vulkan nesnesi oluşmadan erken çıkılan yolların kayıtlarını tekilleştirdi. |
| 18 | [e060b17a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e060b17a4955ca309fdcdff3b60d5777df00fd80) | Menü | Vulkan ve model iletilerini Türkçe sözlüğe bağladı. |
| 19 | [ab460943](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ab46094351182f5739883832555c16171d4559c8) | Kurulum | 793 etkin NR hedefini korudu. Kullanımdan çıkan 1.531 yolu önceki kayıt ve içerikle doğruladı. |
| 20 | [efa569b1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/efa569b1b56a3b2dae71f76252f3495e04e74bf6) | Deney | İki Janblade sürümünü ve ek sahneleri farklı WARP süreçlerinde çalıştırdı. |
| 21 | [61102295](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/611022959712552febf2b2b3067b9aebc72d03b3) | Ürün | Vulkan zaman aşımında henüz işi bitmemiş kaynakların bırakılmasını önledi. |
| 22 | [44ad77d3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/44ad77d398a732069924ad3152bf68551d0acf57) | Ürün | NGX kare üretim nesnelerinin oluşturulması ve bırakılması arasındaki ömrü düzeltti. |
| 23 | [994a9dfa](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/994a9dfa3dcb1af6492597bd5820d0242a4f5fb9) | Test | İncelenen farkları tersine uygulayıp 2.1.21 dosya kimliklerini denetledi. |
| 24 | [2c3706e3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2c3706e3454220ee64cd49a9686a4ce313dc9fb9) | Belge | Görüntü, gecikme, deney ve temizlik kanıtlarını kaydetti. |
| 25 | [843f76eb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/843f76ebc7620587744746d2352f56408bfee8fa) | Test | Windows derlemesini, kurulum arşivini ve üç açılış yolunu çalışma dalına bağladı. |
| 26 | [0a0e2c04](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0a0e2c04599d794a35ba3410b8e7effeb2b563a4) | Ürün | OpenSR çıktı konumunu oyun hedefine sınırladı. Ara tampon sınırını korudu. |
| 27 | [f750976c](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f750976cab69dae0b73377cf99ebdfc568ab009c) | Ölçüm | Düz metin ölçümünü ve Vulkan girdisini düzeltti. Karşılaştırma çizgisini sınadı. |
| 28 | [46551335](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/465513358d7d00289018061c57deb18fa3412fd6) | Ürün | Kullanılmayan üç eski ağırlık üreticisini çıkardı. Silver ve bellek kontrollerini korudu. |
| 29 | [b02cfef5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b02cfef5d43733e6ba6a2a96b67a6e37dba21ec8) | Ürün | D3D12 başarıyla bırakıldığında kaydı kaldırdı. Başarısızlıkta yeniden denemeyi korudu. |
| 30 | [b8991a97](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b8991a9741df10f88075af5fdc323e6d81205979) | Test | 25 yeni veya değişmiş hesaplama programını kaydetti. 463 tanesini eski sürüme sabitledi. |
| 31 | [389d2d04](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/389d2d04aea969b0118a4abf12324e7b21ad8c7e) | Deney | #503 için imzalı WARP, Agility ve bağımsız GPU durum kaydı ekledi. |
| 32 | [888badd1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/888badd1f5eb58dd3e2d9825d7dae72a6a230c57) | Menü | Türkçe ölçüm yardımının ikinci satırındaki karakter dönüşümünü giderdi. |
| 33 | [3b4cd40e](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3b4cd40ea6ce6d80a4c53f526dc95a07483f1ee3) | Test | XeFG sahne eşiğinin aralığını, API desteğini ve geçmiş sıfırlamayı denetledi. |
| 34 | [2e5005eb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2e5005eb7409543ed3d6109a137ae0e653bd7a26) | Menü | XeFG sahne duyarlılığını gelişmiş seçenek yaptı. Başlangıçta otomatik seçimi korudu. |
| 35 | [90f4ec11](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/90f4ec11ac3a35ef10c643c2fa4146f57e991b02) | Ürün | Boiling Filter’ı varsayılan kapalı olarak ekledi. Geçmişi ve kaynak kullanımını sınadı. |
| 36 | [ed33f878](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ed33f8780f461226049fad831bfbc70a63ae0da3) | Test | Boyut ve biçim değişiminde geçmişin bir kez sıfırlanmasını denetledi. |
| 37 | [a6cc7771](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a6cc7771cc3b5cc25cfbe587f388b1b3c600078a) | Ürün | ACO hazırlığında bellek hatası ile Vulkan aygıt kaybını ayırdı. |
| 38 | [decfce15](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/decfce1565ad63823c585db06166e53c002d928c) | Ürün | Silver Optimized için isteğe bağlı #503 iz azaltımını ekledi. Boiling ile etkileşimi sınadı. |
| 39 | [d0cff786](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d0cff7863364c86dece00a3cd44921d6da5492aa) | Ürün | XeFG ve NR geçişlerini düzenledi. Boiling dahil 12 programı önceden derledi. |

### Filtre maliyeti, menü ve DX9

| Sıra | GitHub | Alan | Yapılan iş |
|---:|---|---|---|
| 40 | [738c3de0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/738c3de0b2e5dce85a9921d1d73f881570a7e732) | Test | Eşlenmiş FPS kabul sınırlarını ve karşılaştırma girdilerini kaydetti. |
| 41 | [c34ff293](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/c34ff293dbb705fdf7274238fa6006f29928b4bd) | Ürün | CoD2’de BGRA geçişinde RG32F hareketi korudu. Aynı boyutlu DX9 sıfırlamasında geçmişi yeniledi. |
| 42 | [252ed9d1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/252ed9d14a7458a69ba7b3e55e60d96df26a7473) | Ürün | Silver kullanılamadığında kararı aynı işte vererek Present kare seçimini korudu. |
| 43 | [b074c5c1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b074c5c183bceb36f8299e5c1561941a14ee86ce) | Ürün | Önceki ten değerlerini korudu ve otomatik seçimi dört geçiş için ayırdı. |
| 44 | [7ccaac4d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7ccaac4d8b25ec9a6f11b8ade1ab455b8488ab1f) | Ürün | #503 için sabit görünümleri yeniden kullandı ve kaynak tanımı sorgularını azalttı. |
| 45 | [de79b5f0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/de79b5f0e1e9cf8a1e4fd43df7a2776971c49337) | Menü | Otomatik ten seçimini aynı sürgü üzerinde sundu. |
| 46 | [086e2843](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/086e28434b53b55e29b719bed3d38e4193dc19f1) | Ürün | Kişi maskesini kullanılabilir yardımcı ve hazır işçiyle sınırladı. |
| 47 | [f10ed3a3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f10ed3a38231f66ef00edd58b863ea5fc7abaeb1) | Temizlik | Kullanılmayan görünüm aktarımı ve CrashSnap derleme girdisini kaldırdı. |
| 48 | [63995429](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/639954297432751d72c333fa8a2cb454d40d581a) | Deney | Boiling ile #503’ü birleştiren E deneyini ayrı zincirlerle karşılaştırdı. Ürüne eklenmedi. |
| 49 | [e979c1bd](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e979c1bd992602526a10bf9cbd822c771bb092d6) | Ürün | DX9 sıfırlamasında yüzey neslini doğruladı. Eski yanıt ve görünümü taşımadı. |
| 50 | [8ca5bc54](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8ca5bc54aad7fd49fde9d23bba19af6952787d4d) | Menü | FG yolunu kayıtlı tercihi değiştirmeden çözdü ve NR denetimlerini grupladı. |
| 51 | [927a2778](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/927a2778141de4c2fb33b2ec1b2e58dfff44ec56) | Test | Mevcut kurulumları ve eşlenmiş donanım izlerinin değerlendirmesini ayrı sınadı. |
| 52 | [c1b1e631](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/c1b1e631e2314444d5c4b5ab8450b8e5c9aadc22) | Menü | NR ve FG etkinliğini gösterdi. Oturum ayarlarını ve menü kapsamını denetledi. |
| 53 | [fbf50fad](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fbf50faddf3427e4cb23cc0a10b26e4e6107e0cc) | Test | Kurulu iki DX9 yolunu, önceki test paketini ve program karşılaştırmasını koşuya ekledi. |
| 54 | [b60f76cf](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b60f76cf3f14dae3608b9eb9c1e70fd5e4243585) | Test | İncelenen kod değişikliklerini 2.1.21 referansına göre geri doğruladı. |
| 55 | [8ae79297](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8ae7929732ec8e471ffdc3d0596ebfe92a852586) | Test | DX9 geçmişinin tek seferlik sıfırlanmasını sınadı. Isınma onayını Ex ölçümünden çıkardı. |
| 56 | [0b46f1f0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0b46f1f051fd55bc3ba1dc3792e0d440079dff56) | Test | Reddedilen D3D9 eşlemelerini, temizliği ve önceki zamanlama kontrollerini birleştirdi. |
| 57 | [cbb2f39b](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cbb2f39b263781fd2c6b91f162be38bf88b7fcdb) | Menü | Güç ve Ekstrapolasyon etiketlerindeki Türkçe tekrarları temizledi. |
| 58 | [8dfc1e04](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8dfc1e04f5c26aa4e9fbf21796092dd9ef458c4f) | Test | Yeni farklar için 2.1.21 kimliklerini tekrar denetledi. |
| 59 | [a86d625f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a86d625fa019cb28035792f5ae060cff25e4cb87) | Menü | Ana sözlükte yerleşik Türkçe Ekstrapolasyon adını korudu. |
| 60 | [cbb18c96](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cbb18c96cebd797975ee5be91a0b5ee2ce2c0cf6) | Test | Present tamamlanma işaretini ve DXGI yeniden kurulum deneylerini kaynak ömrüne bağladı. |
| 61 | [3487683b](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3487683b238a45c1893472ffcd1a484ad0551503) | Menü | Seçilen FG yolunu, yerel sağlayıcıyı ve ölçülmüş OpenFG hızını ayırdı. |
| 62 | [972d21a5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/972d21a5152990557609019c9b128d4b33bd67f5) | Deney | #503 yaş dallarını, kılavuz okumalarını ve dolgu alanına yazımları saydı. |
| 63 | [d135d2fd](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d135d2fd52d714beeca588df4d10147af5810693) | Test | Sade’yi önceki sürümle değişken alfa ve geçmiş kullanarak yazılımsal Vulkan’da karşılaştırdı. |
| 64 | [a55dff5e](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a55dff5e7e7da281032a15a9c381208fdc027d9b) | Belge | RGBA karşılaştırmasını, güncel kareye dönüşü ve donanım kanıtının sınırlarını kaydetti. |
| 65 | [1df432a7](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1df432a77504bdc675da05b51b3afe46ad1d1527) | Belge | Dalların içerdiği değişiklikleri ve geçici CI indirmelerini kaydetti. Saklama süresini değiştirmedi. |
| 66 | [0d9d80e7](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0d9d80e7702f9ca78272562aea68f47f7caf1b8c) | Belge | Dokuz paket işini ve CoD2 maddesini çalışma dizinine ekledi. |
| 67 | [37f3e528](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/37f3e528641230327e3d068281c300d235a352cd) | Menü | Windows ad çakışmasını giderdi ve etkin model gösterimini ImGui ile sınadı. |
| 68 | [61846f32](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/61846f325a507993dc4e08cc1cfc097a398b3105) | Test | WARP kılavuz deneyini gerçek durum denetimine bağladı. Boyut nesillerini kontrol etti. |

### Sekiz düzeltme

| Sıra | GitHub | Alan | Yapılan iş |
|---:|---|---|---|
| 69 | [e6452330](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e645233071d76250fc92ffbb054f710095cd08f9) | Ürün | Kalıcı #503 hatasından sonra gereksiz güncel kare ayırmayı durdurdu. |
| 70 | [67793812](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/67793812af26b1e58177f95a402c59bfd434074b) | Ölçüm | NR ve #503 başarısı yazılmadan önce iş, girdi, çıktı ve tamamlanmayı doğruladı. |
| 71 | [fc4abdc2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fc4abdc225eb36f170773771fa7d88f5b8fad2e6) | Test | İki Sade referansını ve derinlik ile yardımcı kontrollerini derleme işine ekledi. |
| 72 | [726ff015](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/726ff0152e02cae849de7b8102d09de1db37f0f0) | Kurulum | Model devrini, iki önceki yükseltmeyi ve özel modelle aynı sürüm kurulumunu sınadı. |
| 73 | [c6aead13](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/c6aead1359b7fe263aed944c6d562509cc60e36f) | Ürün | Kaynak tanımlarını yeniden kullandı. Boiling sorgularını azalttı ve Windows sahne adı çakışmasını giderdi. |
| 74 | [e230e26f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e230e26fc1836ffe75edaba490548a8266f2abc1) | Ürün | CoD2’de ızgara devrini yeni kareyle eşleştirdi. DX11’de #503 derinlik yönünü ayırdı. |
| 75 | [efc43a8f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/efc43a8fd4f5cde3c9fbd156ff5eacfe1d7a3a48) | Ölçüm | Eksik #503 tamamlanması ile eksik XeFG üretimini bağımsız olarak reddetti. |
| 76 | [857269df](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/857269df7f33dcfd9c74de951238cc5cafa445a3) | Ürün | OpenFG’de bekleyen tercihten açılışa tek yol kullandı. Kişi yardımcısı ile etkin maskeyi ayırdı. |
| 77 | [043a92ac](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/043a92ac05905ccf31065e9d2ce747e80eb35020) | Ölçüm | Model kaydı olmayan aralıkları reddetti ve engellenen ayarı profil testinde sınadı. |
| 78 | [56e306c2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/56e306c2abfa1a4b6aa30ebecb180272a0107286) | Test | İndirme dalını, geçerlilik süresini ve Türkiye saatine göre son tarihi Actions kaydıyla karşılaştırdı. |
| 79 | [f55d7fee](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f55d7fee4bc4f0a5de8fd89b5a1595f1e8a15d3d) | Test | Yeni değişiklikleri eski görüntü ve zamanlama sınamalarından önce tersine doğruladı. |
| 80 | [630a6a8d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/630a6a8d3b9e9a22e97326ecfcd3cbbf84ed79a8) | Ürün | Komut listesi yeniden kullanıldığında yalnız eşleşen SR örneğini geçersiz kıldı. |
| 81 | [a6113c1a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a6113c1a31c18ace04db82f35604495b50682a8b) | Menü | Yardımcı durumunu görünür tuttu ve başarısız maskeyi temizledi. |
| 82 | [6f7fb355](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/6f7fb355bf5387c3bb81aa1e103cc7280e0b53f6) | Ürün | Hazır olma kararındaki ikinci kilit yarışını giderdi. Ertelenen ızgara kurtarmasını sınadı. |
| 83 | [21d52634](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/21d52634def1626fca7d62da3926e32066ac3436) | Ürün | SR durumu ve çalışma kararı için aynı kuralları kullandı. Yinelenen değerlendirmede bekleyen sonucu korudu. |
| 84 | [7a5e98cb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7a5e98cb341412262e3e50d0433ed3d04a667d56) | Test | Kurtarma ve tanılama değişikliklerini önceki referansla karşılaştırdı. |
| 85 | [3dfe22ae](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3dfe22ae59c20866a02a05496720c6e11a3a685c) | Belge | Sekiz düzeltmeyi, bağımsız yazılım testlerini ve eksik donanım ölçümlerini yazdı. |
| 86 | [780a7420](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/780a74201156f2295a0f7774d1ee16286f46c2bd) | Test | Çakışan komut listelerinde yinelenen başvuru deneyi ekledi. |

### Son denetim ve W3 tanısı

| Sıra | GitHub | Alan | Yapılan iş |
|---:|---|---|---|
| 87 | [000c8933](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/000c8933df77242154e6bf4bc7c864087ebe0fa3) | Ölçüm | NR ölçümünü gerçek çağrı sırasına ve kesintisiz doğrulanan girdi kimliklerine bağladı. |
| 88 | [73edf380](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/73edf380ce5570e6d8e8636ecbd04c8f1735ff11) | Ölçüm | Atlamalar için bağımsız kanıt istedi. Uzun gösterim sürelerini ayrıca değerlendirdi. |
| 89 | [3a9e3667](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3a9e3667e7e3f39af69b2401f800e9c89c300638) | Test | Üç farklı tohumla yazılım denetimleri ve eksik kanıtları reddeden yayın denetimi ekledi. |
| 90 | [e7b921fd](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e7b921fddf72bd06debbf9e9815f5089191ecd9d) | Ürün | Profil değişikliğini oyunun dinamik çözünürlüğünden ayırdı. Hareket biçimini korudu. |
| 91 | [15903d76](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/15903d76646c82f2f4187bbf61f1391fbf7bea10) | Ürün | Bekleyen FG yolunu eşleştirdi. Eksik pencere kılavuzunu ve güvenilmez kişi girdisini reddetti. |
| 92 | [752bed5d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/752bed5dac5412a5732ea944cb10baa365d98800) | Test | Değişiklikleri 780a7420 referansına geri döndürerek eski ölçümleri sınadı. |
| 93 | [265c71ef](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/265c71ef296dfdec318d99cf7ffd7c163700ddb8) | Ürün | Hareket tamponları kullanımdayken uyumsuz zamansal kılavuz değişimini erteledi. |
| 94 | [b3f88dba](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b3f88dba184f24e2467041981c22bd08a466c7eb) | Ürün | Yinelenen çağrılarda SR geçmişini korudu. Yalnız iptali doğrulanan listeleri geri aldı. |
| 95 | [e4cd51b5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e4cd51b5f097d2eeeb1f1501bdcf4a9b7917eec9) | Test | Kılavuz ve komut sahipliği değişikliklerini eski görüntü ve gecikme referanslarıyla doğruladı. |
| 96 | [d3731522](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d373152220d190a10bb2d8e0f3bbb0dbe1d5dee2) | Belge | Hareketli, engellenen ve iptal edilen ızgara hatalarının tekrarlarını kaydetti. |
| 97 | [e73b1d22](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e73b1d22f5f8584cd7be1ea5c2a18998fffd1f36) | Ürün | Yerel Vulkan geri dönüşünü ve FG kılavuz kapsamını düzenledi. |
| 98 | [ae6c60f4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ae6c60f49f7661048638932912475bf5c8577923) | Test | Komut ve görünüm maliyetlerini denetimin başladığı gerçek sürümle karşılaştırdı. |
| 99 | [2f4a15d4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2f4a15d4d2cd8819336cfbcadb203b13c823f1f5) | Ürün | Maskeyi kuyruk tamamlandıktan sonra bıraktı. Görünüm geri alımını görüntü iş parçacığına taşıdı. |
| 100 | [7c5c2c94](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/7c5c2c946ebcec13f2c3740bd1eb3178ea88dda5) | Test | Son incelemeyi görüntü ve zamanlama referansına bağladı. |
| 101 | [1c703d3a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1c703d3a902e8ef75294f7acb27bdcda5453ba1c) | Test | WARP başlangıçlarını ayırdı ve kare bazında hata kaydı ekledi. Gerçek yükseltme kanıtı istedi. |
| 102 | [26e78256](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/26e7825636da9d0e7bcebc5135df6845b588f746) | Belge | Etkilenen menü satırlarını envanterde güncelledi. |
| 103 | [3cfec2c8](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3cfec2c88181a07b16562f77c31e8fcbdb925dd7) | Ölçüm | Gerçek geçmiş kesintilerini ve XeFG olaylarını komut satırı aracına taşıdı. |
| 104 | [d9a2a0d4](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d9a2a0d49a14e18aff96a92c823a672e6377f473) | Test | Boş kurulum, eksik tekrar ve uyuşmayan çalıştırma kanıtlarını reddetti. |
| 105 | [3b7cd288](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3b7cd28801122501e62c0d577c80fad700b25551) | Test | Gönderim iş kilidini tutarken yinelenen değerlendirmeyi sınadı. |
| 106 | [21d5e175](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/21d5e175059e5c1bf4f878f113cc6ca13dec11b0) | Test | Son gönderim kontrolünü tersine uygulanabilen incelemeye ekledi. |
| 107 | [0430f49d](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0430f49db409f7b56b326f0625e031e32d65cab5) | Ürün | Reddedilen API oturumlarını temizledi. Tercihi ve yerel aktarımı korudu. |
| 108 | [d6741f47](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d6741f47e19096add55cd0812d5b179a349b4f29) | Test | Genişletilen sağlayıcı tablosunu önceki sabit kaynaklarla karşılaştırdı. |
| 109 | [76c80c20](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/76c80c207b171c27bb662d3c703902d9d95e8cb7) | Test | Yeniden kullanım öncesi WARP tamamlanmasını denetledi. İlk filtreyi ASan altında ayırdı. |
| 110 | [6ee3b0f9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/6ee3b0f9e089349f0a8fe187a80783e8bc690512) | Belge | Yazılımla tekrarlanabilen kontrolleri ve fiziksel ölçümlerin kapsamını kaydetti. |
| 111 | [4da4433b](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4da4433bf5f70c583b177ea99a228ad29c3026a8) | Test | W3 için Windows ve imzalı WARP üzerinde bağımsız başlangıçları karşılaştırdı. |

## Devirden sonra

İlk W3 deneyleri tek başına sorunu çözmedi. Her adım kendi kaydıyla aşağıda yer alıyor. Kabul kararı son ürünün bütün testlerine bağlı.

| Sıra | GitHub | Yapılan iş |
|---:|---|---|
| 112 | [ddf28018](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ddf280188764c0e60d967d58c8b2da24726bc561) | Birleşik testte kullanılmayan çıkışları ayırdı ve soğuk başlangıçta tam eşleşme aradı. |
| 113 | [569f9cf8](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/569f9cf8f8a70fbcacf65d76d358b9bbabef8357) | Birleşik deneyde aynı örnekleri koruyarak çevrimleri sınırladı. |
| 114 | [ca46c1fb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ca46c1fb9538c535fd3757a72888e449bd872aee) | Bekleyen XeFG oturumunu koru, OpenFG gerçek FPS göstergesini ve ölçüm sınırlarını doğrula |
| 115 | [42af84dd](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/42af84dd23253deef863923febbf4bfe6064e17b) | W3 deneyinde kılavuzu hazırlıkta üret ve ikinci geçişte bit düzeyinde karşılaştır |
| 116 | [4d0a4e66](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4d0a4e66cb34231c52684e50256af78df9d3c0a6) | Her W3 komut listesinde korumalı GPU doğrulamasını etkinleştir ve teyit et |
| 117 | [a3003bb0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a3003bb0e6f33ca57a3c268aba7163f6ea30ac84) | Menü değişikliğini önceki görüntü referansına karşı aynı sırada doğrula |
| 118 | [f5222632](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/f5222632b785566dc8556f6d36150ae43a438105) | Beş ayarın satır bağlantısını kaynak konumlarıyla eşleştir |
| 119 | [8d03c649](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8d03c6499139ec4ce2cd30149d3f1e36befc648a) | W3 tam tekrarı için WARP 1.0.23 sabitle, sistem karşılaştırmasını Windows 2025'e taşı |
| 120 | [0a8ade0a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0a8ade0a91ea99fa1d301a55643cd0c911a74749) | Kaldırmada oyuncunun custom dizinini eski sahiplik kayıtlarına karşı koru |
| 121 | [a8495749](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a8495749d41b48fb10ba8f4eea4fa0e8592e0b22) | Kamera ve derinlik verisini düzelt, NvngxFFX çıktı bölgesini sınırla ve DX12 kuyruk sahipliğini güvenli devret |
| 122 | [fa601537](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/fa601537b2e22a9cd57a5553272e7548e211b180) | OpenSR yüklemesini ertele, yedi uyumluluk kontrolünü ve WARP piksel karşılaştırmasını tam sınava bağla |
| 123 | [8e209249](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8e209249461b0449a93a7aa8d52137f3f24c02d2) | W3 ASan stres işine ölçülen süreye göre pay bırak, 40 başlangıcı ve süreç sınırını koru |
| 124 | [9f14eec2](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9f14eec25ddeb406297d73c660ed841cbe07e5d5) | OpenNR belgesini ayır, 519 ayarı ve yalnızca incelenen INI farklarını çift yönlü doğrula |
| 125 | [c3ba8beb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/c3ba8beb3a5dc60401cc8b20b37f6eb21a95c4ad) | 4K renk sınamasında bağımsız referans ve aday gönderimlerini ayır, GBV ve çit durumunu doğrula |
| 126 | [11a5d278](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/11a5d278aed920e254f62291602d3185a2dbb6f1) | Boiling FPS maliyetini azalt, FP32 komşuları paylaş, iç bağları yeniden kullan ve eski DXBC ile ayrı karşılaştır |
| 127 | [8650aad8](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8650aad8d2f35cd025302a48bc2c9aa62434aed6) | İlk kullanım sınamasında yeni Boiling kodunu ve eski başvuru özetini ayrı doğrula |
| 128 | [63312fbb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) | Kılavuzu hale ve bağımsız güç ayarlarıyla eşleştir, kaynak dizinini birleştir ve menü metnini doğrula |
