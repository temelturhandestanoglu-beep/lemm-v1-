# E1 — F5 güven eşikleri menüde

Durum: TAMAM. Kabul denemesi: 1.

Üretim değişikliği yalnız `OptiScaler/dlssnr/DlssNr_Menu.cpp` içindeki, iş emrinden aynen alınan 14 satırdır. Yeni slider kimlikleri F5 motor bloğundadır. Varsayılanlar %15/%10; Config varsayılanları, INI okuma/yazma satırları ve davranış kodu değişmemiştir.

- RED: değişmemiş `e5013a88ee12281b31d363ab5cf0125ae170d9ec` üzerinde 5 denetim; 2 beklenen başarısızlık (eksik sliderlar ve henüz bulunmayan menü değişikliği), 3 eşitlik denetimi geçti.
- GREEN: adayda aynı 5 denetimin 5'i geçti.
- Kapalı eşitlik: varsayılanlar, iki INI okuma ifadesi ve iki INI yazma satırı 1.1.4 ile bayt bayt aynı; başka üretim dosyası değişmedi.
- Regresyon: değiştirilmemiş 53 workflow grubu, 53 geçti, 0 başarısız/atlanan; 472.910 saniye. Kaynak snapshotları aynı. `cpu/` komutları, tam günlükleri ve öncesi/sonrası kaynak hashlerini içerir. Bu, commit öncesi madde koşusudur; nihai sürümün temiz kaynak doğrulaması ayrıca D'de yapılacaktır.

Komutlar:
```sh
python3 -B tests/test_f5_thresholds_menu115.py --repo /workspace/scratch/a61e04918716/src --out /tmp/lemmylevni-115-work/e1-red-final
python3 -B tests/test_f5_thresholds_menu115.py --repo . --out /tmp/lemmylevni-115-work/e1-green
python3 -B /tmp/lemmylevni-115-work/run_cpu_stage.py --repo /home/agent/lemmylevni-115-work/repo --out /tmp/lemmylevni-115-work/e1-cpu --stage E1 --workers 6
```

Windows, fiziksel GPU ve oyun çalıştırılmadı. CPU gruplarındaki yazılım Vulkan koşuları fiziksel GPU doğrulaması değildir.
