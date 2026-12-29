# Oyun ayarı önerisi · ilk deney

2.1.22 kaynak kaydı `63312fbb` · 2.1.20 karşılaştırma kaydı `ad0e36ff` · 2.1.23 geliştirme kaydı `474d2682`

**Etkin ayarlar → Oyuna göre öneri (önizleme)** açılınca mevcut durum örneği okunur. Kullanıcı geçişi NR menüsünden değiştirebilir. Öneri katmanı ayar yazmaz. Otomatik uygulama, oyuncu profili kaydetme ve kalite sıralaması henüz yoktur.

- **Kimlik** · Mevcut oyun adı veya EXE dosyasının yalnız adı gösterilir. Ortak 32 bit köprü oyun kimliği olarak kabul edilmez. Sunum API’si özgün oyun API’sinden farklı olabilir.
- **Örnekler** · Tek görüntünün tekrarı sayılmaz. Aynı oturum, akış, çözünürlük, ağ, geçiş ve veri koşulları altında üç ayrı güncel kaynak gerekir. Geçerli model ve kare örnekleri bir saniyeden genç olmalıdır. Bu eşik tutarlılık kontrolüdür. Algısal üstünlük göstermez.
- **Çıktı** · Son görüntü, yükseltme öncesi ve sonrası, gerçek derinlik ve hareket, merkez ağırlıklı giriş, mevcut ağ ve Sade gücüne göre aynı sahnede denenebilecek bir değişiklik veya mevcut seçimi koruma gerekçesi gösterilir. Parlak çizgiyi ve hareket izini kendiliğinden ölçmez. RGB10 tek başına HDR veya SDR kanıtı sayılmaz.
- **Sınır** · Menü iş parçacığı mevcut durum verisini kullanır. GPU komutu, ek bekleme, dosya ve günlük yazımı yoktur. Değişiklikleri henüz Windows ve fiziksel GPU üzerinde doğrulamadık.

## Tekrar çalıştırma

Depo kökünde Linux ve C++20 ile çalıştırın.

```sh
g++ -std=c++20 -IOptiScaler -Wall -Wextra -Werror tests/lemmylevni2/game_advisor.cpp -o /tmp/game-advisor
/tmp/game-advisor
python3 -IB tests/lemmylevni2/status222.py
python3 -IB tests/lemmylevni2/timing_review217.py --restore-tree
```

İlk iki test karar kurallarını ve gerçek ImGui panelini sahte oturumlarla çalıştırır. Son test denetimli kaynakların kayıtlı önceki içeriklerine dönebildiğini doğrular. İlk iki sınavın geçmesi oyunda en iyi görüntünün seçildiği anlamına gelmez.

## Sonraki araştırma

Oyun kimliği ile çalışma koşullarını ayrı tutun. Yeni çözünürlük veya farklı API ile önceki tavsiyeyi yeniden değerlendirin. Gerçek ve üretilmiş kareleri ayırın. Kullanıcının tek ayarı kilitlemesini, karşılaştırmayı iptal etmesini ve önceki tercihine dönmesini destekleyin. Bir oyunu değerlendirme dışında bırakarak genellemeyi ölçün. Onaylanmamış hale ve iz denemelerini öneri motoruna eklemeyin.
