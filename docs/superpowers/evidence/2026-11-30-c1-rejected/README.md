# C1 — iki kabul denemesi reddedildi, üretim geri alındı

İş emrinin literal C1.1–C1.3 kodu 8a9e52aa5d4f796d6654e44cce13178fd8c05a6c commit'inde korunur. İki kabul denemesi aynı zorunlu 4000 ms taban eşitliğinde başarısızdır. İkinci koşuda 12 vakadan 11'i, FG 72/72, opt-in 51/51, 4000 ms eşitlik 2/3 geçer. 9000 ms bitmeyen önceki işte ilk 4000 ms sonunda taban Timeout/stopped=true; literal aday QueueBusy/stopped=false üretir. nrOnlyBusySince ilk bekleme sonunda başlatıldığı için aynı süreli ikinci çağrı yaklaşık 8000 ms'de durdurabilir.

İlk kabulün test fixture'ında main150/post80 sentetik sıralaması vardı; ikinci kabul ve C1-red-final fiziksel main<=post sırası kullanır. Ortak bloklayıcı bu fixture farkından bağımsız main9000/post-yok vakasıdır. Başarısızlık saklanmadı ve eşdeğerlik beklentisi gevşetilmedi.

Kullanıcının tasarım değiştirmeme ve iki kabul reddinden sonra git revert talimatıyla tüm C1 üretim/test değişikliği geri alındı. Yeniden üretici testler yalnız bu tarihsel kanıt dizininde korunur; kabul edilmemiş özellik etkin test/ürün olarak taşınmaz. --repo ile tam kaynak veya reddedilen commit checkout'u verilebilir.

Bu CPU fence/event sınır modelidir. Windows, fiziksel GPU ve oyun çalıştırılmadı.
