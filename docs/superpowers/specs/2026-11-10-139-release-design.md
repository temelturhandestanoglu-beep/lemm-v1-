# Lemmylevni 1.3.9 ara sürüm sözleşmesi

Kullanıcı kararı (10 Kasım 2026): Şu ana kadar tamamlanan çalışmaları önce **1.3.9 tam paket** olarak çıkar; teslimden sonra kalan 1.4.0 işlerine devam et. Bu açık karar, 1.4.0'ın yedi hedefinin tamamlanmasını 1.3.9 tesliminin önkoşulu yapmaz. Yedi hedef iptal edilmedi.

## Kaynak ve kapsam
- İncelemeden geçmiş temel: 827b551a6753cc437bf2d60c8bae042cf3c98971. Önceki teslim tabanı: 7802bba6fe00a0f530d927fc5c1692efcfb26804 (1.3.7).
- Dahil: işlemci NR hazırlığı, uygun SDR giriş kopyası azaltma; kaynak yaşam döngüsü/COM/resize; kaynak-depth-palette-residual sürekliliği; gerçek iş kanıtı/NR kabulü; x86 format/nesil; pre-SR/explicit stage; ortak XeFG kabulü; modern Streamline girişi; Opti güncel kesme/gerçek Present sürekliliği.
- Hariç ve 1.4.0'da korunuyor: henüz commit/bağımsız incelemesi tamamlanmamış rational30x2 cadence Task4, whole-Stage GPU timing, Fast Method4 gerçek ikinci neural geçiş. 1.3.9 bunları içeriyor veya yedi talebi tamamlıyor diye sunulmaz.
- work140/source kirli çalışma ağacına dokunulmaz. WIP patch+untracked arşivi ve checkpoint10 temeli korunur. work139/source ayrı lemmylevni-1.3.9 dalıdır.
- Yeni özellik/algoritma eklenmez. Yalnız sürüm/dağıtım, mevcut actual-work replay uyumu, test restorasyonu ve kanıtlanmış teslim engelleyici düzeltmeler.

## Sabit sözleşmeler
- Mochizuki only. MFG Unlocker1.7.0.1145, XeFG1.3.1.78, XeLL1.3.2.10 ve XeFGFlipQueue=off korunur.
- Eski ayarlar/profiller, Türkçe arayüz, x86 köprüleri, model otomatik bulma ve transaction/rollback korunur.
- Runtime info ABI şu aşamada616/624; yeni Fast/timing alanı icat edilmez. Replay GetFeatures/OBSERVED_WORK bit2 olmadan pozitif plannedcount'ı gerçek model işi sayamaz.
- Tarihsel testler eski arşivden SHA doğrulanmış olarak kurtarıldı; eksik testler restore edilir, eski anchor/double'lar mevcut gerçek üretim sözleşmesine taşınır. Negatif iddialar silinmez, mock kendi mantığını test etmez, skip başarısına çevrilmez.
- Test sonuçları kaynak revizyonu, komut, çıkış ve log hash taşır; final source immutable. CPU/crossbuild/softwareVulkan, Windows/RX9070XT/oyun/TV kanıtı değildir.
- Gerçek310.8 model ağırlığı bulunmaması gizlenmez; sparsefixture gerçek model sayılmaz. Proprietary ağırlıklar dağıtılmaz.
- Tam kurulum ZIP, tam kaynak, Türkçe değişiklik/teknik/test raporları, SHA256SUMS ve mevcut32MiB parçalar+tek tık birleştirici. Önceki sürümler üzerine yazılmaz.
- Kaynakta doğrulanan çökme düzeltmeleri E-Day'in çözüldüğünü kanıtlamaz. FPS/kalite/gecikme artışı ölçülmüş gibi yazılmaz.

## Doğrulama ve devam
Tam kaynak derleme, mevcut ve dahil1.4 bileşenlerin regresyonu, paket/kurulum/rollback/hash kontrolleri ve tek geniş son inceleme. Hazır paket kaydedilip kullanıcıya verildikten sonra work140 kaldığı yerden sürdürülür; ortak teslim düzeltmeleri yalnız uygun olarak taşınır, WIP ezilmez.

