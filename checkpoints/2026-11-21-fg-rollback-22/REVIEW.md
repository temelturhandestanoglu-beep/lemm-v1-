# XeFG kaynak kontrol noktası kabulü

**Onaylandı.** Son bağımsız kod incelemesindeki iki koşul, incelenen commit ve ağaç üzerinde tamamlandı. Geri alma düzeltmesi için açık Kritik veya Önemli bulgu kalmadı.

| Kanıt | Sonuç |
| --- | --- |
| Kaynak kimliği | Commit `87b0117996af4d554af94d0f34100e7b149f07fc`, ağaç `0af5dbe7974e2de4829b6801996bbb666042caa4`. Her iki işin öncesinde ve sonrasında kaynak ağacı aynı ve temiz. |
| Tam CPU doğrulaması | 19/19 iş akışı adımı geçti. Çıkış kodu 0. Kayıtlar `verification-87b0117/job-cpu.json` ve bu kaydın gösterdiği `cpu-console.log`. |
| Temiz çekirdek derlemesi | 279 C++ derleme birimiyle x64 çapraz derleme ve bağlama tamamlandı. Çıkış kodu 0. Dosya başlığı AMD64 PE32+ DLL biçimini doğruluyor. Boyut 35.872.768 bayt, SHA-256 `60416390435779dd324153e16b63bacca385c745a08e4b9d656cb38791b10449`. Kayıtlar `verification-87b0117/job-core.json` ve `core-pe-header-87b0117.json`. |
| Kaynağı geri yükleme | Bağımsız Git nesne deposunda taban ve artımlı bundle doğrulandı. İçe aktarma aynı commit ve ağacı verdi. Yamanın ayrı uygulanması da aynı ağacı üretti. Git bütünlük denetimi geçti. Kayıt `source-replay-87b0117.json`. |

`secondary-window-rereview.md` son Önemli bulgunun düzeltildiğini kaydetmişti. Bu belge o incelemenin bekleyen CPU ve temiz derleme koşullarını kapatır. Önceki inceleme kayıtları tarihsel sonuçlarını korur. Üretilen nonblocking test kodundaki kullanılmayan değişken uyarısı tanısal düzeyde kalır.

**Kabul kapsamı** kaynak kontrol noktası, kontrollü CPU doğrulaması ve x64 çekirdek DLL çapraz derlemesidir. Windows 11 üzerinde çalıştırma, fiziksel RX 9070 XT, oyun içi sunum ve özel Daniel host/model kabulü açık. LeakSanitizer çalıştırılmadı. Bu değerlendirme ürün dağıtımı veya kararlı sürüm onayı vermez.
