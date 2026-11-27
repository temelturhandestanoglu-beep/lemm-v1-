# Lemmylevni 1.04 rc2 — Daniel NR

27 Kasım 2026

## Amaç

Bu aday, 1.04 rc1 üzerinde Daniel NR'de görülen aralıklı çıktı sorununu gidermek için hazırlandı. Kullanıcının son bildiriminde XeFG ve diğer yollar çalışıyor. Güncel çalışma yalnız Daniel'e odaklandı.

Taban kaynak `fab212075782a749a39608a410ffc29a0f935253`, teslim kaynağı `5366a762494729e3e8c5c15e19392a5218b1ee59`. Kaynak manifestinin SHA-256 özeti `1bac642e8d00db0a2b146c9e5fca42c4f668878ed82a8a6455e00e1fb238282d`. Daniel üretim düzeltmesi `dc570a7` üzerinde yapıldı; son commit yalnız kurulum testinin aynı sürüm eşlemesini ve bunu koruyan regresyon testlerini düzeltiyor.

## Bulunan hata ve düzeltme

Önceki Daniel NR işi GPU kuyruğuna gönderilmiş olsa bile, GPU'nun tamamladığı görülene kadar sıradaki karenin kaydı reddediliyordu. Gerçek üretim yöntemleriyle yapılan kontrollü deneyde bu ret eski kaynakta yeniden üretildi. Yeni kaynak aynı deneyi geçti.

rc2, aynı kuyrukta en fazla üç ayrı işin kaynaklarını tutabiliyor. Her işin girdileri, çıktısı, dönüşüm kaynakları ve hostun gerçekten kullandığı kopya kaynağı, o işin üretimini ve sonraki görüntü işlemlerini kapsayan GPU tamamlanma işaretine kadar korunuyor. CPU'nun yeni kareyi kaydetmesi için önceki işin bitmesini bekleyen bir durak eklenmedi.

Değişiklik, CPU'nun güvenle önden kayıt yapabilmesini sağlar. Backend, önceki karenin kayıt belgesini yeni karenin çıktısını onaylamak için kullanmıyor. Ekrana sunulan görüntü bu ortamda ölçülmedi.

Ek çalışma alanları belleğe sığmazsa tam hazırlanmış bir veya iki alan kullanılır. Seçilen model, kalite, çözünürlük, geçiş sayısı, Fast ve Reset Warm-up ayarları korunur. Daniel FG hostu da etkinse önceki temkinli tek iş sıralaması korunur; XeFG seçimi bu koşulu etkinleştirmez.

Model, boyut, cihaz veya kuyruk değişiminde canlı işler bitmeden kaynaklar başka işe verilmez. İş gönderimindeki Signal hatasında veya aygıt kaybında, tamamlandığı kanıtlanmamış kaynaklar erken bırakılmaz. Günlükler; dolu çalışma alanlarını, henüz gönderilmemiş kaydı, hazırlığı ve nesil geçişini ayrı nedenlerle bildirir.

## Kapsamın korunması

rc1 ve yeni paketin her birinde 1.983 dosya var. Gerçek boyut ve SHA-256 karşılaştırmasında 1.931 dosya birebir aynı; 52 dosya farklı. Eklenen veya silinen dosya yok. Yeni paket ağacı 860.743.171 bayt.

Üç INI, 279 `.bin`, `normal/` altındaki 759 dosya ve `bundled/` altındaki 44 dosya aynı. XeFG ve ANR sağlayıcı dosyaları korunuyor. Değişen çalıştırılabilir dosyalar ana `OptiScaler.dll`, yeniden derlenen `MochizukiNrRuntime.dll` ve Daniel taşıyıcısı `amd_fidelityfx_dx12.dll`; taşıyıcının doğrulama dosyası da yenilendi. Diğer 25 DLL birebir aynı. Kalan farklar sürüm belgeleri, derleme/test bilgileri ve kurulum manifestlerinde.

Son paket montajının tam dosya envanteri, kritik mührü ve kaynak kimliği bu karşılaştırılan ağaçla yeniden eşleştirildi.

XeFG, Mochizuki ve ANR uygulama kaynaklarında değişiklik yok. Ortak dosyalardaki davranış değişiklikleri Daniel yoluyla sınırlı. Yeniden derlenen DLL'lerin gerçek oyundaki görüntü ve zamanlama eşdeğerliği yalnız dosya karşılaştırmasından çıkarılamaz.

## Doğrulama

İlk rc2 denemesi, ayarları koruma testindeki yanlış beklenti nedeniyle teslim edilmedi. Test, eski ve yeni ürün sürümü aynı `1.04` olduğunda yükseltmeden sonra eski DLL'yi bekliyordu. Yeni regresyon bu hatayı gerçek kontrol sınırında yeniden üretti. Seçim tam paket kimliğine taşındı; kaynak, mühür, sürüm ve DLL hash koşulları azaltılmadı. Üç yeni test 44 alt durumu kapsıyor. V104 testlerinin 24'ü ve paylaşılan settings fixture'ın beş testi geçti. İlk koşunun başarısız kayıtları saklandı; son kaynak için eski sonuçlar yeniden etiketlenmedi.

| Kontrol | Sonuç |
| --- | --- |
| Aynı kaynaktan Windows hedefli üretim derlemeleri | 7/7 başarılı |
| Dondurulmuş kaynak üzerindeki test iş akışı | 45/45 grup başarılı |
| Ek shader ve yazılımsal Vulkan grupları | 3/3 başarılı |
| Bağımsız çalışma zamanı incelemesi | Engelleyici bulgu kalmadı |
| Derleme, kaynak, PE/export ve test kayıtlarının bağımsız kimlik denetimi | Başarılı; gerçek derleme ve test dosyaları dondurulmuş kaynakla eşleşti |
| Genel kurulum matrisi | 34/34 senaryo; 60 başarılı işlem ve 26 beklenen bütünlük reddi, toplam 86 komut |
| Gerçek 1.04 rc1 üzerinden x64 / x86 geçişleri | 9 + 5 gerçek komut başarılı |
| Ayar koruma ve yeniden deneme | Her mimaride dört adım; toplam sekiz komut başarılı |
| Nihai ZIP ve bağımsız son inceleme | 1.983/1.983 dosyanın CRC, boyut ve SHA-256 denetimi; yedi üretim rolü ve teslim kanıt bağları başarılı |

Paralel kurulum denemelerindeki başarısız kayıtlar da saklandı. İki işçili koşuda boş disk alanı 51.990.528 bayta kadar düştü. Aynı paketin tamamlanmış 17 senaryoluk grubu bütün log ve kimlikleriyle korundu; başarısız diğer grubun 17 senaryosu seri olarak baştan çalıştırıldı. İki gerçek başarılı grubun 34 senaryo / 86 komutluk birleşimi özgün doğrulama yordamıyla denetlendi. Önceki ana sürecin başarısızlığı değiştirilmedi. x64 ve x86 geçişleri de seri çalıştı; son koşunun bir saniye aralıklı ölçümlerinde en düşük boş alan 3.856.134.144 bayttı.

Kontrollü CPU ve yazılımsal Vulkan deneyleri, gerçek Windows oyunu veya fiziksel GPU çalıştırması değildir. Kurucu denetimleri Linux ortamındaki PowerShell ile gerçek paket dosyalarında çalıştırılır. İlgili sahiplik deneylerinde ASan/UBSan kullanıldı; ortam kısıtı nedeniyle LeakSanitizer kapalıydı. Özel NeuralHub host dosyasının kimliği doğrulandı, bu ortamda oyunla çalıştırılmadı.

rc2 öncesinde gönderilen Black Flag günlüğündeki son Daniel süreci 1.922 kayıt ve 1.922 GPU ilerlemesi bildiriyor. Bu, Daniel'in başlayabildiğini gösterir; her görüntünün ekrana kesintisiz ulaştığını göstermez. Örneklenmiş `public_output` ve `result_unavailable` satırlarından kesin başarı yüzdesi çıkarılmadı. Burada kanıtlanan yerel kuyruk hatası, oyundaki bütün boşlukların tek nedeni olarak sunulmaz.

## Kurulum ve deneme

1. Oyunu kapatıp ZIP'in tamamını oyun klasörünün dışında bir klasöre çıkar.
2. Paketin kökündeki `KUR.bat` ile mevcut kurulumda kullandığın oyun EXE'sini seç. Daniel taşıyıcısı da değiştiği için yükseltmeyi paket kurucusu yönetmeli.
3. Black Flag'de aynı model ve ayarlarla Daniel'i seç. Model hazır olduktan sonra çıktının sürekliliğini gözle. XeFG ayarlarını değiştirmek gerekmiyor.

Sonuç kötüleşirse `GERI-AL.bat`, önceki sürüm geçişini geri alır. Yeni denemede aralıklı çıktı sürerse o oturuma ait `OptiScaler` günlüğü, `amd_nr_frames.log` ve `daniel-mfg.log` yeni erteleme nedenleriyle birlikte incelenebilir.

Bu sürüm test adayıdır. Black Flag'deki gerçek görüntü sürekliliği ve FPS sonucu bu ortamda ölçülmedi.

## Dosya kimliği

Dosya: `Lemmylevni-1.04-rc2-Daniel-NR-Dahil.zip`  
Boyut: 517.942.396 bayt (493,95 MiB).  
SHA-256: `1c13db4e77c538ea121f1eb0c471905676dd4236efaf9ba85980f82cebc78ded`

Bu dosya, özgün sonlandırıcının oluşturduğu `Lemmylevni-1.04-NR-Dahil.zip` ile aynı baytlara sahiptir; yalnız indirme dosyasının adı rc2 ve Daniel odağını belirtecek şekilde değiştirildi. İç paket ve kurulum kimliği değişmedi.

Kaynak düzeltmesi ve RED/GREEN kanıtları [özel GitHub kaynak kaydında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/f523c2f932a5cf81a1bb0d8668c95a75aa6617c3/development/work-daniel-rc2-20261127-5366a76) korunur. Teslimin ham derleme, kurulum, inceleme ve arşiv kayıtları ayrı doğrulama arşivinde bulunur.
