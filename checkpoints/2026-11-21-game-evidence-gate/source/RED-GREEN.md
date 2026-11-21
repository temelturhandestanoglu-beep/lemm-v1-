# Tip bütünlüğü: gerçek ürün şemasıyla RED → GREEN

İlk tanı aracı, yalnızca elle yazılmış JSON fixture'larıyla 7/7 geçiyordu. Gerçek `GameTestJson` C++ üretim gövdesinden çıkan bir XeFG örneğini **yanlış reddetti**: `bitiste_eski` gerçek şemada `bool`, `daniel_uretim_gozlemi` ve `daniel_sunum_gozlemi` ise sayısal örnek sayısıdır. İlk bağımsız gerçek başlık derleme girişimi `telemetry/FrameDropTrace.h` include path'i eksikliğinden başarısızdı, yol eklendikten sonra kaynak başlıkları derlendi.

RED gözlemi: XeFG fixture'ının orijinal `GameTestJson` sonucu `temiz_ornek=true`, `kapsam_eksikleri=[]` olmasına rağmen başlangıç doğrulayıcısı `invalid_counter:bitiste_eski` ve iki `invalid_observation_flag` hatası veriyordu. Bu **ürün hatası değildir**, yalnız yeni tanı aracının test fixtures'ındaki yanlış tip varsayımıdır. Test beklentileri gerçek şemaya göre düzeltildi: stale flag bool; iki vendor counter natural integer, sıfır gözlem için sıfır.

GREEN: yedi Python birim denetimi ve iki `GameTestJson` C++ fixture senaryosu aynı kaynakta geçti. Sadece XeFG örneğinde `session_telemetry_usable=true`, `actual_generated_and_displayed_frames_verified=false`, `product_release_authorized=false`. Daniel örneği bilerek `session_telemetry_usable=false` ve `ngx_evaluate_success_only` kaldı. Bu senaryolar özelleştirilmiş CPU fixture'larıdır, gerçek oyun/Windows/GPU başarısı değildir.

Hiçbir üretim kodu, kullanıcı profili, menü, yüklü oyun, model veya paket değiştirilmedi. Bu araç ürünün mevcut teşhis JSON'unu dışarıdan doğrular ve hiçbir durumda ürün yayımına izin vermez.
