## Orijinal commit kimlikleriyle kurtarma

Önceki sıradan `git am` doğrulaması aynı dosya ağacını üretiyordu; committer tarihi değiştiği için commit SHA'ları farklıydı. 1.1.3 teslim kapısı madde karar commit'lerinin gerçek atalar olmasını istediğinden yalnız tree eşitliği yeterli değildir.

`RECOVERY-COMMITS.json`, her mevcut format-patch dosyasının bayt sayısı/SHA-256'sını, orijinal parent/tree/commit kimliklerini, author ve committer alanlarını ve commit mesajını kaydeder. `recover-exact.py`, önce bu metin metadata'sının beklenen Git nesne kimliğini verdiğini doğrular, sonra **yalnız normal `git am`** ile commit'leri oluşturur. Ham commit nesnesi yazmaz; yeni bundle, base64, reset, force-push veya başka taşıma biçimi kullanmaz.

### Ortam sıfırlanırsa

1. Release asset `810202138` olan `Lemmylevni-1.1.2-Tam-Kaynak.zip` dosyasını doğrula. SHA-256: `55f5ac8e07412828261726a72ff0319c7b02ab5baf5e22f4afa3ae6e4054660c`.
2. İçindeki **mevcut** `Lemmylevni-1.1.2-Tam-Gecmis.bundle` dosyasını yeni ve boş bir depoya al. Yeni bundle oluşturma:

   ```sh
   git init /yeni/dizin/source113
   git -C /yeni/dizin/source113 fetch /dogrulanmis/Lemmylevni-1.1.2-Tam-Gecmis.bundle HEAD:refs/heads/v112
   git -C /yeni/dizin/source113 rev-parse v112 'v112^{tree}'
   ```

   Beklenen commit `13618158c033429e921c77a0c854d4480dc97499`, tree `cf584044f5ad3ef16dec8ff52d8df3239967a99b`. Yeni klasör zaten mevcutsa üzerine başlama. Bu aşamada geliştirme dalını ayrıca açmak gerekmez.
3. `series` içindeki bütün yamalarla birlikte `RECOVERY-COMMITS.json` ve `recover-exact.py` dosyalarını indir. Yama SHA'ları helper tarafından tekrar doğrulanır. Helper/metadata dosyalarının yayınlanan SHA-256 değerlerini de doğrula.
4. Yeni geliştirme dalını açıp exact geçmişi uygula:

   ```sh
   python3 -B /yamalar/recover-exact.py apply \
     --repo /yeni/dizin/source113 \
     --patch-dir /yamalar \
     --manifest /yamalar/RECOVERY-COMMITS.json \
     --receipt /yeni/dizin/recovery-result.json
   ```

   Helper `work/lemmylevni-1.1.3` dalını yalnız yoksa açar. Mevcut dala varsayılan olarak yazmayı reddeder. Her patch sonrasında hem commit hem tree hem ham commit metni beklenen değerle aynı olmalıdır; uyumsuzlukta durur ve history'yi geri sarmaz.
5. Önceden bu akışla kurtarılmış aynı dalda, yeni yayımlanan sonraki yamaları eklemek için aynı komuta `--resume` ekle ve **yeni** receipt yolu kullan. Yalnız metadata içindeki exact bir prefix HEAD'inden ileri gider; farklı veya yerel ek commit'i olan dalı yeniden yazmaz. Önceki README adımıyla geliştirme dalı zaten kesin tabanda açılmışsa temiz dalda `--resume` bu sıfır uzunluklu prefix'i de kabul eder.

### Ölçülen sonuç

İlk sekiz yama yeni sparse test deposunda **8/8 aynı commit + 8/8 aynı tree + 8/8 aynı ham commit metni** üretti. Son commit `6a8391046e1f605a9d33383150bdbf0031f40be7`; tree `147d0da2a2af34ade328efbe4e4b8a9147a4c138`.

B1'de author tarihi `1795997362 +0300`, amend sonrası committer tarihi `1795998464 +0300` idi. Ayrı tarihler korununca B1 SHA'sı `b13b1d820cb8577797ba8b3ae012a31d591aeb97` olarak birebir yeniden oluştu. `--committer-date-is-author-date` bu nedenle kullanılmaz.

Testte yalnız tabanın read-only nesne deposu kullanıldı; orijinal sekiz yeni commit o depoda önceden yoktu. Yeni commit nesnelerinin tamamı kurtarma deposunda Git tarafından üretildi. Bu alan tasarruflu test düzeni, gerçek kurtarmanın başka checkout'a bağımlı olması gerektiği anlamına gelmez: gerçek kurtarmada doğrulanmış eski bundle taban nesnelerini yeni depoya zaten getirir.

Kanıtlar: `RECOVERY-VERIFICATION.json`, `RECOVERY-COMPARISON.json`, `RECOVERY-RESUME-VERIFICATION.json`, `RECOVERY-TEST-SETUP.json`. Varsayılan ikinci çağrı mevcut dalı reddetti; bütün ref'ler değişmeden kaldı. `--resume` ile tamamlanmış sekizli prefix üzerinde sıfır ek commit ve aynı HEAD doğrulandı.

### Dokuzuncu yama: ileri ekleme kanıtı

`0009-D2-Lemmylevni-1.1.3.patch` (166.730 bayt, SHA-256 `cada2c7a926383a698c947f2b56ebdb56d5a889eeb047cf58e5860457bb4f755`) hazır olduktan sonra metadata sonuna yalnız dokuzuncu kayıt eklendi. İlk sekiz kayıt birebir korundu; önceki manifest ayrıca `RECOVERY-COMMITS-8.json` içinde saklandı.

Yeni `apply --resume` çağrısı sekizli exact prefix'ten **tek normal `git am`** ile ilerledi. Güncel sonuç **9/9 aynı commit + 9/9 aynı tree + 9/9 aynı ham commit metni**. Bütün karar commit'leri son HEAD'in gerçek atasıdır.

- Son commit: `b291d82e1610dded141b16f540552449c7702a59`
- Son tree: `4c383aab61ea59a80140d7771dc979467e9b3268`
- Dokuzlu metadata SHA-256: `91d6c9a9f4cd2ade1dddd7c3be0f29b3e142a0d6e0d91665c9429b16e94a1a81`
- Yeni kanıtlar: `RECOVERY-VERIFICATION-9.json`, `RECOVERY-ALL-9.json`, `RECOVERY-TEST-SETUP-9.json`.

Dokuzuncu orijinal commit test deposunda git am öncesinde yoktu; sonrasında kendi nesne deposunda oluştu. Kaynak deposu yalnız okundu. Bu kurtarma kanıtı, ürünün derlendiği veya oyun testinin geçtiği anlamına gelmez.

### Onuncu yama: güncel exact sonuç

`0010-D3-Lemmylevni-1.1.3.patch` (98.167 bayt, SHA-256 `89c6325971aff4a824912cc7996c0d63430d50dd5eec0bb72acab840195e308e`) metadata sonuna eklendi. Dokuzlu manifest `RECOVERY-COMMITS-9.json` olarak ve bütün 9/9 kanıtları değiştirilmeden korundu.

Dokuzlu exact HEAD'den tek normal `git am` ile ileri gidildi. Sonuç **10/10 aynı commit + 10/10 aynı tree + 10/10 aynı ham commit metni**; bütün önceki kararlar yeni HEAD'in gerçek atası.

- Son commit: `89d2bd934c325ad486161dc25aedabfd2e3c32d0`
- Son tree: `ff0b7b071f729e697ae184292abfe79d776cefbc`
- Onlu metadata SHA-256: `abc2133da447552fc6353cadd0942dafc3af049ad41ddbc7199d7f20fdc054db`
- Yeni kanıtlar: `RECOVERY-VERIFICATION-10.json`, `RECOVERY-ALL-10.json`, `RECOVERY-TEST-SETUP-10.json`.

Onuncu commit uygulamadan önce kurtarma deposunda yoktu. Kaynak checkout'una, mevcut diğer dallara veya remote'a yazılmadı. Yeni kaynak için derleme/CPU sonuçları bu kurtarma kanıtından ayrı değerlendirilir.

### Yeni maddeler için metadata ekleme

Yeni commit'in normal format-patch/JSON/series kaydı hazır olduktan sonra:

```sh
python3 -B /yamalar/recover-exact.py capture \
  --repo /orijinal/kaynak \
  --patch-dir /yamalar \
  --manifest /yamalar/RECOVERY-COMMITS.json
```

`capture` kaynak deposunu yalnız okur. Mevcut commit kayıtlarını değiştirmeyi veya silmeyi reddeder; sonuna yeni sıralı kayıtlar ekler. İmzalı/merge/ek header'lı commit'i sessizce dönüştürmez; desteklenmeyen metadata varsa durur. Append sonrasında yeni bir `--resume` receipt'i ile exact yeni HEAD doğrulanmalı, manifest ve helper SHA'ları tekrar yayımlanmalıdır.
