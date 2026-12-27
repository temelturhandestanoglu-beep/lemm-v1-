# Cut · İlk koşuda günlük biçimi

[Ön kayıt](CUT33-PLAN.md) · [Kilitli kimlikler](evidence/cut34_prepared.json) · [Koşucu](cutrun34.py) · [Ek okuyucu](cutfix35.py) · [Sınamalar](test_cutfix35.py)

İlk koşu `base` için 3.072 kare ve 3.092 çağrıdan sonra `ValueError: method, arm, frame or call order` ile durdu. İlk ağın `base.txt` günlüğünde cihaz ve özelliklerden sonra her yöntemin önünde yedi RenoDX açılış satırı var. İlk okuyucu bunların hiç yazılmayacağını varsaymıştı. Hata ikinci ağ çağrılmadan, ham görüntüler puanlanmadan çıktı.

Ek okuyucu bu yedi satırı yöntem başına tam bir kez bekler. Giriş çözünürlüğü, SDR biçimi, hareket, derinlik, son gösterim, her ölçümde değişebilen iki sürenin ondalık biçimi ve sıra zorunlu. Eksik veya fazla satır, aygıt, yöntem, kol, kare, çağrı, sıra, doğrulama hatası veya beklenmedik açılış metni reddedilir. Yalnız bu doğrulanmış satırlar bellekte ayrıldıktan sonra özgün okuyucu çağrılır. Ham günlük aynen korunur ve özetlenir.

İlk 264.241.152 baytın SHA-256 değeri `93eca711b3b9c0fe92d2f7a2481812e040b766c5ed86f498cbc8817a54fa93a5`. Günlüğün değeri `5bb99641b54efece62f3cbe27376aa48b47114563564ea2fcce776f3b724a5b1`. Bu iki kimlik, hazırlığı, yöntem sırasını ve kaynakları denetleyen ek okuyucuya ikinci ağdan önce kaydedildi. İlk hazırlığı ve ilk ağı yeniden üretmeden yalnız eksik ağ aynı yürütülebilir dosya ve seçeneklerle tamamlanır. Var olan çıktı üzerine yazılmaz. Bu kurtarma yolu ilk ölçüme özgü.

`CUTRUN34.md` ortamında ilk çıktı dizinine `ROOT`, hazırlık özetine `PREP`, yakalama kaydının sabit özetine `REC` denirse aşağıdaki komutlarla ölçüm denetlenebilir. `resume` yalnız ilk başarısız kayıt içindir. Tamamlanmış kayıtla doğrudan `verify` kullanılır.

```bash
python3 -B -m unittest test_cutfix35 test_cutrun34 test_cutscore34
python3 -B cutfix35.py verify "$ROOT" "$REC"
python3 -B cutfix35.py score "$ROOT" --prepared-sha "$PREP" --record-sha "$REC" --draft "$D/score.json"
python3 -B cutfix35.py score "$ROOT" --prepared-sha "$PREP" --record-sha "$REC" --verify "$D/score.json"
```

[Özgün puanlayıcının](CUTSCORE34.md) ikinci okuması 5×5 toplamlarını bağımsız yeniden hesaplar. Puanlar ve eşikler değişmez. İlk Cut incelemesi yalnız Pawl içindir. İlk başarısızlık ve günlük düzeltmesi sonuçla birlikte bildirilmelidir.
