# 2.3.8 ACO ve kurulum hata denemeleri

Nihai 2.3.8 paketi için gerçek kurucu ve ACO kabul sonuçları aşağıdadır. Önceki çalışmalar ayrıca tarihî prova olarak kayıtlıdır. Kanıt dizini `/workspace/scratch/8b3f5a21daae/evidence/extended/aco-install`. Başlangıç kaynağı `e07e24d1d18038896d89eedb3dd5dfc2df2ed3d0`. Güncel ACO düzeltmesi, ayrı `source-v238-hardening` çalışma ağacında sınandı. Her ACO çalışması kullandığı gerçek kaynak ve test dosyalarının SHA-256 değerlerini, derleme argümanını ve çıkış kodunu sonuç JSON dosyasına yazdı.

## Nihai 2.3.8 paketinde kabul sonucu

Kaynak `3072792de3f665ee20d0474baef4022a019e1c75`. Gerçek NR dahil ürün ağacı, standard katman ve teslim edilen 2.3.7 karşılaştırma ağacı sürümün kendi doğrulayıcısından geçti. 24 PowerShell komutunda 77 denetim tamamlandı. Beş senaryo da beklenen hata, kurtarma ve son durum sonuçlarını verdi. Toplam süre 319,75 saniye.

| Senaryo | Komut | Denetim | Sonuç |
| --- | ---: | ---: | --- |
| x64 ilk kurulum, yazımlar tamamlandıktan sonra kesinti | 5 | 18 | Bozuk kurtarma envanteri reddedildi. Sonradan eklenen dosya arşivlendi. İki kurtarma ve yeniden kurulum geçti. |
| x86 geçmiş, envanter ve EXE doğrulaması | 7 | 16 | Kesik durum, değişmiş önceki envanter, desteklenmeyen makine türü, kesik PE ve DLL rolü canlı dosyalar değişmeden reddedildi. |
| x64 2.3.7 → 2.3.8, makbuzdan sonra kesinti | 5 | 17 | Eski canlı dosyalar ve makbuz geri geldi. Aynı kurtarma yeniden çalıştı ve yükseltme denemesi başarılı oldu. |
| x86 2.3.8 → 2.3.7 geri alma, ilk yazımda hata | 6 | 18 | Hata sonrası durum doğrulandı. İki kurtarma ve geri almayı tekrar deneme geçti. |
| x64 kilit tutulurken ikinci süreç | 1 | 8 | Rakip süreç güvenle reddedildi ve sahip süreç işlemini tamamladı. |

Nihai NR dahil ağaçtan okunan **266 NRP kaydı** ayrıştırıldı. 39 gerçek shader/kayıt çifti üretim Graph/Kernel yolundan geçti; bunların 19'u compact push düzenini kullandı. ACO derlemesi ve yürütme 22,67 saniyede tamamlandı. **28/28 test geçti.** 112 ABI kombinasyonunda 3.584 karşılaştırma, 496 bozuk kayıt örneği, 19 hasarlı disk önbelleği girdisi ve 19 kısmi dispatch boyutu sınandı. 24 enjekte sürücü hatasının ardından sağlıklı denemelerin 24'ü de geçti. Vulkan sürücü sınırı CPU üzerinde taklit edildi. Windows GPU sürücüsü, oyun sunumu ve donanım performansı ölçülmedi.

Aynı girdiler kurucu çalışmasından önce, kurucu sonrası ve ACO sonrası doğrulandı. Son Git çalışma ağacı temizdi.

| Girdi | Dosya | Bayt | Tam envanter SHA-256 |
| --- | ---: | ---: | --- |
| 2.3.8 standard | 2.331 | 632.574.440 | `5c9ade679d35ff95825f836c5ab0a82cc7cde304438b5a1dc43f41e9aed58090` |
| 2.3.8 NR dahil | 1.957 | 859.539.847 | `a88d2950e39231844e383447f907aa8e1b8c30f036ed8a811d62263c386799a3` |
| Teslim edilmiş 2.3.7 NR dahil | 2.336 | 899.271.270 | `1481bb91a8787ab58928e49ccc3b7bd0b5b51473afd993225d0c2baec20394f7` |

Kaynak manifesto SHA-256 `850d78269647b3399c5e6f15df2bcd1a1e8d475c94928c0c17d5c547ee950ad3`. Kanıtlar `final-3072792/results.json`, `final-aco-3072792/report.json`, `final-aco-3072792/run.log` ve üç girdinin bağımsız son tekrar denetimi `final-aco-3072792/identities-after.json` içinde.

## ACO, özgün kaynak ve düzeltme

Aynı cihaz, kayıt dizini, SPIR-V ve push aralığıyla içeri alınmış pipeline bellekteyken `NR_ACO_NATIVE_KERNELS` değeri aynı shader'ı seçecek şekilde değiştirildi. Önbellek var olan içe alımı döndürdü. Shader yeniden oluşturulmadı ve tanılama için beklenen yerel RDNA3 push düzeni seçilmedi. Stok iş akışına eklenen test iki derleme kimliğinde de aynı yerde düştü. Düzeltme tanılama seçimini bir kez okuyor ve bu seçimi hem anahtara hem pipeline oluşturucusuna aktarıyor. Aynı seçim tekrarlandığında paylaşım, seçim geri çevrildiğinde asıl pipeline ve tam/kompakt bayt düzenleri korundu. Normal oyun ayarlarının süreç içinde bu tanılama ortam değişkenini değiştirdiğine dair kanıt bulunmadı.

| Çalışma | Sonuç |
|---|---|
| `stock-live-red` | İki derleme kimliğinde 16/17, iki hata da tanılama seçimi |
| `stock-live-green` | İki derleme kimliğinde 17/17, disk önbellekleri derleme kimliğine göre ayrıldı |
| `driver-failure-green` | 27/27, adres ve tanımsız davranış denetimi etkin. İşletim ortamı nedeniyle sızıntı denetimi kapalı |
| ABI örneklemesi | 112 bileşimde 3.584 bayt karşılaştırması. Üretim Graph/Kernel çağrıları, iki RDNA3 seçimi, genel/alternatif SPIR-V, şablonlu ve şablonsuz içe alım, dolu ve kompakt push düzenleri. Tohumlar `2380000 + 32 × bileşim + tekrar` |
| Teslim edilmiş veri | Gerçek 2.3.7 ağacındaki 266 NRP kaydı ayrıştırıldı. FP8 ve INT4 için 39 gerçek GEMM/ViT shader-kayıt çifti kontrollü Vulkan sınırından geçti. Bunlardan 19'u gerekli kompakt bayt dizisini verdi. Tohumlar `9138000 + sıra` |
| Dosya ve sürücü hataları | 496 kesik/bozuk NRP kaydında içe alım ve metadata yayımlama engellendi. 19 bozuk disk girdisi yeniden üretildi, 19 kısmi/geçersiz dispatch boyutu denetlendi. 8 sürücü çağrısında üç hata sınıfı ayrı sınandı. 24/24 hatada çıktı, metadata ve önbellek boş kaldı. Sonraki çağrı başarılı oldu |
| Önbellek kapsamı | Sekiz INT4/experimental/optimized dizin bileşimi, iki device handle ve farklı disk donanım kimlikleri. Tanılama seçiminin açılıp kapanması dahil |
| Negatif kontroller | Sıfırlanması gereken kuyruk baytını 1 yapan `mutant-tail` 10 testte, kayıt dizinini bellek içi anahtardan çıkaran `mutant-directory` 2 testte reddedildi. İlk gerçek shader kuyruk hatası tohum 9138014 |
| Windows hedefi | `cross-nr/{normal,stats}.obj` dosyaları gerçek `nr_runtime.cpp` çeviri biriminden Windows x64 COFF olarak derlendi. İkinci derleme `NR_PIPELINE_STATS=1` kullandı |

Referans komutlar çalışma alanının kökünden başlatıldı.

```sh
source /workspace/scratch/7aba58b42996/build-support-settings/env.sh
python3 -B source-v238-hardening/tests/test_mochizuki_upstream20.py --group aco --out <yeni-dizin>
python3 -B evidence/extended/aco-install/aco-run.py --repo source-v238-hardening --name <yeni-ad> --records <doğrulanmış-paket-dizini>
python3 -B evidence/extended/aco-install/cross.py
```

`e07-delivered-kernels` ilk denemede uzantı filtresi yardımcı `.spv.iu4` dosyasını da seçti. Test girdisi `.spv` dosyalarıyla sınırlandı. Bu koşu geçen sonuç olarak sayılmadı. Stok kabul koşusu ve ek genişletilmiş koşu ayrı tutuldu.

## Gerçek PowerShell, tarihî prova

Microsoft PowerShell 7.4.6 Linux üzerinde ayrı süreçlerde çalıştı. Yapay PE oyun dosyaları çalıştırılmadı. Her senaryonun geçici oyun ve staging ağacı temizlendi. `results.json` dosyaları komut, çıkış kodu, süre, günlük SHA-256, dokunulmaması gereken dosya hash listesi ve paket giriş parmak izlerini içeriyor. Yükseltme ve geri alma senaryolarında gerçek aktif Daniel NR/FG profili, DataPath/RuntimePath, üç geçiş, Fast kapalı, kesirli 2.3, özel host, model çiftleri ve kullanıcının önceden oluşturduğu ayrı yedek dosyası korundu.

| Prova | Beklenen ve gözlenen |
|---|---|
| `rehearsal237-hard-write-mfg` | İlk gerçek yazmadan sonra süreç 73 ile sonlandı. İki ayrı recover çağrısı ve yeniden kurulum başarılı |
| `rehearsal237-x86-preflight` | Kesik durum kaydı ve değişmiş önceki envanter ayrı ayrı işlem öncesi reddedildi. Oyun dosyaları aynı kaldı. Özgün veriler geri konduğunda status başarılı |
| `rehearsal236-237-upgrade-receipt` | 2.3.6→2.3.7 yükseltmesinde yeni durum makbuzu yazıldıktan sonra süreç 73 ile sonlandı. recover eski sürümün bütün dosya hash'lerini ve durum kaydını getirdi. Tekrar kurulum yeni kaynağı ve çekirdeği doğruladı |
| `rehearsal237-hard-written-recovery-archive` | Bütün oyun kökleri yazıldıktan sonra süreç 73 ile sonlandı. Kasten bozulan kurtarma envanteri işlem öncesi reddedildi. Onarıldığında kurtarma kesinti sonrası eklenen kullanıcı dosyasını arşivledi ve eski canlı envanteri eksiksiz geri yükledi |
| `rehearsal236-237-x86-rollback-error` | 2.3.7→2.3.6 geri almada ilk yazma sonrasında enjekte edilen G/Ç istisnası yakalandı. Otomatik kurtarma, iki tekrar ve geri alma yeniden denemesi başarılı. Başlangıçta 1.201 canlı dosya vardı |

İlk taze prova varsayılan Auto ile ve Mochi model dosyası olmadan çalıştı. Paket beklenen eksik model hatasıyla gerçek yazma kancasına ulaşmadan durdu. `rehearsal237-hard-write` kesinti kanıtı sayılmadı. Taze MFG modu, özel model dosyası gerektirmeyen geçerli akışta aynı kesinti denemesini tamamladı.

## İnceleme durumu

İki eşzamanlı `save_cached` yazarı aynı geçerli 64 KiB veriyi ve aynı anahtarı yazdı. İki çağrı da döndükten sonra yapılan 256 ölçümden 157'sinde dosya yoktu. İlk eksik dosya turu 1, bozuk dosya 0, tohum 20261124. Ortak geçici dosya adı ile sil-yeniden adlandır sırası kazanan yazarın tamamladığı girdiyi kaldırabiliyor. Etkisi yeniden üretilebilir önbelleğin kaybı ve sonraki derlemede tekrarlanan iş. Oyun çıktısı bu deneyde ölçülmedi. `cache-race.cpp`, `cache-race-run.log`.

Fiziksel Windows, AMD donanım sürücüsü, görsel kalite veya oyun performansı bu koşuların kapsamına girmiyor. Paket kabulüne yönelik denemeler gerçek sürüm dizinleri oluştuğunda ayrıca kaydedilir.

## Kesinleşen ek bulgular ve düzeltmeler

Canlı süreçte tanılama seçimi düzeltmesi `394020e5dafd188f593bb9f0e39c18f73e6d70d1`. Disk önbelleği yayımlama düzeltmesi `9ebf91e19851908d4754ce5b438fc9c106d8aecd`. İkinci değişiklik her yayın için hedefin yanında kendine ait bir geçici dizini atomik olarak ayırıyor. Çıktı kapanışı başarılı olunca aynı dosya sisteminde hedef dosyayı tek yeniden adlandırma işlemiyle değiştiriyor. Eşzamanlı okuma, başarısız yeni yazma veya adlandırma geçerli önceki girdiyi silmiyor. Başkasına ait kalmış dosya ve dizinler korunuyor. Sıcak kare yoluna işlem konmadı.

İki ayrı süreçte toplam dört yazar ve bağımsız okuyucu ile yayımlama öncesinde 384 yazım/512 okuma kapısı başarısızdı. Ayrıca kısa yazma ve başarısız adlandırma kendi artıklarını bıraktı ve yabancı geçici dosyanın içeriği kayboldu. İlgili dört kontrol düzeltmeyle geçti. Eski 256 turluk stres tekrarında kayıp 157'den 0'a, bozuk girdi sayısı 0'dan 0'a geldi. Türkçe olmayan kanıt dosyaları `cache-pub-red/results.json`, `cache-pub-final/results.json` ve `cache-race-fixed-run.log`.

İki farklı GPU/driver kimliğinin aynı süreçte yaşadığı ayrı testte A, B, yeniden A sırası çalıştırıldı. Eski uygulama son hazırlanan cihazı süreç genelinde tuttuğu için A'nın ikinci isteği B'ye özgü denetimli PAL kapsayıcısını aldı. Her iki aygıtın ilk çağrısı başarılı, üçüncü istek disk önbellek isabetiydi. Yalnız denetimli sürücünün iki kapsayıcıyı da kabul ettiği ölçüldü. Gerçek bir sürücü reddedip yeniden derleyebilir. Gerçek host D3D adaptörünün LUID'siyle Vulkan aygıtını seçiyor. Gözlenen hata aynı süreçte iki farklı fiziksel adaptöre ait cihazın etkin olduğu koşula ait. Kanıt `e07-two-adapters/run.log`.

Bu düzeltmenin commit kimliği `4fd0af69e9a088e2e14a77b4e3f737a390c2925d`. Her oluşturmanın yerel Features nesnesi fiziksel adaptör ve driver parmak izini hazırlıkta elde ediyor. Başarılı vkCreateDevice çağrısından sonra bu bilgi ilgili VkDevice ile kilit altında saklanıyor. İçe alım kendi aygıtının kimliğini bir kez okuyor. Cihaz kaldırılması yalnızca o kaydı siliyor. A/B/A, A'ya ait driver reddi ve yeniden derlemeden sonra B'nin sıcak kalması, ters adaptörlerle yeniden tahsis edilen iki handle'ın hazırlık bariyerinden sonra iki iş parçacığında ayrı kaydı doğrulandı. `two-gpus-final` iki derleme damgasında 18/18, `per-device-extended` 28/28, `cross-per-device` üretim hostu, normal ve istatistikli runtime için üç Windows x64 COFF içerir. Fiziksel AMD çalışması yapılmadı.

X86 tarihî provada desteklenmeyen mimari, kesik oyun PE'si ve Game.exe adıyla verilen DLL ayrıca reddedildi. Başarılı önceki 1.201 dosyalık oyun envanteri ve makbuz korundu. Gerçek işlem kilidinin pending aşamasında ikinci bir PowerShell süreci recover istediğinde ikinci süreç 1, asıl kurulum 0 ile döndü. Kanıtlar `rehearsal237-x86-role-architecture` ve `rehearsal237-lock-contender-v4`. Kilit testi sarmalayıcısının önceki üç denemesinde iç komut kapsamı/çıkış kodu aktarımı doğru çalışmadı. Bu üç deneme ürün hatası veya geçen senaryo sayılmadı.

Ek dayanıklılık koşusunda 48 tekrarda toplam 18.432 yayın ve 24.576 okuma doğrulandı. Her tekrar kısa yazmayı, adlandırma reddini, kurtarılan yazma denemesini ve diğer yazara ait geçici dosya/dizinleri de sınadı. 48/48 geçti. `publication-repeat-48/results.json`. Disk kimliğini önbellek anahtarından çıkaran ayrı mutasyon iki testi düşürdü. `mutant-adapter/run.log`. Aynı derleme damgası, anahtar ve ürün girdileriyle önceki ve yeni uygulamanın ürettiği ortak 72 disk önbellek dosyasının tamamı bayt düzeyinde aynı çıktı. `cache-wire-compat.json`. Ayrı PAL grubu 11/11 geçti.
