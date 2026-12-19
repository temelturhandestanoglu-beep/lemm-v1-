# 2.1.17 · Görüntü korumasının ilk kullanıma hazırlanması

Windows’ta desteklenen görüntü korumaları için hazırlık varsayılan olarak açıktır. Kurucu veya menü ayarı gerekmez. Sorun halinde oyunu başlatmadan önce `LEMMY_GUARD_WARMUP=0` ayarlanır. Otomatik kullanıma dönmek için değişken kaldırılıp oyun yeniden başlatılır. `1` açık anlamına gelir. Boş, geçersiz veya okunamayan bir değer hazırlığı kapatır. Yalnız gömülü DXBC içeren derlemelerde çalışır. Wine ve Proton’da iki çağrı noktası da hazırlığı atlar.

[SR yolu](../../OptiScaler/dlssnr/amd/AmdBridge.cpp) parlak kenar koruması açıksa, [Present yolu](../../OptiScaler/dlssnr/amd/PresentExperimental.h) ilk ağ başlatılırken ilgili ayarlar açıksa hazırlık ister. [Görüntü koruması](../../OptiScaler/dlssnr/amd/GoruntuKoruma.h) aynı cihazda kendi kök imzasını ve hesaplama işlem hatlarını (PSO) oluşturur. HLSL kaynakları, derlenmiş kod seçimi, doku boyutları ve GPU komutları değişmedi. Oyunun kendi gölgelendiricilerine ve ağın derlenmesine müdahale etmez.

| Etkin yol | Hazırlanabilen PSO sayısı |
|---|---:|
| SR parlak kenar koruması | 1 |
| Present temel koruma | 3 |
| Present HUD veya zamansal geçmiş, ton ve renk sadakati kapalı | 4 |
| Yukarıdaki geçmiş ve eski sahne renk ayarı | 5 |
| Tek başına ton ve renk eşleme | 6 |

Başka bir korumanın ardından gelen ton ve renk eşlemesi ayrı bir örnekte çalışır. O ikinci örnek ilk kullanımda hazırlanır. Tabloya kök imza ve her zamanki gibi çağıran iş parçacığında oluşturulan tanımlayıcı yığını dahil değildir.

## Eşzamanlılık ve sınırlar

[Windows iş parçacığı havuzuna](../../OptiScaler/dlssnr/amd/WarmWork217.h) modül başına bekleyen veya çalışan toplam bir düşük öncelikli iş verilir. Yer doluysa yeni iş atlanır. İş oluşturulduktan 64 ms sonra yeni adım başlatılmaz. Bu sınır, sürücü içinde devam eden bir çağrının bitiş süresini garanti etmez.

İş kendi cihaz ve DLL referanslarını tutar. Oyun dokularına, ayarlara veya komut listesine erişmez. Her tamamlanan nesne ayrı yayımlanır. İlk kullanım yeni adımları durdurup hazır parçaları alır. Eksikler aynı karede olağan yoldan oluşturulur. Hata olursa yalnız olağan yolun hata yönetimi özelliği kapatabilir. Sahip erken yok edilirse iş iptal edilir. Kapanışta iş parçacığı beklenmez, ek GPU sinyali veya beklemesi yoktur. Geç kalınırsa o sırada sürücüye girmiş bir işlem iki kez yapılabilir. Bir sürücü kendi çağrılarını sıraya koyabilir.

## Doğrulama

[Linux testi](../../tests/lemmylevni2/warm217.py) üretimin C++ hazırlık, devir, kök imza ve DXBC seçim kodunu sayım yapan Windows ve D3D12 taklitleriyle çalıştırır. 2.1.16 `1a44bfe` ve ilk 2.1.17 adayı `03e7785` ortam değişkeni yokken ilk SR kullanımında çağıran iş parçacığında bir kök imza ve bir PSO oluşturdu. Hazırlık zamanında bitince adayda bu iki çağrı arka planda gerçekleşti. Toplam iş sayısı aynı kaldı.

```sh
python3 -B tests/lemmylevni2/warm217.py --root ../base216
python3 -B tests/lemmylevni2/warm217.py
```

İlk komut beklenen başarısızlığı, ikincisi başarıyı verdi. Varsayılan ve açık kullanım, kapatma, boş ve geçersiz değerler, okuma hatası ve önceki Windows hata kodunun korunması SR ve Present üzerinde 14 denemeyle doğrulandı. Beş plan, yedi ayrı aşamada hata, istisna ve süre sınırı, 256 eşzamanlı devir denemesi, karışık ayarlar, kapalı seçenek, dolu havuz ve erken nesne yıkımı sınandı. Her aşamada yapay sürücü çağrısı durduruldu. Ön plandaki oluşturma, sürücü çağrısının devam etmesine izin verilmeden önce tamamlandı. ASan ve UBSan kullanıldı. Yerel ortamda `ptrace` yüzünden yalnız sızıntı denetimi `ASAN_OPTIONS=detect_leaks=0` ile kapatıldı.

[Windows WARP testi](../../tests/lemmylevni2/warm217_warp.py) gerçek D3D12 nesnelerinin devralındığını doğrular ve otomatik hazırlık ile açıkça kapatılmış hazırlık arasında beş senaryoda 50 FP16 çıktıyı ve 20 HUD maskesini bayt bayt karşılaştırır. Bu test Linux’ta çalıştırılmadı. Gerçek ekran kartında kare süresi veya FPS kazancı ölçülmedi.

```bat
powershell -NoProfile -ExecutionPolicy Bypass -File tools\gen_nr_guard.ps1 -OutputDirectory "%TEMP%\guard217"
python -X utf8 -I -B tests/lemmylevni2/warm217_warp.py "%TEMP%\guard217"
```
