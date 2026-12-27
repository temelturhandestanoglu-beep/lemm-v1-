# 1,00 için tek geçişli tanısal karşılık

[Başlatıcı](direct.py) gerçek Small veya Silver ağını, normal RenoDX işlemesi içinde her karede bir kez değerlendirecek ayrı bir deney hazırlar. Amaç, 1,00 düzeyindeki iki yuvalı yöntemlerin karşısına tek geçmişli doğal bir referans koymaktır. Bu dizinde sunulan kanıtlar yalnız derleme, statik kimlik denetimi ve CPU testleridir. Görüntü sonucu, kalite kararı veya hız iddiası yoktur.

## Yol

[Üretici](build_direct.py) [direct.hpp](../../../one/direct.hpp) içindeki açık 1,00 isteğinin sonuç ayarlarını ilk ve tek Stage kurulmadan uygular. Mod 0, geçiş sayısı 1, Sade 0, kare yeniden kullanımı kapalı. İlk stil ve yoğunluk varsayılanları 0 ve 1. Arayüzdeki 1,00 tanı etiketidir. Bu yolda hızlı geçişin güç ofseti hesaplanmaz. İki yuvalı ön işlem, V3, Chime veya başka bir aday çağrılmaz. Herhangi bir yol uyuşmazlığı deneyi keser. Özel varlık kökü oluşturulurken renodx_il ile başlayan sekiz SPIR-V dosyası dışarıda bırakılır. Ortak kuruluma, sürücüye ve ürün kaynaklarına yazılmaz.

Tek süreçte tek model ve tek sahne kullanılır. Standart 320 × 320 SDR kodlama, ağın renk ve stil işlemleri, geçici geçmiş, RenoDX son işleme ve RGBA8 geri okuması korunur. Bu nedenle çıkan görüntü ham ağ tensörünü temsil etmez. Tek geçişli geçmişin oluşumu ve kullanılan ağ girdileri iki yuvalı yoldan ayrılabilir. Ölçülecek farkı yalnız son renk kodlamasına atfetmek mümkün değildir.

- İlk kare t = 0'da bir sıfırlama ve sıfır geçmiş tüketimi gerekir. Sonraki yedi karede her seferinde aynı tek özellik kullanılır, geçmiş tüketilir ve sıfırlama yasaktır. Sekiz çağrı yapılır. Small için kare başına 77, Silver için 153 ağ gönderimi doğrulanır. Sayaçlar tüm Vulkan işlerini veya süreyi ölçmez.
- Şerit her karede sekiz piksel sağa ilerler. Başlangıçta x = 32…55, y = 21…299, RGB = (240,190,100). Sonraki karelerde şeritte geri hareket (−8,0) FP16 piksel birimindedir. İlk karede ve şerit dışında sıfırdır. Şeritsiz eşte tüm hareket sıfırdır. Her iki giriş de yapaydır.
- Her kare için sıra, yuva, sıfırlama, geçmiş, gönderim, alfa, kırmızı kanal aralığı ve girdiye göre değişen piksel sayısı denetlenir. Ham çıktı karelerinin ve tüm akışın SHA-256 özeti tutulur. Kayıttaki reconstructed_rgba_mv_sha256 çiftleri, Python'da yeniden üretilen girişleri imzalar. GPU belleği üzerinde ayrı bir giriş ölçümü yapılmaz.
- Ayrı tekrar karşılaştırması için iki dizinin günlükleri ve ham baytları bağımsız doğrulanır. Tüm kare ölçümleri ve özetleri eşleşmelidir. Yazılım sürücüsü llvmpipe ve 32 hatlı shuffle denetimi gerekir. Bu deney donanım GPU ölçümü veya oyun kaydı değildir.

## Tekrar

Aşağıdaki komutlar mochi dizininden çalışır.

    source /workspace/scratch/env.sh
    lab=/workspace/scratch/mochi40
    export LD_LIBRARY_PATH="$lab/deps/root/usr/lib/x86_64-linux-gnu:/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
    export TMPDIR="$lab/direct41"
    taskset -c 0 nice -n 16 python3 -B -m unittest discover -s one/control -p test_direct.py -v

[Derleme kaydı](build.json) özgün CPU laboratuvarının trained.cpp, başlık, çekirdek, yardımcı kaynak ve bağlı nesne kimliklerini, türetilmiş kaynak ile ikili özetlerini tutar. Bu laboratuvarda çalıştırılabilir dosya hazırdır. Yalnız hiç kurulmamış bir build alt dizini için derleme komutu aşağıdadır. Var olan dizinin üzerine yazılmaz.

    taskset -c 0 nice -n 16 python3 -B one/control/build_direct.py

Derleyici alt süreçleri 600.000.000 bayt sanal adres sınırıyla çalıştı. Tepe yerleşik bellek 186.432 KiB oldu. Derleyici fclose işlevinin şablon argümanındaki özniteliklerini yoksaydığını bildirdi. Dosya kapatmanın dönüş değeri ayrıca denetleniyor. Her iki model için temel dosyalar, LLVM, dalga ve bellek sınav kayıtları doğrulandı. IL dosyaları ve geçici önbellek hariç kök başına 126 dosya bekleniyor. Ortak bağımlılık dizinleri LD_LIBRARY_PATH içinde yoksa LLVM 20.1 bulunamadığı için ön denetim durur.

Yalnız gerçek bir ölçüm istendiğinde kullanılacak komutlar aşağıdadır. İlk iki komut gerçek ağı başlatır. Üçüncüsü yalnız önceki kayıtları okur. Model için small veya silver, sahne için stripe veya bare kullanılabilir. Her yeni ölçüm ayrı bir ad gerektirir.

    python3 -B one/control/direct.py small stripe a --execute
    python3 -B one/control/direct.py small stripe b --execute --compare a
    python3 -B one/control/direct.py small stripe b --compare a

İlk kaydın konumu /workspace/scratch/mochi40/direct41/small-stripe-a altındadır. Çıktılar colour.rgba, run.log, status, launch.json ve record.json dosyalarıdır. Ayrı kimlik ve ağırlık denetimlerinin tekrarı için özel varlık kökü ve özgün laboratuvar korunmalıdır. Ön koşullar sağlanmadığında, çıkış eksik olduğunda veya kayıt değiştiğinde başka bir yöntem denenmez. Komutlara --execute verilmedikçe ürün, ağ ya da Vulkan çalışmaz.
