# Lemmylevni 2.3 Ev Test Paketi r1

Bu kayıt, mevcut Lemmylevni 2.3 runtime'ını değiştirmeden evde oyun kabulünü
kolaylaştıran tam test paketinin kaynak kurtarma ve doğrulama kaydıdır.

## İndirme

- [Lemmylevni-2.3-Ev-Test-Paketi-r1.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-8d7aa66f36248191b32ef3c5b7d1b980_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal)
- Boyut: **347727633 bayt**
- SHA256: `c7bf8ebe08fb8252b82ad70739fba80c5411226ed8a86129732f85b2139d84f6`

Tam paket `Kurulum/` altında önceki 2.3 ürününü ve dışta ayrı test oturumu aracını
taşır. NR çözünürlüğü/modeli, FG/F5 tercihleri ve runtime dosyaları değiştirilmez.
Yeni motor veya alpha10 runtime'ı eklenmez; alpha10 incelemesinden gelen elle
denenecek kabul senaryoları test planına eklenmiştir.

[Ayrıntılı son kontrol raporu](https://chatgpt.com/library?file_id=libfile_fde3_f-01aeef91fbc48191b578076ee2e06b8c_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) aynı teslimin test, arşiv ve açık kabul sınırlarını kaydeder.

## Kullanım

1. ZIP'in tamamını oyun klasöründen ayrı bir klasöre çıkar.
2. Kurulum gerekiyorsa kökteki `KUR.bat` ile gerçek oyun EXE'sini seç.
3. `TEST-OTURUMU.bat` çalıştır; oyunu her zamanki yoluyla aç.
4. OptiScaler menüsünde `Türkçe tanılama raporu` → `Oyun testini başlat` seç.
5. Ayarları sabit tutarak test et; `Testi bitir ve sonucu yaz` ile raporu oluştur.
6. Rapor kaydı tamamlanınca oyunu kapat ve test penceresinde Enter'a bas.

Araç dosya kimliklerini ve bu oturumda yeni/değişmiş oyun raporlarını toplar;
kendiliğinden göndermez. Rapor bulunmadığında oyun testi başarılı sayılmaz.
Fiziksel RX 9070 XT, kullanıcının Windows 11 sistemi ve gerçek oyun kabulü açık.

## Doğrulama

Windows PowerShell **5.1.26100.33822 Desktop**, Windows Server 2025 runner:

- **37/37** dosya davranışı testi geçti.
- Üç PS1 dosyası gerçek 5.1 parser'ında hatasız ayrıştırıldı.
- Gerçek giriş noktası iki Enter girdisiyle **exit 0** verdi; tek sonuç ZIP'i
  oluştu, CRC doğruydu, sentetik oyun dosyaları değişmedi ve sonuç
  `oyun_kaniti_yok` olarak kaldı. Oyun veya DLL çalıştırılmadı.
- **28 ürün girdisi ve 3 helper kaynağı** koşu boyunca değişmedi.
- Dosya seçme penceresinin etkileşimli kullanımı ve fiziksel GPU sınanmadı.

[Windows koşusu 45052138765](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45052138765)
toplamda **failure** olarak kaldı: testler, giriş noktası ve kanıt üretme
adımları başarılı olsa da son GitHub artifact yüklemesi depolama kotası dolduğu
için başarısız oldu. Kanıt ZIP'i SHA bağlı job-log aktarımından geri alındı;
**31.957 bayt, 21 üye**, CRC ve tüm 20 manifest kaydı doğrulandı.
SHA256: `40ad15d2d31011378f2cd20128f68f02a9aafcb33c55e1c7e00b795a47ed09be`.
Bu yayın başarısızlığı test başarısızlığı diye sunulmadığı gibi workflow sonucu
da başarılı olarak değiştirilmedi.

Önceki koşu Windows Git satır sonu dönüşümü nedeniyle testlerden önce kimlik
kapısında durdu. Yalnız CI girdi dizininde `* -text` kullanılarak exact kaynak
byte'ları korundu. Kontroller gevşetilmedi, helper veya runtime kodu değişmedi.

Son paket incelemesi `evidence/final-package-review.json`, arşiv kimliği ve
teslim bilgileri `DELIVERY.json` içindedir.

## Kaynak kimliği ve kurtarma

| Kimlik | Değer |
|---|---|
| Dondurulmuş ürün runtime kaynağı | `a0674f5098cbf20cd5b397abcad5d9c543c1c973` |
| Son ek araç/paketleme kaynağı | `4c1922316a32ab3f2b43ae4963ad6f86e22816e2` |
| Son kaynak ağacı | `13f7d3c50d77da9e3794b4b4b84ab1981589b587` |
| Davranış testlerine bağlanan önceki kaynak | `9a56219f2564172ea010b0f33fb216420ad074a9` |
| Windows workflow commit'i | `92868b2ff6a4b37dc655b2ecc241dbd00b488ddb` |

Son kaynak commit'i yalnız test planına elle kabul senaryoları ekler.
Üç PS1 ve iki Python kod dosyası test edilen/incelemeden geçen kaynakla byte
byte aynıdır; `FINAL-SOURCE-MAPPING.json` bu bağı kaydeder. Windows workflow
commit'i kaynak kurtarma commit'inden ayrıdır; üç PS1'in tam SHA256'larıyla bağlıdır.

`source-after-23.bundle` **38.939 bayt**:
`93b34ec4e3bcd7d267662ae91615d9cc532e098a0b533d9bb753161e2ebfb822`.
Bu bir delta bundle'dır; önceki tam 2.3 kaynak ZIP'inin restore.py yöntemiyle
geri kurulmuş `a0674f5` tabanı gerekir. O depoda:

```sh
git bundle verify /path/to/source-after-23.bundle
git fetch /path/to/source-after-23.bundle refs/heads/work/lemmylevni-2.3-home-test-r1:refs/heads/recovery/home-test-r1
git switch recovery/home-test-r1
git rev-parse HEAD
```

Beklenen HEAD: `4c1922316a32ab3f2b43ae4963ad6f86e22816e2`.
Bu GitHub klasörünün commit'i taşıma/kurtarma kaydıdır; bundle'ın içerdiği yerel
kaynak Git geçmişini temsil eden commit ile aynı değildir.

Bu checkpoint `development/2.3/home-test-r1/final/` altında tutulur. Windows
workflow'un izlediği `development/2.3/home-test/**` ve workflow dosyası
değiştirilmez; checkpoint için aynı testleri yeniden çalıştırma gereği yoktur.
