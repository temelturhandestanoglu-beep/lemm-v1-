# Lemmylevni 1.1.3 — temiz derleme ve teslim

Bu tarif mühürlü 1.1.2 paketinden 1.1.3 üretir. Kaynakta kalan maddeler B1, B2, B3, B5, B6 ve B7'dir. B1/B3/B6 kısmi; B4 iki başarısız kabul denemesinden sonra geri alınmıştır. Kısmi kapsam metadata ve OKU belgesinde korunur. `PARTIAL`, test veya derleme hatasını geçerli sayan bir istisna değildir.

## Sıra

1. Kaynaktaki sabit araç zincirini `packaging/toolchain/bootstrap-pinned.py` ile kur; kilit dosyalarındaki URL/SHA-256 değerlerini koru. SDK'yı kilitli manifest ve xwin 0.10.0 ile hazırla.
2. `work/lemmylevni-1.1.3` dalında temiz, tam commit kimliği kullan. Taban `13618158c033429e921c77a0c854d4480dc97499` olmalıdır.
3. `run_cpu.py --repo ... --revision ... --out ...` ile workflow'daki 53 grubun tamamını çalıştır. `run_items.py --repo ... --revision ... --terminal ... --out ... --execute`, SHA ile bağlı B1–B7 kararlarından seçilen gerçek son testleri çalıştırır. Terminal dosyasının arayüzü `items.schema.json` ve `run_items.py` içindedir; şablon veya tahmini sonuç kabul edilmez.
4. Aynı temiz commit üzerinde `run_native.py --repo ... --revision ... --tools-root ... --cpu ... --items ... --out ... --execute` çağır. Dokuz tarif sırayla, yeni çıktı klasörlerinde on owned PE rolü üretir. Komut günlükleri ve gerçek PE kaynak ağacı doğrulanır; beklenen 348 clang compile çağrısına çekirdeğin 284 birimi ve PCH, native'in 42 ana birimi, üç Vulkan yardımcı birimi ve probe dahildir. Vendor statik kütüphaneleri veya vendor ikilileri bu sayı içinde kaynak derlenmiş sayılmaz.
5. `release.py assemble` aynı kaynak/test/build kanıtlarını doğrular; yalnız izin verilen owned ikilileri, kurucu metadata/mühürlerini ve belgeleri değiştirir. Tabanın bütün diğer dosyaları SHA-256 ile aynı kalmalıdır.
6. Mühürlü aday üzerinde `test_install.py` ile 12 senaryo/42 PowerShell işlemini; `test_installer_defaults.py` ile 32 profil sınırını çalıştır. Son paket testinde `--apply-draft-adapter` kullanılmaz.
7. `release.py archive` ve `release.py source`, gerçek ZIP baytlarını yeniden okuyarak doğrular; Git bundle üretmez. Paket dosyası `Lemmylevni-1.1.3-Tam.zip`, kaynak dosyası `Lemmylevni-1.1.3-Kaynak.zip` olmalıdır.

Komutların tam seçenekleri `--help` ile gösterilir. Test/build çıktıları kaynak ağacının dışında tutulur. Çıktı dizinleri yeni olmalıdır; var olan artefaktlar sessizce üzerine yazılmaz. Koşuculara `--execute` verilmezse yalnız plan gösterilir.

## Yeni etkin varsayılanlar

| Bölüm | Anahtar | Değer |
|---|---|---|
| DlssNr | F5ConfidenceEnterPercent | 15 |
| DlssNr | F5ConfidenceExitPercent | 10 |
| FrameGen | LemmylevniXeFgPacing | auto |

Mevcut kullanıcı değerleri korunur. `auto` pacing için eski davranışı korur; `off` bu pacing yolunu atlar. `on` mevcut sağlayıcı/ExtraPacing uyumluluk politikasını zorlamaz. B4 geri alındığından kurucu yeni `NrPresentWaitCapMs` satırı eklemez; mevcut kullanıcı satırı silinmez. XeMFG `auto` mevcut değeri korur, `legacy=0`, `modern=2` olarak kalır.

## Kanıt sınırı

CPU fixture'ları, Linux PowerShell kurulum testleri, Windows hedefli çapraz derleme, Windows çalıştırma ve fiziksel GPU/oyun testleri ayrı sonuçlardır. Bu tarif veya hazırlık testlerinin varlığı ürünün derlendiğini ya da oyunda çalıştığını kanıtlamaz. Son rapor gerçek komut çıktıları ve hashlerle oluşturulmalıdır.

GitHub'daki yama dosyaları bir kurtarma kaydıdır; kaynak commit'inin normal push ile yayımlandığı anlamına gelmez. Başka bir kaynaktan nesne önbelleği veya vendor binary değişikliği kabul edilmez.
