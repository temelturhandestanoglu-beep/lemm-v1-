# Görev 1 · Birinci düzeltmenin bağımsız incelemesi

**Önceki P1: ADDRESSED. Kod kalitesi: onaylandı.** Bu düzeltmede yeni bir engel bulunmadı.

`packaging/v20/installer-model-selection.ps1:4` üç bayrağın çalışma zamanı varsayılanlarını tanımlıyor. Aynı dosyanın 38. satırındaki geri dönüş, açık fakat tanınmayan değere o bayrağın varsayılanını veriyor. 47. satırdaki karar etkin INT4 için Classic ve INT4 gerektiriyor. OptiScaler değerlerinde satır içi yorum ve tırnak davranışı, Network INI'sinin kendi söz diziminden bağımsız kalıyor.

İlk incelemedeki iki hata için `flags-final-red/results.json` ve `flags-final-green/results.json` kayıtları doğrudan karşılaştırıldı. Her iki durumda yalnız doğrulanmış Small mevcut ve Network seçimi Small.

| Girdi | Önceki Prepare / Refresh | Düzeltilmiş Prepare / Refresh |
|---|---|---|
| INT4=true, ACO=auto | Hazır / hazır | Prepare eksik Classic ve INT4'ü birlikte bildirdi. Refresh hazır olmadığını kaydetti. |
| OriginalModel=1 | Classic eksik / hazır değil | Hazır / hazır |

`flags-oracle/characterize.py` ve üretilmiş C++ kaynağı gerçek Config okuma gövdelerini, depodaki SimpleIni'yi ve varsayılan ayrıştırıcıyı kullanıyor. 15 girişin ham C++ çıktıları ve bağımsız literal PowerShell beklentileri incelendi. Kayıtlı son sonuçlar 40 Prepare + 30 Refresh için 70/70, alias için 16/16 ve builder için 11/11. İnceleme sırasında hesaplanan helper SHA256, spec ve çalıştırılan helper ile eşleşiyor: `0cc167f5afe7f91984292da8068e6e8e255dc14adc9daa4eafce776546773806`.

İnceleme yalnız ilk düzeltme farkını ve bu farkın kanıtlarını kapsadı. Mevcut testler yeniden çalıştırılmadı.
