# Lemmylevni — ajan çalışma rehberi

Bu dosya depo rehberinin parçasıdır; ürün kaynak dalının içeriğini değiştirmez. Yerel ajan kullanırken bu dosyayı araç tarafından desteklenen harici talimat konumuna kopyala. Kaynak bütünlüğü testi sırasında kaynak ağacına yeni talimat dosyası ekleme. Güncel iş emri bu rehberden önceliklidir.

## Çalışma sınırları
- Türkçe iletişim kur. Önce iş emrini, sonra ilgili kaynak dosyalarını oku. İstenmeyen kapsamı genişletme.
- İşe başlamadan `pwd`, `git branch --show-current`, `git rev-parse HEAD`, `git status --short` sonuçlarını kaydet.
- `ana` dokümantasyon dalıdır; derlenebilir kaynak değildir. 1.1.6 tabanı `kaynak/1.1.6`, commit `401258c262274875673f86e016c39757b64eed04`.
- Yalnız izin verilen çalışma dalında ilerle. Kaynak, arşiv ve yayın referanslarını taşıma; force-push, dal silme ve yayınlama yapma. İş emrindeki yetki sınırları geçerlidir.
- Aynı checkout üzerinde birden fazla yazan ajan çalıştırma. Test sırasında kaynak ve testleri değiştirme.
- Kaynak kodu veya üçüncü taraf paketlerini harici servislere göndermeden önce yetkiyi kontrol et. Anahtarları ve kimlik bilgilerini loglama.

## Kanıt ve teknik kararlar
1. Önce dosya, fonksiyon, satır ve mevcut davranışı göster. Çağıran ve çağrılan fonksiyonları oku; yalnız fonksiyon adından davranış çıkarma.
2. Kesin hata, olası risk ve bilinmeyen durumu ayır. Zaten mevcut olan çözümü yeni yama diye önerme.
3. GPU/CPU paralelliği, fence değerleri, queue ownership, COM ömrü, allocator yeniden kullanımı, resource state ve slot kimliğini birlikte değerlendir. Her kareye bloklayıcı CPU fence beklemesi eklemeyi varsayılan çözüm olarak kullanma; bağımlılık ve kuyruk sıralamasını kanıtla.
4. Küçük ve izole değişiklik yap. Düzeltme öncesi başarısız (RED), sonrası başarılı (GREEN) test üret; mevcut kabul kriterlerini gevşetme.
5. NR/FG/F5 kombinasyonları, DX9 x86 köprüsü ve Vulkan/OpenGL yollarında geriye uyumluluğu koru. Üretici SDK/lisans sınırlarını aşma.
6. Her adım sonunda diff, test çıkış kodu ve kanıtı raporla. Bir test geçmezse sürüm üretme. CPU testi gerçek GPU/oyun testi değildir.

## 1.1.6 taban doğrulaması (WSL örneği)
Araçların sabit sürümlerini ve yollarını önceden doğrula. Aşağıdaki komutlar örnekteki ortam içindir; çıktı yolları ayrı tutulur.

```bash
cd /workspace/lemmylevni-src
python3 packaging/h025/rebuild/build-optiscaler-cross.py --repo "$PWD" --out /workspace/out/core --tools-root /workspace/lemmylevni-tools --jobs 8 --shader-verify-only
python3 packaging/h025/rebuild/build-mochizuki-cross.py --repo "$PWD" --out /workspace/out/mochi --tools-root /workspace/lemmylevni-tools --glslang /workspace/lemmylevni-tools/glslang/bin/glslang --jobs 8
```

İlk komut mevcut shader bytecode doğrulaması içindir, yeni shader derlendiği anlamına gelmez. Her derleme için gerçek çıkış kodunu ve build-result kaydını kontrol et.

CPU koşucusu 1.1.6 için **yerel** `work/lemmylevni-1.1.6` dalını, doğru commit'i ve temiz ağacı zorunlu kılar. Uzak çalışma dalını bu amaçla değiştirme. Koşmadan önce mevcut işlemleri kontrol et; çıktı dizini mevcut olmamalıdır. 

```bash
python3 packaging/v116/run_cpu.py --repo "$PWD" --out "/workspace/out/cpu-$(date +%Y%m%d-%H%M%S)" --workers 2 --revision "$(git rev-parse HEAD)"
```

PowerShell 7, sabit DXC, lavapipe, OpenSSL geliştirme başlıkları ve diğer iş emri bağımlılıklarını doğrula. Root olarak test çalıştırma. `results.json` içinde 53/53 başarı, kaynak bütünlüğü ve grup kayıtlarını doğrula. DLL SHA-256 değerini ve PE sürümünü ilgili yayınla karşılaştır; farklı hash'i açıklamadan eşleşti deme.

## Yerel model disiplini
- Bir görevde bir bileşene odaklan. Önce ilgili dosyaları seç; büyük ikili dosyaları, eski logları ve tüm üçüncü taraf ağacını gereksiz yere okuma.
- Uzun işlemde PID, log ve gerçek çıkış kodunu tut; süreç bitmeden başarılı deme.
- Ajanın araç çıktısı eksikse yeniden doğrula. Varsayım üzerine kod yazma.
- Yeni özellikte upstream commit, lisans, bağımlılık ve test planını kaydet.
- Son rapor: değişen dosyalar, commit, geçilen/başarısız testler, kanıt yolları, yapılmayan GPU/oyun testleri ve açık riskler.
