# 1.0 paket doğrulaması devam aracı

Önceki yürütme kaydı standard-assemble, nr-assemble ve INT4 aşamalarını sıfır çıkışla tamamlamış; matrix kaydında terminal exit code yok. Nedeni bilinmeyen tamamlanmamış koşul olarak korunur. Eski matrix çıktıları başarı kanıtı olarak birleştirilmez.

Yeni araç, özgün `run_package_v100.py` dosyasının sabit SHA-256 kimliğini doğrulayıp yalnız ortak Runner ve okuma/denetim yardımcılarını kullanır. Özgün araç değiştirilmedi. İlk üç fazın kaydedilen log byte/hash değerleri, bütün özgün girişler, tam frozen kaynak ve son native/CPU kabulü tekrar doğrulanır. Paket girdileri yeni v100 `verify` komutuyla incelenir; paket kimliği tamamlanmış nr-assemble kaydıyla eşit olmalıdır.

Sonraki gerçek koşu yeni `resume-01` dizinine yazar. Kendi paket yürütme kaydı, özgün makbuz kopyası ve interruption-observation kaydı vardır. Standart ve NR ağaçları tekrar oluşturulmaz. Yeni tam matrix --jobs2, yeni x64/x86 lifecycle ve settings-retry sonuçları son finalizer'a verilir. Son arşiv kimliği, aynı kaynak ve aynı girdi hash'leriyle bağlanır. Özgün partial shard'lara veya metadata'ya yazılmaz.

Alan koşulu, assembly zaten diskte bulunduğu için iki fixture'a ayrılan mevcut 12 GiB koşuludur; başlangıçta 14.91 GB boştur. Tam arşiv yalnız yeni bütün kontroller geçerse oluşturulur. Oyun/gerçek GPU beyanı yapılmaz.

Python AST ve gerçek tamamlanmış native girdilerle --preflight-only geçti; çıktı dizini yaratılmadı. Kanıt: package-resume-preflight.json. Gerçek matrix/lifecycle/finalize ebeveyn incelemesinden sonra başlatılacaktır.

Araç 10073 bayt; SHA-256 `92675e2587d5da3c5547b00541b454b24c661990723950746a9d4b537fecdcfc`.
