# Kane & Lynch: Dead Men — isteğe bağlı giriş düzeltmesi

Bu araç yalnız **ilk Kane & Lynch oyunu**, 32 bit ve **klavye/fare** kullanımı içindir. Ana Lemmylevni kurulumu bunu otomatik kurmaz. Oyun kimliği dosya adından tahmin edilmez: asıl oyun EXE dosyasını siz seçer ve ilk oyun olduğunu onaylarsınız.

Oyunun tekrarlı DirectInput `EnumDevices()` taramalarını sabit klavye/fare aygıtlarıyla değiştirir. Bu, gönderilen logdaki yaklaşık iki saniyelik takılmanın güçlü adaylarından biridir. Sizin oturumunuzda nedenin bu çağrı olduğu veya bu bileşenle takılmanın giderildiği doğrulanmadı. NR/FG seçenekleri ve oyun ayarları değiştirilmez.

## Kur

1. Oyunu kapatın. Bu klasörü ZIP'ten tamamen çıkarın.
2. **KUR.cmd** dosyasını açın.
3. İlk Kane & Lynch oyununun asıl EXE dosyasını seçin. `OptiScaler64/OptiScalerDx9Host.exe` dosyasını seçmeyin.
4. Klavye/fare kullanıyorsanız ekranda **KANE** yazın.

Oyun klasöründe `dinput8.dll` zaten varsa araç durur. Başka bir giriş modu veya ASI yükleyicisi silinmez, yeniden adlandırılmaz, üzerine yazılmaz. Aynı DLL kurulum kaydı olmadan bulunursa da sahiplenilmez. Bu durumda DLL'leri rastgele değiştirerek zincirlemeyin; mevcut dosya korunur.

## Geri al

Oyunu kapatın, **GERI-AL.cmd** dosyasını açıp aynı oyun EXE dosyasını seçin. Araç yalnız kendi kayıtlı, SHA-256 değeri eşleşen DLL'ini kaldırır. Sonradan değiştirilmiş DLL, tanınmayan dosya veya bozuk kayıt varsa durur. Ana paketin GERI-AL.bat dosyasından bağımsızdır: ana modu kaldırmadan önce bu isteğe bağlı bileşeni kendi GERI-AL.cmd dosyasıyla kaldırın.

Yarım kalan hazırlık kaydı geçerliyse GERI-AL.cmd temizleyebilir. Kesilmiş/geçersiz kayıt güvenli biçimde reddedilir; otomatik silme yapılmaz. Kayıt klasörünü elle silerseniz araç sahipliği doğrulayamaz. Sistem32/SysWOW64 dosyalarını değiştirmeyin.

## Kapsam ve sınırlar

- Özgün `geeky/dinput8wrapper` **v1.0.0.4**, değiştirilmemiş resmi DLL; lisans `LICENSE-geeky.txt`.
- Oyun kolu desteği yoktur. Bileşen DirectInput8'in sınırlı bölümünü uygular; tüm oyunlara kurulmaz.
- Windows/GPU/oyun testi yapılmadı. Buradaki testler kurulum, dosya koruma, hash ve geri alma davranışlarını denetler; DLL yürütmesi ve OptiScaler giriş kancalarıyla uyumluluk oyun üzerinde doğrulanmadı.
- Aynı bölümde aynı ayarlarla bileşen kapalı/açık karşılaştırılmalıdır. Menünün klavye/fareyi yakalaması, odak değişimi ve oyun kontrolü de denetlenmelidir. Sorun olursa bu bileşeni geri alın.
- Ana moddaki `d3d9.dll`, x86 köprüleri, NR modelleri ve ayarları değiştirilmez.

Kaynak: https://github.com/geeky/dinput8wrapper

Resmi sürüm: https://github.com/geeky/dinput8wrapper/releases/tag/v1.0.0.4

Dağıtılan DLL: https://github.com/geeky/dinput8wrapper/releases/download/v1.0.0.4/dinput8.dll

SHA-256: `5e4a5402c670d1e088ff9e96c44d0fba44b828b9b57af69f8fc88f4150e2c390` (339968 bayt). Bu, indirilen resmi dosyanın yerelde hesaplanan kimliğidir; yayıncının imzalı hash beyanı değildir. Yeniden derlenmiş veya oyun testi yapılmış gibi sunulmaz.
