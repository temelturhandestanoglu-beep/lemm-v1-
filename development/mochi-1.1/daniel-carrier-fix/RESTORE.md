# Daniel taşıyıcı izolasyonu: artımlı kaynak kurtarma

Bu küçük kaynak checkpoint'i, doğrulanmış HF7 Git geçmişini Daniel taşıyıcı
izolasyonu düzeltmesinin özgün commit'ine taşır. Tek yeni commit ve 12 değişen
kaynak dosyası içerir. Çalıştırılabilir mod paketi veya Native DLL içermez.

## Kimlikler

| Alan | Değer |
| --- | --- |
| Önkoşul HF7 commit'i | `d38da913800c079f1072d9fb8761a101818a56cc` |
| Önkoşul HF7 Git ağacı | `ba9b923a5cc6c4fbe11f0dd241f7f511811911f8` |
| Yeni kaynak commit'i | `d5368aa0348ffbf58882fddabf343a7df85720dd` |
| Yeni Git ağacı | `0721d9c9d81d5037a22e6d644c8387b4e2cc0ab5` |
| Takip edilen dosya | 11,856 |
| Takip edilen kaynak içeriği | 756,708,610 bayt |
| Bundle | `source-daniel-carrier.bundle` — 33,538 bayt |
| Bundle SHA256 | `717a35f067bfff04e44aa6b497d4ab220b36e62e5eecba9186656765b98b4eb8` |
| Patch | `source-changes.patch` — 101,387 bayt |
| Patch SHA256 | `1e948207ef46ea13b656be3e09b3b9b81384a9028f7bca0464e353822167c254` |
| `git ls-tree -r -l -z` SHA256 | `3bf5ca6c15f6837df249f859ddfae278ab47e933b6485754b6ca2f99f6cd6972` |

Sayı ayırıcıları bu tabloda virgüldür. Makine tarafından okunabilen tam kimlikler
`CHECKPOINT.json`, doğrulama kaydı `VERIFICATION.json` içindedir.

## Önkoşul: HF7 kaynak geçmişi

[HF7 tam kaynak kurtarma kitini indir](https://chatgpt.com/library?file_id=libfile_fde3_f-b30c5768856081918c07c688ee61c8b3_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal).
Arşivin adı `Mochi-R5-HF7-Tam-Kaynak-ve-Kanit.zip`. Kit içindeki
`source-checkpoint/RESTORE-HF7.md` ve `RESTORE-HF7.py`, önceki R5/R4 kaynak
zincirinden HF7 geçmişini kurar. Mevcut HF7 Git deposu zaten hazırsa tekrar
kurtarma yapmanız gerekmez.

Bu yeni bundle **artımlıdır**: tek başına boş bir depoya klonlanamaz.
Git deposunda yukarıdaki HF7 commit'i, tam kaynak ağacı ve ondan erişilebilen
geçmiş bulunmalıdır. HF7 mod ZIP/7z'sinin ikili dosyaları bu önkoşulu karşılamaz.
Git nesne biçimi SHA1, bundle biçimi v2'dir. Başlangıç deposu shallow olmamalıdır.

Önceki kitin `CHECKPOINT-HF7.json` SHA256 değeri:
`eca255ee1991eee276b1332463d8b205230d2606c6b6f9a06fa0d37980001647`.
Önceki `source-hf7-full.bundle` SHA256 değeri:
`bd3a7e428cc4ac22271c3be53576ccfe017d605f79123e2038e4da5fab63342f`.

## Bundle ile özgün commit'i geri yükleme

Aşağıdaki komutlar Linux/POSIX, Git ve `sha256sum` içindir. Bu checkpoint'in
kök dizininde çalıştırın. Depo yolu için kendi doğrulanmış HF7 kaynak deponuzu
kullanın. Komutlar yeni bir kurtarma ref'i oluşturur; mevcut çalışma dosyalarını
ve HEAD'i değiştirmez.

```bash
sha256sum --check SHA256SUMS
carrier_checkpoint=$(pwd)
carrier_hf7_repo=/tam/yol/hf7-restored.git

git -C "$carrier_hf7_repo" rev-parse --is-shallow-repository
git -C "$carrier_hf7_repo" rev-parse --show-object-format
git -C "$carrier_hf7_repo" rev-parse 'd38da913800c079f1072d9fb8761a101818a56cc^{tree}'
git -C "$carrier_hf7_repo" bundle verify "$carrier_checkpoint/source-daniel-carrier.bundle"
git -C "$carrier_hf7_repo" fetch --no-tags --no-recurse-submodules \
  "$carrier_checkpoint/source-daniel-carrier.bundle" \
  HEAD:refs/heads/recovered/daniel-carrier-d5368aa

git -C "$carrier_hf7_repo" rev-parse refs/heads/recovered/daniel-carrier-d5368aa
git -C "$carrier_hf7_repo" rev-parse 'refs/heads/recovered/daniel-carrier-d5368aa^{tree}'
git -C "$carrier_hf7_repo" ls-tree -r -l -z d5368aa0348ffbf58882fddabf343a7df85720dd | sha256sum
```

İlk üç kontrol sırasıyla `false`, `sha1` ve tablodaki HF7 ağacını vermelidir.
Bundle doğrulaması tek önkoşul olarak HF7 commit'ini göstermelidir. Son üç çıktı
sırasıyla yeni commit, yeni Git ağacı ve tablodaki `ls-tree` SHA256 değeri olmalıdır.
Fetch sırasında aynı isimli kurtarma ref'i zaten varsa başka yeni bir ref adı seçin.

Derleme için kaynak dosyalarını ayrıca yeni ve boş bir çalışma dizinine açabilirsiniz:

```bash
git -C "$carrier_hf7_repo" worktree add --detach \
  /tam/yol/daniel-carrier-source d5368aa0348ffbf58882fddabf343a7df85720dd
```

Native derlemesi bu commit'teki `tools/build-mochizuki-native-cross.py` temiz
release yoluyla yapılır. Bu checkpoint derlemeyi çalıştırmaz; hazır DLL ve
paket kanıtları teslimin ayrı dosyalarıdır.

## Patch'in kapsamı

`source-changes.patch`, HF7 ağacından yeni ağaca `--binary --full-index` farkıdır.
Aynı dosya ağacını yeniden oluşturmak ve değişiklikleri incelemek için saklanır.
Patch tek başına özgün Git commit nesnesini üretmez; özgün commit için bundle
kullanılır. Normal kurtarma yolunda hem bundle hem patch uygulamayın.

Bu checkpoint oluşturulurken HF7 ağacı yalnızca geçici bir Git index'ine
`git read-tree` ile alındı. Patch önce `git apply --cached --check`, sonra
`git apply --cached` ile bu index'e uygulandı. `git write-tree` sonucu tam olarak
`0721d9c9d81d5037a22e6d644c8387b4e2cc0ab5` oldu. Gerçek çalışma index'i ve çalışma dosyaları değişmedi.

## Gerçekte çalıştırılan doğrulama

`VERIFICATION.json` ve `logs/` şunları kaydeder:

- Sabit commit/tree kimlikleri, temiz çalışma ağacı ve gerçek index'in değişmediği.
- Bundle'ın tek HF7 önkoşulu, tek hedef HEAD'i, byte sayısı ve SHA256 değeri.
- Mevcut tam Git deposunda başarılı `git bundle verify`.
- Geçici index ile patch'in HF7 ağacından tam yeni ağaca dönüşü.

Disk kullanımı için tam depo kopyası oluşturulmadı. Bu kontrol, yalnız HF7
nesneleri bulunan ayrı bir depoda bağımsız bundle replay testi olarak
sunulmuyor. Windows, NeuralHub hostu, GPU, oyun veya Native DLL yürütülmedi.
