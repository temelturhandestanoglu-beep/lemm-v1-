# 1.5.9.1 ANR geçiş testi

1.5.9’da ana ANR düğmesinin BO2 köprüsünde yanlış girişi dosyaya kaydettiği, ikinci düğmedeki ANR isteğinin de aynı menü çiziminde XeFG isteğiyle değiştirilebildiği yeniden üretildi. Test, 32 bit oyun köprüsünde çalışan XeFG ile başlar. Menü seçiminden sonra üretim kodundaki kare sınırı ve sağlayıcı seçimi çalıştırılır. Grafik sürücüsü ve pencere işlemleri test nesneleriyle temsil edilir.

Başarı senaryosunda bir istek bir ANR sunum zinciri kurar. XeMFG’ye dönüş ayrıca sınanır. Hata senaryolarında önceki sağlayıcının korunması veya yeniden kurulması, eksik taşıyıcıda çalışan sağlayıcıya dokunulmaması ve sonraki 30 menü çiziminde aynı isteğin tekrar çalıştırılmaması kontrol edilir.

1.5.9.1 için canlı BO2 FPS’si, kare süresi ve giriş gecikmesi ölçülmedi. `anr-b16-1080p.json` önceki 1.5.9 sürümünün görüntü testidir.

## Call of Duty 2, 2560 × 1440, RX 9070 XT

1.5.9 günlüğünde 22:55:28.346’da Apex seçimi uygulandı. Apex’in ilk NGX özelliğini oluşturma çağrısı 3,109 saniye sürdü. Mochizuki ağı 22:55:36.297’de hazır oldu. Ardından 22:55:43–22:56:18 arasında kaydedilen beş saniyelik pencerelerde saniyede 37,5–38,3 oyun karesi ve 75,0–76,6 sunum çağrısı görüldü. 1.200 oyun karesi için yaklaşık 2.400 NR çağrısı yapıldı. Bu sayılar kaynak kare ve sunum çağrısı sayaçlarıdır.

Geçiş sırasında iç D3D12 zinciri, sunum yolunu yerel D3D12 olarak işaretliyordu. Dış D3D11 köprüsü hâlâ kareyi işlediği için iç sunumda aynı kaynak kare yeniden işlenebiliyordu. Bu sürüm geçişten sonra etkin köprünün kimliğini geri yazar.

Aynı gün kaydedilen ikinci oturumda oyun doğrudan Apex ile açıldı. Her iki oturumun son 1.200 kaynak karesi kullanıldığında, 1.5.9’da canlı geçişten sonra 31,597 saniye (37,98 kare/sn), yeniden açılışta 16,727 saniye (71,74 kare/sn) ölçüldü. Canlı geçişteki köprü durumu 0, yeniden açılıştaki 1 idi. Oyun sahneleri birebir eşlenmedi. Bu rakamlar önceki sürümün iki oturumuna aittir.
