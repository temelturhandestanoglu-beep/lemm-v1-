# D6 sonrası sıralı stabilizasyon — S1

Taban: a2a78811073e5287a57fd7bb375b3219e225a2a6. Bu dal özgün 1.6.5 değildir.
Spec: Kullanıcının onayladığı Lemmylevni-Tam-Stabilite-Eylem-Plani.md ve görünür konuşmadaki koruma kararları.

## Değişmez kapsam
AMD XeMFG/Unlocker, ANR, Mochi NR, Streamline giriş→XeMFG çıkış, tek Türkçe menü, SDK/model/config varsayılanları korunacak. Global Present yönlendirmesi ve COM wrapper yeniden yazımı yok. Yeni oyun kurulumuna dokunulmayacak.

## Sıra
- S0: D6 kaynak ve Git ağacını doğrula; ayrı çalışma dalı; mevcut testleri koş.
- S1: Daniel güvenlik reddinin alt Present çağrısı olmadan kare sırasını ilerletmesini testte yeniden üret. Native çağrı yapıldığında mevcut sayaç davranışı (native ret dahil) korunacak; TEST ve erken güvenlik reddi sayaç tüketmeyecek. Bağımlı sunum ve ömür testlerini koş; ayrı commit ve checkpoint.
- S2: Kilit sahibinin çağrı etiketi ile iş parçacığı kimliği karışmasını üretim mutex kodunda yeniden üret. Önce temel mutex sahipliğini düzelt; mevcut çağrı etiketleri korunur. Üretim çağrı noktalarına yalnız testle kanıtlanan dar düzeltmeler; ayrı commit ve checkpoint.
- S3: DO_NOT_WAIT / Present1 tekrar-giriş davranışını gerçek wrapper gövdelerinde test et; yanlış bloklama ve aynı-thread atlama ayrı kapsanır. Ayrı commit ve checkpoint.
- S4: Kalan Streamline canlı durum/log, Daniel önbellek, XeFG off, F5/ANR veri akışı ve installer işlerini bu tur kanıtına göre açık sırada bırak veya sırayla uygula. Kanıtsız geniş yama yok.
- Son: Etkilenen eski testler ve mevcut CI komutlarını yeniden koş; diff incele; kalıcı Library artımlı Git bundle/patch/kanıt; Notion devam kaydı. Windows derlemesi ve GPU/oyun kabulü yapılmadıysa açıkça false.

## Kararlar
- Ruling: Özgün 1.6.5 yerine doğrulanmış D6 üzerinden ayrı recovery dalında devam etmek, son kullanıcı onayıdır. Tarihsel R1 testleri yeni başarı sayılmaz.
- Ruling: Çalışma ağacı /mnt/data içinde ayrı git worktree. Platformda subagent yok; bağımsız inceleme yapıldı denmeyecek.
- Ruling: plugin skill betikleri yerel yürütülebilir olarak sağlanmadı; aynı ledger/RED/GREEN kayıtları repo içinde açık dosyalarla tutulacak.
