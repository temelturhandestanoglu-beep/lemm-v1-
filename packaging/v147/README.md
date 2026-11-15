# 1.4.7 paketleme

- `relabel.py`: 1.4.6 paket ağacını 1.4.7'ye çevirir (kurucu metinleri, BUILD-INFO/payload sürüm kaydı,
  çekirdek bileşen sürümü, OKU dosyaları) ve runtime-files / critical-files özetlerini yeniden hesaplar.
- Çekirdek ve 32-bit köprü ikilileri `repack.py` ile değiştirilir; 32-bit köprü özeti
  `packaging/h024/overlay/installer/h024/layout.ps1` içinde sabitlenir.
- CI taslak sürüm oluşturamazsa (`optiscaler.yml`), DLL iş günlüğüne xz+base64 olarak yazılır
  (`===LMV-DLL-BEGIN===` / `===LMV-DLL-END===`).
