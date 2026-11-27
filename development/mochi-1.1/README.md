# Lemmylevni 1.1 — kaynak kurtarma kaydı

Bu dizin Mochi v0.1.0 geçişinin gerçek ürün kaynak geçmişini korur. Bu GitHub deposu bir kontrol/kurtarma deposudur; buradaki kontrol commit'i ürünün C++ kaynak commit'i değildir. Ürün ve test tesliminin sonuçları ayrıca DELIVERY.json ile kaydedilir.

## Kaynak kimliği

- Ürün commit'i: `7996562ab518194758f1ad340e5fa6690d911927`.
- Ürün tree: `e0a4bf09342b700612c418a1a2e5bd1c1646bae0`.
- Erişilebilir geçmiş: 354 commit; shallow olmayan kaynak.
- İzlenen dosya: 11.697.
- Canonical kaynak manifesti SHA-256: `a0a999a0908658851d49602595b6e05de2a6d6ce93a640efcd959e1a534e45fa`.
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
| `source-7996562.bundle.b64` | Import sonrasındaki gerçek ürün commit/tree/blob geçmişi. Base64 çözüldüğünde 584.738 bayt Git bundle. |

Çözülen import gzip SHA-256: `b8757660fce6f4b4486ccd8ac900f5f3e658670d9457868649d7e1d2ea37e0c1`.

Çözülen bundle SHA-256: `573ebc40aab29c99534566defc4497303158ae4c5fdef0a5e73128b726a05a69`.

Bundle'ın tek önkoşulu saf import commit'i `05fa4e0ae10db5abe53692f4629d77a2b279c96e`'dir. Tek başına tam kaynak arşivi değildir. Önceki kaynak geçmişi ve sabit resmî kaynak dosyaları gereklidir.

## Sıra

1. Önceki ürün geçmişini geri alın; `5366a762494729e3e8c5c15e19392a5218b1ee59` commit'inin varlığını doğrulayın.
2. İki `.b64` dosyasını base64 çözün; yukarıdaki boyutları ve SHA-256 değerlerini kontrol edin.
3. `python3 recover-mochi110-import.py restore --repo /tam/yol/urun-deposu --official-source /tam/yol/resmi-kaynak --metadata /tam/yol/mochi110-import.json.gz` komutunu çalıştırın.
4. Ürün deposunda `git bundle verify /tam/yol/source-7996562.bundle` çalıştırın.
5. Ürün deposunda `git fetch /tam/yol/source-7996562.bundle HEAD:refs/heads/mochi-1.1-recovered` çalıştırın. Var olan çalışma dalını zorla değiştirmeyin.
6. Kurtarılan dalı ayrı çalışma ağacında açın; HEAD, tree ve `packaging/h025/rebuild/source_identity.py` içindeki `source_snapshot` / `snapshot_digest` ile bütün kaynak dosyalarını doğrulayın.

Kaynak kurtarma başarısı tek başına fiziksel Windows/GPU/oyun kabulü anlamına gelmez. Ürün paketi, CPU iş akışı, derleme, kurulum ve gerçek model dosyalarıyla yaşam döngüsü kanıtları kendi kesin kaynak ve dosya kimlikleriyle kaydedilir.
