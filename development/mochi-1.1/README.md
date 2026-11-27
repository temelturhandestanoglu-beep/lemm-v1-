# Lemmylevni 1.1 — kaynak kurtarma kaydı

Bu dizin Mochi v0.1.0 geçişinin gerçek ürün kaynak geçmişini korur. Bu GitHub deposu bir kontrol/kurtarma deposudur; buradaki kontrol commit'i ürünün C++ kaynak commit'i değildir. Ürün ve test tesliminin sonuçları ayrıca DELIVERY.json ile kaydedilir.

## Kaynak kimliği

- Ürün commit'i: `d7b4c04dbacb171622ecb02481867c99a5d55ca5`.
- Ürün tree: `9aeba04fa84a8636e181057ec2b7c0ec7e41adbc`.
- Erişilebilir geçmiş: 356 commit; shallow olmayan kaynak.
- İzlenen dosya: 11.699.
- Canonical kaynak manifesti SHA-256: `1874fe5cf4ac3b868627382b42eeb2db6e99bae3f9cd7c54ce96a1107de9e61c`.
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
| `source-d7b4c04.bundle.b64` | Import sonrasındaki gerçek ürün commit/tree/blob geçmişi. Base64 çözüldüğünde 610.954 bayt Git bundle. |

Çözülen import gzip SHA-256: `b8757660fce6f4b4486ccd8ac900f5f3e658670d9457868649d7e1d2ea37e0c1`.

Çözülen bundle SHA-256: `6b855daf23bd0ae54217652e0c9f7995973ad7df022f79957e5dd6aa3077370c`.

Bundle'ın tek önkoşulu saf import commit'i `05fa4e0ae10db5abe53692f4629d77a2b279c96e`'dir. Tek başına tam kaynak arşivi değildir. Önceki kaynak geçmişi ve sabit resmî kaynak dosyaları gereklidir.

## Sıra

1. Önceki ürün geçmişini geri alın; `5366a762494729e3e8c5c15e19392a5218b1ee59` commit'inin varlığını doğrulayın.
2. İki `.b64` dosyasını base64 çözün; yukarıdaki boyutları ve SHA-256 değerlerini kontrol edin.
3. `python3 recover-mochi110-import.py restore --repo /tam/yol/urun-deposu --official-source /tam/yol/resmi-kaynak --metadata /tam/yol/mochi110-import.json.gz` komutunu çalıştırın.
4. Ürün deposunda `git bundle verify /tam/yol/source-d7b4c04.bundle` çalıştırın.
5. Ürün deposunda `git fetch /tam/yol/source-d7b4c04.bundle HEAD:refs/heads/mochi-1.1-recovered` çalıştırın. Var olan çalışma dalını zorla değiştirmeyin.
6. Kurtarılan dalı ayrı çalışma ağacında açın; HEAD, tree ve `packaging/h025/rebuild/source_identity.py` içindeki `source_snapshot` / `snapshot_digest` ile bütün kaynak dosyalarını doğrulayın.

Kaynak kurtarma başarısı tek başına fiziksel Windows/GPU/oyun kabulü anlamına gelmez. Ürün paketi, CPU iş akışı, derleme, kurulum ve gerçek model dosyalarıyla yaşam döngüsü kanıtları kendi kesin kaynak ve dosya kimlikleriyle kaydedilir.
