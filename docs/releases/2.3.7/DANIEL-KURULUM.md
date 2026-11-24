# Daniel NR kurulumu — model paketin içinde

NR, **Neural Rendering** anlamına gelir: görüntünün hazır bir yapay zekâ modeliyle yeniden işlenmesi. Bu pakette gereken model kaynağı vardır:

`Ekler/NeuralHub-NR/nvngx_dlssnr.dll`

Dosya NVIDIA DLSSNR **310.9.16.0**, 266.424.944 bayttır. Model eğitmeniz veya dosyayı ayrıca indirmeniz gerekmez.

## Bir kez yapılacak kurulum

1. Oyunu kapatın. Lemmylevni için paketin kökündeki `KUR.bat` dosyasını çalıştırıp oyun EXE'sini seçin.
2. NeuralHub 0.10.0-pre.1 zaten kuruluysa onu açın. İlk kurulumda `Ekler/NeuralHub_v0.10.0-pre.1.zip` içindeki özgün kurucuyu çalıştırın, ardından NeuralHub'ı açın.
3. NeuralHub'da **Ayarlar → İçe aktar** bölümünden `Ekler/NeuralHub-NR/nvngx_dlssnr.dll` dosyasını seçin. Menü İngilizceyse **Settings → Import** yolunu kullanın.
4. Daniel FG zaten kuruluysa NR'yi aynı NeuralHub kurulumuna içe aktarın. NR ve FG kayıtları aynı veri klasöründe bulunmalıdır. Mevcut FG kaydını silmeyin. Oyuna ayrıca NeuralHub mod yükleyicisi kurmanız gerekmez; oyun kurulumunu Lemmylevni'nin `KUR.bat` aracı yönetir.
5. Oyunu açın. Lemmylevni'nin **Neural Rendering** sayfasında dosyaları denetleyin ve **Daniel** motorunu seçin. Ayarları kaydedip oyunu yeniden başlatın.

Kurulumdan sonra NeuralHub penceresini sürekli açık tutmanız gerekmez. Model kaynak DLL'sini doğrudan oyun EXE'sinin yanına kopyalamayın; içe aktarma yolunu kullanın.

## Önceki 2.3.6 / 2.3.7 NR dahil kurulumundan geçiş

Oyun kapalıyken yeni arşivin `KUR.bat` dosyasını çalıştırıp aynı oyun EXE'sini seçin. NeuralHub NR kaydı zaten görünüyorsa tekrar içe aktarma gerekmez. Daniel motorunu seçtikten sonra ayarları kaydedin ve oyunu yeniden başlatın. `GERI-AL.bat` önceki kuruluma dönmenizi sağlar.

## Oyun içinde Daniel ayarları

**Daniel hesaplama kalitesi**, **Daniel geçiş sayısı**, **Daniel yapı
yoğunluğu** ve **Daniel ton yoğunluğu** bu düzeltmede canlı ayar yoluna
bağlıdır. Kalite seçimi tamamlanınca, sürgüler ise bırakılınca birlikte
iletilir. Sürgüyü tutarken menüyü kapatmak da son değeri bir kez iletir.
Başarısız iletim görünür; **Daniel ayarlarını yeniden ilet** aynı
isteği tekrar dener. Durum sayfasındaki **İletilen** değerler son doğrulanmış
dosya yayınıdır; görüntünün yeni ayarla işlendiğine ilişkin GPU ölçümü değildir.

NeuralHub yeni değerleri kendi sunum döngüsündeki ayar denetiminde alır;
duvar saati gecikmesi garanti edilmez. Kalite için yeni pipeline gerektiğinde
motor bunu hazırlarken NR geçici durabilir. **Ayarları Kaydet** mevcut
tercihleri sonraki açılış için saklar. **NR motoru seçimi** aynı şekilde
canlı değişmez; onu kaydettikten sonra oyunu yeniden başlatın.

## Mevcut özel veri yolu kullanılıyorsa

Lemmylevni'de `[DanielMFG]` altında özel `DataPath` tanımlıysa bu yol NeuralHub'ın içe aktardığı NR ve mevcut FG kayıtlarını içeren **aynı** veri klasörünü göstermelidir. `RuntimePath` ise 0.10 host klasörünü gösterir. NR için `index.ini` içindeki `[nr]`, FG için `[fg]` kayıtları ve bunların dosyaları gerekir. Kurucu kişisel model dizinini veya bu ayarları kendiliğinden değiştirmez.

Otomatik arama, çalışan x64 çekirdeğin yanındaki `DanielMFG/runtime` ve `DanielMFG/data` yollarını, ardından eski OptiScaler konumundaki `DanielMFG` klasörünü ve kayıtlı NeuralHub kurulumunu kullanır. 32 bit oyunlarda host ayrı x64 yardımcıda çalışır; veri yolunun o yardımcıdan erişilebilir olması gerekir.

NR ve FG birlikte seçiliyken içe aktardığınız NR görünmüyorsa oyun yanında veya eski OptiScaler konumunda yalnız FG kaydı olan bir klasör önce seçilmiş olabilir. `[DanielMFG]` altındaki `DataPath` değerini iki kaydı birlikte içeren NeuralHub veri klasörüne ayarlayın.

## Dosya kimliği ve doğrulama sınırı

- NR modeli: `nvngx_dlssnr.dll`, sürüm **310.9.16.0**; SHA-256 `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f`.
- Modelin resmî kaynağı: [NVIDIA RTX Remix 1.6.1 x64](https://github.com/NVIDIAGameWorks/rtx-remix/releases/tag/remix-1.6.1). Özgün bildirimler modelin klasöründedir.
- NeuralHub 0.10.0-pre.1 host kimliği: 15.724.544 bayt, ABI 1; SHA-256 `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`.

Model dosyasının yayıncı envanteri ve imzası doğrulandı. NeuralHub'ın bu modeli fiziksel AMD kartında çalıştırdığına veya oyunda FPS kazanımı sağladığına ilişkin yeni ölçüm yoktur. Ayrıntılar `OLCUM.md` dosyasındadır.
