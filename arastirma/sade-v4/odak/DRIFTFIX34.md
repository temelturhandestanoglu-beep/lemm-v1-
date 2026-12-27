# İlk Drift puanlamasında yanlış plan kimliği

[Ön kayıt](DRIFT30.md), [girdi](evidence/drift31_input.json), GLSL, SPIR-V, sahneler ve ilk iki ham iz değişmedi. [Özgün koşucu](driftrun31.py) ile 6.912 karelik çalıştırma bitti. Aynı koşucunun ayrı doğrulama çağrısı aynı [kayıt](evidence/drift31_record.json) kimliğini döndürdü. İlk puanlama `harbor28run.py` satır 223 üzerindeki `ValueError: input provenance` ile durdu. Puan dosyası yazılmadı.

- Hazırlık, girdi ve sonuç denetimi Drift'in `0980e594e686a45ba2a4877c7ed6332a32e04a2fa7c17f2a690ce60b490a4c2b` kimliğini kullanıyor.
- Önceki koşucudan alınan `collect` işlevinde `PLAN` değişkeni hâlâ Harbor'ın `12eef2c9d99dcb7f95dd8a4215c2d96e2ef25807f69b502dfa98caf75e7e79f1` kaydına bağlıydı. Eski değer yalnız sonuçta bildirilen planı etkiliyordu.
- [Dış puanlama düzeltmesi](driftfix34.py) aynı Python kodunu yalnız bu global değişken için özgün Drift planına bağlar. Hazırlık ve ilk yakalama kimlikleri dışında komut almaz. Kod, diğer global nesneler ve değişmemiş doğrulayıcı özdeşlik denetiminden geçer. [İki sınamada](test_driftfix34.py) eski planı girdiye yazmanın hâlâ reddedildiği de sınanır. Hiçbir metrik, eşik, yöntem veya adres güncellenmedi. İlk puanlama hatası bu sürüm geçmişinin parçası.

```bash
source /workspace/scratch/env.sh
root=/workspace/scratch/drift31a
prep=d48f4b10e01bfcfb7228afd62bad804b15d5c2a06782a0add585c8c6f0f02104
rec=79f06d58f5b7bc632d0060e5b992ada38a3f2b1fa667b2a61de7db43d87bd523
python3 -B -m unittest test_driftfix34 test_driftrun31
python3 -B driftfix34.py score "$root/run" "$prep" "$rec" --verify "$root/score.json"
```

İlk iki yeniden hesaplama ayrı süreçlerde aynı ham baytlardan oluşturulur. İki bağımsız veri kümesi sayılmaz. İki JSON ve günlük eşleşmeden başarılı bir ölçüm duyurulmaz. [Drift okuyucusu](DRIFTREAD32.md) bu değişikliği içe aktarmadan özgün doğrulayıcıyla puana ve ham izlere ayrıca bakar.
