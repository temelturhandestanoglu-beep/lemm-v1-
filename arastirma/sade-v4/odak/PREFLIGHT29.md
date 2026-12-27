# 29 · Sade çiftini geçici kopyada değiştirme ve geri alma

**V3 kaynak dizini ve Shuttle çalışma dizini değişmedi.** İki ayrı denemede geçici V3 ağacına yalnız iki program taşındı. Normal geri dönüşte ve iki kesinti denemesinde 43 dosyanın adları ve SHA-256 özetleri başlangıçla birebir eşleşti. Altı bozuk durum reddedildi. [Betik](preflight29.py) · [Yedi test](test_preflight29.py) · [İki koşuda aynı kalan kayıt](evidence/preflight29.json)

Bu bir dosya bütünlüğü provasıdır. Oyuna kurulum, kurucu veya dağıtım ZIP’i üretimi, ürün değişikliği ve sürüm onayı yok. V3 kullanımda kalır. Shuttle’ın [görüntü kayıpları](SHUTTLE28.md) bu sonuçla değişmez.

## Tam fark

İki girdi de düz bir dizin. Her birinde 42 SPIR-V ve bir ek dosya var. 40 ortak SPIR-V birebir eşit. İki ortak programın içerikleri farklı.

| Program | V3 SHA-256 | Shuttle SHA-256 |
|---|---|---|
| renodx_il_sade.spv | `9ecd609fc2ba1fd06f8493d9cf26c4a6bbeb75ae5aaa8f8eadfe6f066fd03aea` | `4f87a5ba201e9acd8a052d42d987b9089070b1b51b7b2670928f15b3bd88dcc4` |
| renodx_il_sade_ga.spv | `78e55fef997a982fb842a45b918936c5079236b29384e2043649476e4c159e71` | `f9a7fafe08491e92f5d61e3860e51729a6778e8be1d34809657610fcb0dd1ba1` |

V3 dizinindeki `RenoDX-LICENSE.txt` deponun [RenoDX lisansıyla](../../../third_party/mochizuki/windows/shaders/renodx/LICENSE) aynı. Shuttle’a özgü `v.comp` bir araştırma kaynağı. Betik bunları girdi farkında açıkça gösterir. Özel kopyada lisans korunur ve kaynak dosyası taşınmaz. Geçici dizinde değişmeden kalan **41 dosya** var. Dosya eklenmez veya çıkarılmaz.

Programlar [Harbor yöntem kaydı](evidence/harbor28_methods.json), [Shuttle yakalaması](evidence/shuttle28_record.json), [ilk Shuttle derleme kaydı](evidence/shuttle28stats.json), [Orchard V3 dosya listesi](evidence/surface_orchard.json) ve [V3 kaynak özeti](../v3.sha256) ile karşılaştırılır. Dosya listesi ada göre sıralı SHA-256 sözlüğüdür. Betikteki `encode` ile serileştirilmiş sözlüğün SHA-256 özeti aşağıdadır.

| Durum | 43 dosyalık listenin özeti |
|---|---|
| V3 ve üç geri dönüş | `8eb074b7fe716416faa7182cfd187443d4c86cddfa999d99eca61224b6b2c3e7` |
| Shuttle çifti ve V3 destek dosyaları | `9dce7fe2e72fbff5eeabd4ad5e6ae07949efc49f4a336cabc89761acc7299f4b` |

## Kesinti ve bozulma

Özgün dizinler salt okunur açılır. Özetler baştan ve sonda doğrulanır. Beklenmeyen ek veya eksik adlar, alt dizinler, bağlantılar ve düzenli dosya dışındaki girdiler reddedilir. Her deneme Python `TemporaryDirectory` içinde kendi V3 kopyasını ve iki dosyanın özel yedeğini oluşturur. Yedekler ve hazırlanan baytlar okunarak denetlenir. Tek dosyalık her değişimden önce ve sonra dizinin tamamı doğrulanır.

| Deneme | Gözlem |
|---|---|
| Tam çiftin değiştirilip geri alınması | İki program da değişti. Bütün V3 baytları geri geldi. |
| İleri yönde ilk değiştirme sonrası kesinti | Beklenen ara durum doğrulandı. V3 geri geldi. |
| Geri yönde ilk değiştirme sonrası kesinti | Beklenen ara durum doğrulandı. Geri alma tamamlandı. |
| Başlangıçta yalnız ilk veya yalnız ikinci program farklı | İki durum da reddedildi. Dosyalar korunuyor. |
| Değişimden sonra adayda veya ortak destek programında yabancı bayt | İki geri alma girişimi de reddedildi. Bozulan dosyaların üzerine yazılmadı. |
| Bozuk yedek veya bozuk hazırlık dosyası | Her iki durumda hedefin ilk yazımı öncesinde duruldu. |

Kesinti, aynı işlem içinde ilk dosyadan sonra üretilen denetimli istisnadır. Program kendi ara durumunu bildiğinde geri alabilir. Dışarıdan gelen karışık çiftte hangi işlemin yarım kaldığını varsaymaz. İki ayrı `os.replace` birlikte atomik değildir. Elektrik kesintisi, süreç öldürme, eşzamanlı dış yazma, dosya kilidi, erişim yetkileri veya Windows kurucusunun geri alması sınanmadı. Programın oyunda gerçekten etkinleşmesi ve başarısızlıkta hangi yola düşüldüğü de ölçülmedi.

## Tekrar

Python 3.10+ ve standart kütüphane yeterli. İlk komut kayıtlar ve yapay örneklerle çalışır. İkinci komut belirtilen iki eski çalışma dizinini okur ve gerçek baytlarla geçici provayı tekrarlar. Oyun dizini kabul eden yazma hedefi yoktur.

```sh
python3 -B -m unittest -v test_preflight29
python3 -B preflight29.py /workspace/scratch/v3 /workspace/scratch/shuttle28/shuttle
```

İlk üretimdeki `--record` seçeneği yalnız [sabit kanıt konumunda](evidence/preflight29.json) yeni dosya açar. Var olan kaydı değiştirmez. Kayıt SHA-256 özeti `1e07a8336518983831811ef58d615b9f3e2c2c031bd4c923f85465392c026115`.
