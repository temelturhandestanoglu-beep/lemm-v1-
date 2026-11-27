# Lemmylevni 1.1 — kaynak kurtarma kaydı

Bu dizin Mochi v0.1.0 geçişinin gerçek ürün kaynak geçmişini korur. Bu GitHub deposu bir kontrol/kurtarma deposudur; buradaki kontrol commit'i ürünün C++ kaynak commit'i değildir. Ürün ve test tesliminin sonuçları ayrıca DELIVERY.json ile kaydedilir.

## Kaynak kimliği

- Ürün commit'i: `ae499825672de77e17d31c022c0082edf8725b74`.
- Ürün tree: `bcf443efc81591b80a88d4e46f3f1a13b3a16f78`.
- Erişilebilir geçmiş: 357 commit; shallow olmayan kaynak.
- İzlenen dosya: 11.699.
- Canonical kaynak manifesti SHA-256: `eb0789b9964c7305216a647595d699e5b9ffbe7ca7375d640028debc7d7a9700`.
- Önceki ürün: 1.04 rc2, `5366a762494729e3e8c5c15e19392a5218b1ee59`.
- Resmî Mochi v0.1.0: `a0b75c37f9cb78d59fee830301607f1a5f72c875`.
- Saf resmî kaynak aktarımı: `05fa4e0ae10db5abe53692f4629d77a2b279c96e`, tree `20b0b9597ed3d3d5b76a982853f09cd9aa1758a7`.

## Kurtarma önkoşulu

Önce 1.04 rc2 ürün kaynağını ve önceki gerçek geçmişini mevcut kurtarma zincirinden geri alın. Başlangıç kaydı: `development/work-daniel-rc2-20261127-5366a76/README.md`, kontrol commit'i `03f47e8efbdc287d2a0f755a021060efd7c08b78`. Ürün commit'inin doğrudan bu GitHub deposunda normal bir dal olduğu varsayılmamalıdır.

Resmî kaynak, [DLSSNR-AMD sabit commit'inden](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/a0b75c37f9cb78d59fee830301607f1a5f72c875) ayrı bir dizine çıkarılmalıdır. Kurtarma aracı kullanılan her kaynak dosyasının gerçek Git blob kimliğini ve ortaya çıkan tam import tree/commit kimliğini doğrular; benzer adlı başka sürüm kabul edilmez.

## Bu dizindeki dosyalar

| Dosya | İşlev |
|---|---|
| `recover-mochi110-import.py` | Önceki ürün üzerine sabit resmî kaynak import commit'ini yeniden oluşturur. Özel geçici Git index kullanır; mevcut çalışma ağacını, index'i veya dalları değiştirmez. |
| `mochi110-import.json.gz.b64` | Import metadata ve az sayıdaki ek metin dosyası. Base64 çözüldüğünde 296.482 bayt gzip. |
| `source-ae49982.bundle.b64` | Import sonrasındaki gerçek ürün commit/tree/blob geçmişi. Base64 çözüldüğünde 612.761 bayt Git bundle. |

Çözülen import gzip SHA-256: `b8757660fce6f4b4486ccd8ac900f5f3e658670d9457868649d7e1d2ea37e0c1`.

Çözülen bundle SHA-256: `727e115717b69bd1a40a667ad59d4bc96e497b8aa5fc12f3d207cd79be4cf8fa`.

Bundle'ın tek önkoşulu saf import commit'i `05fa4e0ae10db5abe53692f4629d77a2b279c96e`'dir. Tek başına tam kaynak arşivi değildir. Önceki kaynak geçmişi ve sabit resmî kaynak dosyaları gereklidir.

## Sıra

1. Önceki ürün geçmişini geri alın; `5366a762494729e3e8c5c15e19392a5218b1ee59` commit'inin varlığını doğrulayın.
2. İki `.b64` dosyasını base64 çözün; yukarıdaki boyutları ve SHA-256 değerlerini kontrol edin.
3. `python3 recover-mochi110-import.py restore --repo /tam/yol/urun-deposu --official-source /tam/yol/resmi-kaynak --metadata /tam/yol/mochi110-import.json.gz` komutunu çalıştırın.
4. Ürün deposunda `git bundle verify /tam/yol/source-ae49982.bundle` çalıştırın.
5. Ürün deposunda `git fetch /tam/yol/source-ae49982.bundle HEAD:refs/heads/mochi-1.1-recovered` çalıştırın. Var olan çalışma dalını zorla değiştirmeyin.
6. Kurtarılan dalı ayrı çalışma ağacında açın; HEAD, tree ve `packaging/h025/rebuild/source_identity.py` içindeki `source_snapshot` / `snapshot_digest` ile bütün kaynak dosyalarını doğrulayın.

Kaynak kurtarma başarısı tek başına fiziksel Windows/GPU/oyun kabulü anlamına gelmez. Ürün paketi, CPU iş akışı, derleme, kurulum ve gerçek model dosyalarıyla yaşam döngüsü kanıtları kendi kesin kaynak ve dosya kimlikleriyle kaydedilir.

## Ayrı test yürütücüsü

Ürün commit'i değişmeden, dört yükseltme senaryosunun geçici staging dizinini ayrı dosya sistemine yerleştiren test dalı `deb3e33f69be863221c68306891deb930c52b573` kullanılır. Bu dal yalnız `test_install_matrix.py` içindeki geçici dizin seçimini değiştirir; bütün senaryolar, gerçek kurucu komutları ve doğrulamalar korunur. Ürün derlemeleri bu test dalından yapılmamıştır.

Kurulum matrisi 36 genel/temiz-kurulum vakası, 2 x64/DX9 yükseltmesi ve 2 DXGI/OpenGL yükseltmesi olarak ayrı geçici oyun dizinlerinde çalıştırılır. Son iki yükseltme grubu, diğer büyük kurulum koşuları tamamlandıktan sonra ayrı oyun ve staging alanlarıyla paralel yürütülür. Her grup dokuzar komutluk iki tam senaryoyu baştan çalıştırır; geçmiş transaction kopyaları silinmez.

İlk iki başarısız yükseltme denemesi yalnız ek hata kanıtı olarak saklanır ve son kabul kapsamına alınmaz. Son birleştirme 40 vaka ve 88 gerçek komutun tamamını, ayrıca ayrı Mochi yaşam döngüsünün 4 senaryo ve 22 komutunu doğrular. Kesin sonuçlar ve dosya kimlikleri teslimden sonra DELIVERY.json içinde yer alır. Test kanıtları, bağımsız incelemeler, gerçek süreç makbuzları ve örneklenen kaynak kullanımı kendi özgün kimlikleriyle korunur.
