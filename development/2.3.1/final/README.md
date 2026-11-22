# Lemmylevni 2.3.1 — kaynak kurtarma ara kaydı

Bu kayıt doğrulanmış 2.3.1 kaynağını, tamamlanan derlemeleri ve kaynak arşivi
kurtarma kanıtını korur. **Kurucu matrisleri ve son ürün ZIP'i teslimi sürüyor.**
Bu aşamada tamamlanmış ürün teslimi veya oyun kabulü ilan edilmiyor.

## Kaynak kimliği

| Alan | Değer |
|---|---|
| 2.3.1 kaynak commit'i | `53b9e562554b82da8e551e7a71b0ae05b99b976a` |
| Kaynak ağacı | `c26ee73dcf67b2d20de9356eb320fff51bc490fc` |
| Doğrudan 2.3 ebeveyni | `a0674f5098cbf20cd5b397abcad5d9c543c1c973` |
| Kaynak dosyası sayısı | 8776 |

GitHub'daki bu checkpoint'in commit kimliği, gerçek kaynak commit'inden
farklıdır. Kaynağın Git geçmişi bundle ile geri kurulur.

## Tamamlanan doğrulama

- Dondurulmuş kaynaktan **altı temiz Windows hedefli çapraz derleme** geçti:
  çekirdek, NR runtime, x64 host ve x86 DXGI/D3D9/OpenGL köprüleri.
- Aynı kaynağın tam CPU workflow'u **33/33 grup** geçti. Kaynak manifesti
  yürütme öncesi ve sonrasında aynı kaldı. Bu komutlar Linux'ta çalıştırıldı;
  kontrollü SDK sınırları ve gerçek üretim kaynak gövdeleri test edildi.
- Kaynak ZIP'i bağımsız incelendi ve çevrimdışı geri kuruldu:
  **8776/8776 kaynak dosyası**, beklenen HEAD ve tree, temiz restore. Arşivin
  **8782 üyesinde** CRC, güvenli yol, tekil üye ve manifest kontrolleri geçti.
- Kaynak HEAD'i, index'i ve çalışma ağacı bu checkpoint hazırlanırken
  değiştirilmedi.

Makine kayıtları: `build-phase.json`, `cpu-results.json`, `ancestry.json` ve
`source-proof/source-verification.json`.

**Henüz tamamlanmayan teslim:** Kurulum/yükseltme/geri alma matrisleri ve
son ürün paketi kabulü sürüyor. Tamamlandığında aynı dalda son teslim
bağlantıları ve geçerli son makbuzlarla ayrı bir commit eklenecek.

Fiziksel RX 9070 XT, gerçek Windows oyun yürütmesi veya ölçülmüş FPS kazancı
bu kayıttan çıkarılamaz. Bu hazırlık böyle bir yürütme veya ölçüm yapmadı.

## Kaynağı geri kurma

`source-after-23.bundle`:

- **74.522 bayt**
- SHA256: `a4e486444ce00d027180c71fbcca106c2a56a02213d681bfadf3d4551e3804f5`
- Dışa aktarılan ref: `HEAD`
- Gerekli taban: `a0674f5098cbf20cd5b397abcad5d9c543c1c973`

`git bundle verify` geçti. Geri kurma adımları `RESTORE.md` içindedir.
`SOURCE-CHECKPOINT.json`, değişen **32 dosyanın** Git blob ve SHA256
kimliklerini de kaydeder. `SOURCE-SHA256SUMS.txt` kaynak bundle'ına aittir.

Önceki doğrulanmış taban:
[2.3 final kaynak ve teslim kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/7cbab8e0fb591f0b1995b1f015da14c82787c43a/development/2.3/final).
