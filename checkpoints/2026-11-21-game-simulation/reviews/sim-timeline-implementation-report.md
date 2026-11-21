# Task 2 · Deterministik zamanlama simülasyonu

Yerel commit `591d59cfb557b42a7117a6a152a24cd55d371170`, dal `simulation/timeline-20261121`. Değişiklikler `tests/game_simulation/timeline/` altındaki beş dosyayla sınırlı. Üretim tabanı `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, tree `f644d8640f68550d35feaeda20dc6502c3995261`. `git diff --exit-code 0682aaf702b94386e37fbe94720b37cd69c7f7ad -- OptiScaler external third_party` çıkışı 0. Uzak dal yazımı yapılmadı.

## Kullanılan üretim kapsamı

- Git nesnesinden tam `IFGFeature.h`, `DLSSG_Common.h`, `PresentedRate.h` ve yardımcı/SDK başlıkları alınıyor. Tam seçilmiş metotlar değiştirilmeden derleniyor. Bağımsız karşılaştırma 31 dosya ve 34 kaynak aralığı hash'ini doğruladı.
- `IFGFeature` dört yuvalı frame ring'i, `IFGFeature_Dx12` kaynak yuvasının sıfırlanması ve kopya bırakma taraması, `DLSSG_Dx12::Dispatch/TryReleaseObjects/Deactivate` ve Common seçenek, sağlayıcı durumu ve sunum gözlemi gövdeleri gerçek üretim kodu. SDK yanıtları, `SetConstants` makbuzu, sentetik kaynak metaverisi, GPU bırakma sınırı ve Present sonucu fixture içinde sağlanıyor.
- Bir presenter koşu boyunca yaşıyor. Üretim `DanielEvaluationHealth` gözlemcisi sentetik başarılı API makbuzu alıyor. Süreç genelindeki gözlemci sıfırlanmıyor. Bu koşuda sağlayıcı Evaluate çağrısı, özel host, gerçek DXGI Present, tam resize hook, GPU performansı veya fiziksel görüntü çıkışı ölçülmedi.
- `selected_slot` son üretim dispatch kimliğinin dört yuvalı indeksidir. `forecast_slot` gerçek `GetIndexWillBeDispatched` sonucu ve `constants_slot` gerçek `Dispatch` çağrısının sabitler sınırına ilettiği indekstir.

## Koşular

Her tam koşu `162 olay`, `17.065 s` sanal süre, g++ 14.2.0. Derleyici ve ASan/UBSan süreçleri gerçek çıkış kodu `0`, iki stderr dosyası boş. `ldd` ile `libasan.so.8` ve `libubsan.so.1` görüldü. İlk denemede LeakSanitizer ptrace engeline çarptı. Son koşular `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` ve `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1` ile çalıştı. ASan adres kontrolleri ve UBSan aktifti.

| Seed | Çıktı dizini | Ham iz SHA-256 |
| --- | --- | --- |
| 21 | `/workspace/scratch/3c3b899aa66a/timeline-evidence-21` | `e0c5679b38d37ac51dd95800c31d4f2c22c9e158401eb97ca2dc6c253b586ba2` |
| 21 tekrarı | `/workspace/scratch/3c3b899aa66a/timeline-evidence-21-repeat` | `e0c5679b38d37ac51dd95800c31d4f2c22c9e158401eb97ca2dc6c253b586ba2` |
| 22 | `/workspace/scratch/3c3b899aa66a/timeline-evidence-22` | `7d983ffdaba3c56e543678010962bba05c7f4640f008b452f5f7437298975417` |

Her dizinde `results.json` komutları, hash'leri, sanal süreyi ve olayları içerir. Ham iz `trace.jsonl`. Seed 21 faz sırası sıklıklar, seçenek reddi, stall, resize, retry, yayınlama. Seed 22 faz sırası retry, resize, stall, sıklıklar, seçenek reddi, yayınlama. Sabit çarpan serisi her koşuda `2→6→3→5→2`. Sınırlar sentetik sayaç değerleri olarak doğrulanır ve ölçülen FPS anlamı taşımaz.

Depo kökünden çalıştırılan komutlar:

```sh
python3 -B tests/game_simulation/timeline/run.py --repo . --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/timeline-evidence-21 --seed 21
python3 -B tests/game_simulation/timeline/run.py --repo . --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/timeline-evidence-21-repeat --seed 21
python3 -B tests/game_simulation/timeline/run.py --repo . --revision 0682aaf702b94386e37fbe94720b37cd69c7f7ad --out /workspace/scratch/3c3b899aa66a/timeline-evidence-22 --seed 22
python3 -B tests/game_simulation/timeline/verify.py --results ../timeline-evidence-21/results.json --trace ../timeline-evidence-21/trace.jsonl
```

## Davranışsal RED

Önce `check_fields` yalnız 500 ms'deki `Ready` ve `20.0` değerleri `Stale` ve `null` ile değiştirilmiş sentetik kaydı reddetti. Sonra aynı mutasyon gerçek `PresentedRate::Sample` tüketicisinde sınandı. Scratch çıktı kopyasının `pinned/OptiScaler/framegen/dlssg/PresentedRate.h` dosyasındaki tek `now-_lastQueryMs>StaleMs` ifadesi `now-_lastQueryMs>=StaleMs` olarak değiştirildi. `results.json` içindeki tam derleme ve yürütme komutları scratch mutasyon yoluna uyarlanarak çalıştırıldı. Her iki gerçek süreç de `0` ile, boş stderr ile tamamlandı. Ham iz SHA yeniden hesaplandı. Aşağıdaki bağımsız doğrulayıcı gerçek davranış sapması nedeniyle `1` döndürdü.

```sh
python3 -B tests/game_simulation/timeline/verify.py --results ../timeline-evidence-mutation/results.json --trace ../timeline-evidence-mutation/trace.jsonl
```

Tam çıktılar `/workspace/scratch/3c3b899aa66a/timeline-evidence-mutation/{results.json,trace.jsonl,verifier.log}`. Yalnız `read-at-500.reason` ve `read-at-500.virtual_counter_rate` karşılaştırmaları başarısız oldu. Mutasyon scratch kopyasıyla sınırlı kaldı.

## Mevcut doğrulamalar

- `python3 -B tests/test_daniel_dispatch_options.py --out /workspace/scratch/3c3b899aa66a/timeline-existing-dispatch` çıkış `0`, on senaryo.
- `python3 -B tests/test_dlssg_output_rate.py` çıkış `1`. Mevcut fixture `DLSSG_Common::ApplyOptions` derlemesinde `_framesToInterpolate` alanını tanımlamıyor. Bu test ve üretim dosyaları değiştirilmedi.
- `.github/workflows/birim-testleri.yml` içindeki Linux komut gruplarının ayrıca başlatılan mevcut yerel koşusu 130 ile durduruldu. O ana kadar C++ birim ve kamera/zamanlama adımları `0`. `pre_sr_parkable_147` test çalıştırıcısı `1` verdi ve alt neden logda yok. `test_daniel_options_cache_s7` ve `swapchain_interfaces_140` LeakSanitizer ptrace hatasıyla durdu. Ham adım logları `/workspace/scratch/3c3b899aa66a/timeline-cpu-ci/`. Tam mevcut suite başarısı iddia edilmedi.
