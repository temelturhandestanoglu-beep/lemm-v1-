# Dışarıdaki iki sürüm: OpenNR 0.8.2 ve OptiScaler-F5 0.1.44

25 Aralık 2026. İstek: OpenNR 0.8.2 için "işimize yarayacak bir şey var mi", F5 0.1.44 için "katılacak bir şey varsa kat".
Ölçü: Mustafa'nın dört şartı. Görüntü bozulmayacak, artefakt çıkmayacak, FPS düşmeyecek, stabilite bozulmayacak. Hiçbiri RX 9070 XT'de veya oyunda denenmedi.

Kaynaklar: `MatheusFerreiraS/OpenNR-OptiScaler` `v0.8.1-opennr..v0.8.2-opennr` (`6e14c479`, 76 commit) ve `janblade/optiscaler-f5-dlssnr-multipass`
`v0.1.43..release/0.1.44` (`e3611aef`, 50 commit). Alınan her değişikliğin yazarı denetlendi: hepsi Matheus Ferreira de Souza ya da janblade.

## Alınanlar

| Kaynak | Ne düzeliyor | Bizdeki commit |
|---|---|---|
| f3ee3b8a, 9ebccee5, 08246d27 | Eski oyunlar: ayar yapısı oyunun istediği gibi kalıyor, tam ekrandan dönen pencere kendi biçim ve boyunda | `d7b333e5` |
| b17364bd | Menü açıkken joystick son görülen yerde okunuyor | `d7b333e5` |
| 3481a467, f1b3efe3 | İkinci pencerenin aygıtı köprünün kopyasını düşürmüyor | `d7b333e5` |
| b0c263e2 | İş parçacığı bitmiş gizli pencere yeniden açılıyor | `d7b333e5` |
| 45f1a4db | Anti-Lag 2 verisi bir kez yazılıyor (aşağıda) | `57437546` |
| 4b156afa | İki `sl.interposer.dll`: kancalar birer kez sökülüyor | `57437546` |
| 4339f448 | Bırakılan yükseltici, kart işini bitirince siliniyor | `57437546` |
| b0190a96 | Bağdaştırıcı listesinin sonu null | `57437546` |
| 7449bcec | Aynı anda açık iki ayrık geçiş ayrı sayılıyor | `57437546` |
| 774c4c93, 82fbb71d | Renk uzayı eski takas zincirinden taşınmıyor; ForceHDR'ınkini menü ve NR biliyor | `57437546` |
| 3e1a1008, 3dd257d9 | Kişi koruması ilk geçişi yeniden alıyor, Hızlı'da tek geçiş sayıyor | `599cd58d` |
| e82d7c8b | Kaynak kodlaması değişirken NR sürüyor | `599cd58d` |
| a2f929ad | Odaklı NR'nin dış pikseli parlak komşusunun değişimini almıyor | `599cd58d` |
| 033f9c88, 2d8a18a1 | Menüdeki ağ adı; ön işlemenin Sıfırla düğmesi | `599cd58d` |
| 68e4e7f3, e270064e, 6e14c479, OpenFG 0.1.4 | Girdiler yerinde okunuyor; Streamline'da üretilen kare "gösterme" diye işaretli kalmıyor | `26e935b8` |
| c8fd12e6, OpenSR 0.1.5 | Kurulduğu boydan büyük çizilen kare olduğu gibi alınıyor | `26e935b8` |
| F5 #489, #491 | Oyunun tamponları boşuna tutulmuyor | `4fc56a78` |
| F5 #494 | D3D11 yükselticisine D3D12 kuyruğu verilmiyor | `4fc56a78` |

### Yayındaki 2.1.18'i de ilgilendiren: Anti-Lag 2

AMD'nin kare üretimi, sunuştan önce takas zincirinin özel verisini okuyup içindeki adresten çağırıyor. DXGI o veriyi kilitsiz tutuyor, her yazma eski
bloğu boşaltıyor. OptiScaler her sunuşta yazıyordu; OpenFG 3× ve üstünde bu, sunucunun kendi iş parçacığından başka bir iş parçacığı. Sonuç:
`amd_fidelityfx_framegeneration_dx12.dll` içinde erişim hatası (OpenNR'nin notu: +0x7c25 ya da +0x7c99). Mustafa'nın 24 Aralık'taki üç günlüğünde çökme
satırı yok; günlüğün bir çökmeyi yazmamış olması da mümkün.

## Alınmayanlar

| Kaynak | Neden |
|---|---|
| OptiFG'nin kare seçimi (d9a15637, b9904633, 0aa2a28c) | XeFG'nin hangi kareden üreteceğini değiştiriyor ve oyunun bütün komut kuyruğuna, listelerine kanca atıyor. Mustafa'nın DX12 oyunları (Cronos, Black Flag Resynced) günlüklerinde `FGInput: DLSSG`; o yolu kullanmıyor. GPU'suz denenemez |
| Hale süzgeci (6ab53b21, a0aa744e, f8c24d80, 8cfcadc8) | Yalnız en az iki gerçek geçişte çalışıyor. Sade'nin kendi hale ayarı var |
| R16F arabellek (f0cb4afa) | Eski oyunlarda HDR arabellek dönüşümü. Listesindeki oyunlardan hiçbiri kullanmıyor, renk yolunu değiştiriyor |
| c583a50b (D3D10 menüsü) | Bizde o kusur yok: kareler NR kapalıyken de geçiyor |
| 73cde7a8 | Bizde zaten var |
| 891d5692 | Temel sayfası bizde başka |
| Vulkan düzeltmeleri, OpenRR 0.2.3 | Kullanılan oyunların yolu değil |
| OpenSR'nin Output Scaling boyu (5ae6fa90, 5d9cb61c, 5587e7ad) | Bizim yükseltici sınıfımıza uymuyor; seçenek kapalı geliyor |
| F5 #487 `SceneChangeThreshold` | XeFG'nin sahne kesme eşiği, yalnız INI'de. Kendi notuna göre ölçülmemiş |
| F5 #488 XeFG'de arayüz birleştirme varsayılan açık | Seçenek bizde var (FG → XeFG → Arayüz birleştirme), kapalı geliyor. Varsayılanı değiştirmek üretilen karedeki HUD'u değiştirir; oyunda denenmeden açılmaz |
| F5 #485 FSR sürüm listesi | Bizde 2.1.17'den beri denetleniyor |
| F5 #486 sıfır boylu yeniden boyutlama | DX11 köprüsündeki 2.1.17'de düzeltildi; DLSS-G çıkışı AMD'de kullanılmıyor |
| F5 #492 çeviri önbelleği | Bizim çeviri tablomuz başka, o önbellek yok |
| F5 #494'ün kalanı, #495 | F5'in kendi "Finished Picture" yolu |
| F5 #484, #493, f5low kiti | NVIDIA'nın sürücü ayarı; Çince; kaynağı kapalı kit |

## Sınama

- Burada (Linux): iş akışının Linux'taki bütün sınamaları. Eski kodda kırmızı olanlar: `sr_lifetime`, `dxgi_release_lifetime`, `exposure_hold`, `upscaler_time_api`.
- Windows'ta, aynı sınamalar düzeltmeden önceki kodda ve düzeltilmiş kodda (`.github/workflows/onr082-kirmizi.yml`, koşu 51765376655 ve 51766103395):

  | Sınama | Önceki kod | Yeni kod |
  |---|---|---|
  | Bağdaştırıcı listesinin sonu | hata | URUN_LISTE |
  | İki `sl.interposer.dll` (ayrıca `dlssg` girdisiyle) | erişim hatası, iki koşuda da | URUN_SL |
  | Anti-Lag 2, her sunuşta yeniden yazma | `amd_fidelityfx_framegeneration_dx12.dll+0x7c25`'te çöküş (10697. ve 509. kare) | bir kez yazılınca 6/6 sağlam |
  | 32-bit köprü ve gizli pencere | 11 satır hata | geçti |
  | Aynı anda açık iki ayrık geçiş | "one split transition still open" | geçti |

- İlk laboratuvar koşusu (51764613652) sınamaların kendi üç kusurunu gösterdi: eksik `dxgi1_4.h`; "v1" aramasının depo adındaki `lemm-v1-` ile eşleşmesi;
  koşucunun Windows'unda olmayan `ID3D12GraphicsCommandList7` ve üstünün istenmesi. Üçü düzeltildi, beklentiler gevşetilmedi.
- Porttaki bir hata burada yakalandı: kişi korumasının görüntüsü bizde olmayan iki alanla isteniyordu (`capW`, `capH`); `nrgpu216` derlemedi, düzeltildi.
