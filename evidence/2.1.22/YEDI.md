# Yedi uyumluluk denetimi · 29 Aralık

Kaynak tabanı [8d03c649](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8d03c6499139ec4ce2cd30149d3f1e36befc648a). Bu çalışma Sade, varsayılan model, ayarların kalıcılığı ve XeMFG gecikme kurallarını korur. Denetimlerin sonuçları nihai kaynak kaydına ait koşularda belirlenir.

## 7 · Özel dosyalar

[RedOtter 2.4.3](https://github.com/TheAutomatic/dlss-5-amd-project/releases/tag/v2.4.3) ile bildirilen OptiScaler/custom kapsamı incelendi. Her iki mimaride paket dizini yalnız doğrulanmış listeden kopyalanıyor. x64 kaldırmada OptiScaler altındaki dosyaların ayrıca sabit bağımlılık listesinde yer alması gerekiyor. x86 kaldırıcı eski kayıtta geçen eş özete sahip bir oyuncu profilini kaldırabiliyordu. Kaldir.ps1 artık köprünün OptiScaler/custom dizinini silme ve yedek geri yazma işlemlerinden ayırıyor. Kökün altında boş dizin temizliği de yapılmıyor.

`tests/lemmylevni2/upgrade222.ps1` ikili dosyaları, iç içe klasörleri ve kullanıcı ayarlarını hem oyunda hem de 32 bit köprünün ana dizininde tutuyor. Eski adaydan güncelleme ve aynı sürüm kurulumu her iki mimaride de deneniyor. İşlem kesiliyor, eksilen model onarılıyor. Tam kaldırmadan hemen önce kullanıcı profilini yanlış sahiplenen, doğru özete sahip eski kayıt ekleniyor. Özel dosyalar, INI, oyun kaydı ve kullanıcı modeli aynı kalmalı. Paket dosyası kaldırılıp işlem günlüğü kapanmalı.
