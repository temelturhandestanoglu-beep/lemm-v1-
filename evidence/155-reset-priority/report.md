# Reset geçişi — düşen normal örnekten bağımsız gözlem

Önce 8 normal örnek, sonra reset(Source), bütçe nedeniyle kaydedilmeyen reset=0, ardından ikinci reset(Source) senaryosu yeni testte eski üretim kodunda assertion ile reddedildi (`red.log`). Durum artık üç sabit faz girişinde, kilit alındıktan sonra gözlenen her olay için admission kararından önce güncellenir. İkinci reset kalan reset rezervini kullanır; normal örneğin kaydı yine düşer. Yeni değişken uzunluklu durum veya render beklemesi yoktur.

`python tests/test_nr_frame_diagnostics.py --out /tmp/155-reset-priority-green` iki gerçek C++ executable ile UBSan/Werror başarılı. `tests/nr_completion_155.cpp` aynı güncel helper ile UBSan/Werror başarılı. Runtime kaynakları/DLL değişmedi.
