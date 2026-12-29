# Yedi uyumluluk denetimi · 29 Aralık

Kaynak tabanı [8d03c649](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8d03c6499139ec4ce2cd30149d3f1e36befc648a). Bu çalışma Sade, varsayılan model, ayarların kalıcılığı ve XeMFG gecikme kurallarını korur. Denetimlerin sonuçları nihai kaynak kaydına ait koşularda belirlenir.

## 7 · Özel dosyalar

[RedOtter 2.4.3](https://github.com/TheAutomatic/dlss-5-amd-project/releases/tag/v2.4.3) ile bildirilen OptiScaler/custom kapsamı incelendi. Her iki mimaride paket dizini yalnız doğrulanmış listeden kopyalanıyor. x64 kaldırmada OptiScaler altındaki dosyaların ayrıca sabit bağımlılık listesinde yer alması gerekiyor. x86 kaldırıcı eski kayıtta geçen eş özete sahip bir oyuncu profilini kaldırabiliyordu. Kaldir.ps1 artık köprünün OptiScaler/custom dizinini silme ve yedek geri yazma işlemlerinden ayırıyor. Kökün altında boş dizin temizliği de yapılmıyor.

`tests/lemmylevni2/upgrade222.ps1` ikili dosyaları, iç içe klasörleri ve kullanıcı ayarlarını hem oyunda hem de 32 bit köprünün ana dizininde tutuyor. Eski adaydan güncelleme ve aynı sürüm kurulumu her iki mimaride de deneniyor. İşlem kesiliyor, eksilen model onarılıyor. Tam kaldırmadan hemen önce kullanıcı profilini yanlış sahiplenen, doğru özete sahip eski kayıt ekleniyor. Özel dosyalar, INI, oyun kaydı ve kullanıcı modeli aynı kalmalı. Paket dosyası kaldırılıp işlem günlüğü kapanmalı.

## 1 · Kamera ve derinlik

[OptiScaler kamera düzenlemesi](https://github.com/optiscaler/OptiScaler/commit/51092dba0d14946d848227300b26fd3b57860df2) ile aynı sorun alanı incelendi. Streamline ve NvngxFFX için yakını, uzağı ve dikey görüş açısını aynı karede geçerli matristen hesaplıyoruz. Normal ve ters derinlik, sonsuz uzak düzlem, sol ve sağ el sistemleri ile geçersiz matrisler ayrı sınanıyor. Eksik veride önceki karenin sonsuz düzlem işareti taşınmıyor. XeFG girdi dizininde yalnız dört dosyanın incelenmiş farkı kabul ediliyor. Bu fark geri alınınca dizinin tamamının eski kayıtla özdeş olması gerekiyor. Zamanlama, çarpan ve Sade kodları aynı.

## 2 · DX12 kuyruk ve liste ömrü

Kuyruk değişiminde eski nesnenin bırakılması ve bekleyen komut listelerinin çıkarılması sırasında geri çağrı aynı kilidi tekrar isteyebiliyordu. Sahiplik kilit altında güncelleniyor, geri çağrı yapabilecek bırakma işlemleri kilit dışında tamamlanıyor. Boş liste, aynı adres, birden çok iş parçacığı, yeniden giriş ve sıra testleri eklendi. 2.1.8 ile 100.000 kuyruk olayı karşılaştırılırken eski ve yeni izleyiciler kendi sürümleriyle derleniyor.

## 3 · Optimized model

Mevcut kurtarma ve bekleme kuralı korundu. A15 ve A16 iki Optimized modelde çözünürlük küçültmeyi, geçici RAM ve VRAM yetersizliğini, ilk yeniden denemeyi, aynı kuyruğu, ilk çözünürlüğe dönüşü ve doğru işlem sırasını sınıyor. Bunlar kaynak kodundan derlenen denetimli benzetimlerdir.

## 4 · NvngxFFX

Renk verisinin başlangıç noktası, hedef bölgesi ve biçimi farklı olabiliyor. Dönüşüm gerektiğinde bölge sınırları, siyah bantlar, BGRA, sRGB, doğrusal alfa, HDR, derinlik ve hareket vektörleri ayrı işleniyor. Uyumlu tam karede doğrudan yol korunuyor. C++ düzenekleri ile üretimdeki HLSL ve gömülü DXBC için WARP üzerinde altışar geri okuma denetleniyor.

## 5 · OpenSR

[RedOtter 2.4.4](https://github.com/TheAutomatic/dlss-5-amd-project/releases/tag/v2.4.4) ile bildirilen 0.1.7 ACO sürümü farklı bir dağıtımdır. [OpenSR-ACO](https://github.com/TheAutomatic/OpenSR-ACO/tree/c427280817a7db5e46ac6709ad675c2e85e9e46d) kodu ve ikili dosyaları alınmadı. GPL uyumlu [OpenNeuralRendering 0.1.6](https://github.com/OpenNeuralRendering/OpenSR/tree/2258f200663f26ff769cd42d044af2fd8c3b83c8) sabit kaynaktan derleniyor. Bizim pakette ASI kapalı. DLL bağlanırken D3D12 ve DXGI yüklemesi ilk kullanıma erteleniyor. Gerçek DLL içe aktarma tabloları ile altı bozuk örnek denetleniyor. Where Winds Meet açılışı ve 0.1.7 ile tam davranış eşliği sınanmadı.

## 6 · XeLL

[Zamanlama değişikliği](https://github.com/optiscaler/OptiScaler/commit/17fca3b9746a606f75f21b4c421c22468a50cd01) 24 yapay sırada mevcut davranışla karşılaştırıldı. Final Fantasy XVI için aynı iş parçacığında üç fark var. 2.048 yuva kontrolü bu deneyin parçası. Girişten ekrana gecikme kazancı ölçülmediği için üründeki çalışma sırası ve gecikme ayarları korundu.
