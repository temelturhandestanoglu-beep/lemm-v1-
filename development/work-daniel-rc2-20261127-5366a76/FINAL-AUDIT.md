# 1.04 rc2 — son teslim denetimi

**Son ürün ZIP'i için kabul: PASS, 1.04 rc2 release candidate.** Donmuş `5366a76` kaynağına bağlı 7/7 build rolü, 45/45 CPU grubu, üç shader grubu, gerçek 34 vaka/86 komut matrisi, x64 9 ve x86 5 normal lifecycle işlemi, iki mimaride dörder settings-retry fazı, INT4 argüman kapısı, finalize ve son ZIP kimliği doğrulandı. Son ZIP'in **1983/1983 üyesi** gerçek paket ağacıyla CRC/SHA-256/boyut bakımından eşit. Bu kabul Windows, fiziksel GPU veya oyun yürütmesi iddiası içermez.

Aşağıdaki ilk matris bölümleri denetimin ara aşamasını kaydeder; tamamlanan lifecycle/finalize/ZIP sonuçları raporun son bölümlerindedir. Bu raporu da içerecek ayrı kanıt arşivi henüz üretilmediği için onun arşiv kabulü bu donmuş raporun kapsamı dışındadır.

Bu inceleme kaynak/paket/ham kanıt dosyalarını değiştirmedi ve yeni test, build veya installer süreci başlatmadı. Mevcut kaynak doğrulayıcıları, dosyalar ve kanıtlar salt okunur incelendi. Yalnız bu Markdown raporu ve `review/final-delivery-audit.json` denetim özeti yazıldı.

## Kaynak ve gerçek paket kimliği

- Kaynak: `/workspace/scratch/b4ba078c15c2/daniel104/work`.
- Commit: **`5366a762494729e3e8c5c15e19392a5218b1ee59`**.
- Tree: **`58be66c1ce46aabfec9625530c5f877a079e07fe`**.
- Canonical kaynak manifesti: **`1bac642e8d00db0a2b146c9e5fca42c4f668878ed82a8a6455e00e1fb238282d`**; 9665 dosya.
- Paket girdileri: `/workspace/scratch/b4ba078c15c2/daniel104/package-rc2-r3` altındaki standard ve NR dahil ağaçlar.
- Yeni kanıt kökü: `/workspace/scratch/b4ba078c15c2/daniel104/package-rc2-serial`.

`recipe.component('nr_submit').open_layer` ve `verify_tree` ile gerçek standard/NR ağaçları yeniden doğrulandı. HEAD/tree ve temiz kaynak snapshot'ı incelemenin sonunda değişmemiş; NR tam paket kimliği de yeniden hesaplandığında aynı.

| Kimlik | NR dahil paket | Standard paket |
| --- | --- | --- |
| Dosya / içerik baytı | **1983 / 860743171** | **2357 / 633749646** |
| Manifest SHA-256 | `18d9fe36556292a64b6b425dc7185fcd86a280c7188806bd46273d3652978ca2` | `4bd9a847d87aea239febc8d38413073f799ebfd97917c9b4247e5aadf44f832b` |
| Kritik mühür | `9ea605f284f84597b334133119d7c6c95b8c3bdb5fab747ba0525dd4a1723ead` | `c0125e31adf8416c264204add0f8e0ff4ad7968044411479607e0640c05e0e30` |
| Dosya envanteri SHA-256 | `fffd901afc75a41389f5d9dd3bf07b467ba50c37942b873ab2bcb8c3b7a197b4` | `7eb31e9fd162239f8b3c5bad5e2e501efea6b01a2c059282e6f0172932183bd8` |

Yeni kaynağın yedi ikili rolü, 45/45 CPU adımı ve üç shader grubuna ait tamamlanmış build denetimi `review/delivery-audit.md` içindedir. Burada bu build yeniden çalıştırılmadı.

## Birleşik matris: gerçek 34 vaka ve 86 komut

Mevcut `finalizer.verify_installer_evidence` birleşik `installer-evidence` üzerinde salt okunur çalıştırıldı ve geçti. Buna ek olarak her iki child'ın gerçek raporundan beklenen birleşik JSON bellekte yeniden oluşturulup bütün alanlarıyla mevcut sonuçla eşleştirildi. Vaka/komut satırları child raporlarından değiştirilmeden gelmiş; herhangi bir başarısız alt satırın başarılıya çevrilmesi yok.

| Kanıt katmanı | Vaka | Komut | Başarılı pozitif komut | Beklenen negatif ret |
| --- | ---: | ---: | ---: | ---: |
| Korunan R3 shard-00 | 17 | 43 | 30 × exit 0 | 13 × exit 1 |
| Baştan seri yürütülen shard-01 | 17 | 43 | 30 × exit 0 | 13 × exit 1 |
| Tam birleşim | **34** | **86** | **60 × exit 0** | **26 × exit 1** |

İki vaka grubu dondurulmuş `sorted(MATRIX_CASES)[::2]` ve `[1::2]` gruplarıdır; ayrık ve birleşimleri tam 34 vaka. Her fresh vakanın altı, her upgrade vakanın dokuz işlem adı ve her negatif vakanın tek işlem adı beklenen tam komut envanterine eşit. **86 komut adı ve 86 log benzersiz.**

Bütün 86 logun gerçek boyut/SHA-256'sı makbuzla eşleşti. Her birleşik log, ilgili child logunun tam bayt kopyasıdır. Korunan `reused-shard-00` dizini de orijinal R3 shard-00 ile **46/46 dosyada** aynı; bu sayı 43 log ve üç JSON kaydını içerir.

On rolün missing/tampered çiftleri ve altı mixed vaka olmak üzere **26 negatif**, ilgili payload dosyası için beklenen paket bütünlüğü reddini gösteriyor; hepsinde `rejected_before_write=true`. Altı mixed vaka uygulanmış, `previous_release_binary_rejected=true` ve `byte_identical_to_baseline=false`; **atlanan mixed istisnası sıfır**. Bu genel matrisin yükseltme tabanı 2.3.1; gerçek kullanıcı rc1→rc2 aynı ürün sürümü geçişi ayrı lifecycle kapısıdır.

Birleşik sonuç `passed=true`, `fixture_payload=false`, `input_immutable=true`, `powershell_executed=true`. Kaynak revizyonu, tam NR/standard kimlikleri, ANR tabanı ve fixture SHA'sı güncel gerçek girdilerle eşleşiyor. ANR kapısı 32 dosya, `whole_set_verified=true`, `added_runtime_files=0` değerlerini koruyor. Windows/GPU/oyun yürütme alanları `false`.

### Birleşik dosya kimlikleri

Aşağıdaki yollar seri kanıt kökündeki `installer-evidence/` dizinine göredir.

| Dosya | Bayt | Gerçek SHA-256 |
| --- | ---: | --- |
| `results.json` | 56113 | `5221dcef7c9d3aaf8d9afc34d2e060901370f057829a7804ec6dc0e37ed5334d` |
| `receipt.json` | 14484 | `d912c926c185ec994375cc158f78fd03e108bd19b4d44951a5a443a35219db89` |
| `verified-host-fixture.json` | 316 | `f8c55b160fa3044904a3ce4103b4adfbbbf872069d1eb93ce8e2edc3fb275d3f` |
| `verified-host-fixture-provenance.json` | 3203 | `fbc5048030e0a51ebeaec57bd4982d23d59c2c87f947bd47732490967379bfe0` |

### İki gerçek child'ın kayıtları

| Dosya | Korunan shard-00 SHA-256 | Seri retry shard-01 SHA-256 |
| --- | --- | --- |
| results | `baaf4f3f57cffbd6ec575d8d041dc0d9e42c71856314d3b479e6c54d3e61d151` | `024b28e13712a2c03fb41b800876c4f8b013f7cf4f834b54670651feaff5c3e7` |
| receipt | `96de095d8e0a0b49b064231314e35cccae751edeaead3b99e42cbe6de6fe10a0` | `0722b7e190ed2de0d300d79c052cc9621b58ca236fa945ebe98952fce0f66e83` |
| host fixture | `6616f3fccb85e64f7398a9a4daef997b84b60e8686ff454fa5643f49c694380b` | `71b300d63f0502ba225ea001d80aaa31768d646c92abeda02de0ccb0ed2a8bd9` |

Korunan child'ın results/receipt/host boyutları 29191/7601/316; yeni child'ın 29085/7541/316 bayt. Her alt makbuz kendi results dosyasına ve aynı gerçek paket kimliğine bağlı. Yeni retry'nin gerçek orkestrasyon kaydı `status=passed`, `exit_code=0`; argv, başarısız ikinci grubun **17 vakasının tamamını** normal recipe `matrix --cases` girişine vermiş.

## Canonical host kaydı ve türetilmiş provenance

Gerçek host girdisi **15724544 bayt**, SHA-256 **`2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`**. Üç host kaydında da `host_executed=false`; iki child kendi results SHA'sına, birleşik kayıt birleşik results SHA'sına bağlı.

Adapter `packaging/v238/integrated_fixtures.py`: **6875 bayt**, SHA-256 `57bbe4d92b9150d9879974497cf13774100ff75c2ce1e960544f872bef65a3d9`. Merge kaynağı `packaging/v236/test_nr_submit.py`: **20083 bayt**, SHA-256 `f15c74a6436def92899245975bec5c50348c08b7aad69e90800a04e90e2cac4b`. İkisi de dondurulmuş kaynak manifestine eşit.

Provenance'ın gerçek host/adapter/merge source kayıtları, iki child'ın altı JSON dosyasının yol/boyut/hash kayıtları ve birleşik results/host kayıtları mevcut dosyalarla eşleşti. Birleşik canonical host JSON beklenen beş alanın tam eşitliğini sağlıyor. Bu **iki başarılı child kanıtından türetilmiş bir bağdır**; yeniden çalıştırılmış başarılı ana matris veya host yürütmesi gibi sunulmuyor.

İncelenen resume helper'ı SHA-256 **`025759fa51dafb6724988f577507b7a9bd9ce52f2caef15c50ca186698c7544d`** değerini koruyor. Gerçek `matrix-merge` operation kaydı `passed`; logu source tail'in `Passed 34 installer cases; 86 retained command logs` çıktısını içeriyor ve kayıtlı hash/boyutla eşleşiyor. Helper algoritmasının ayrı statik incelemesi `review/serial-resume-review.md` içindedir.

## Eski başarısız koşu ve devam durumunun ayrımı

R3'ün orijinal `orchestration.json` kaydı hâlâ `status=failed`, `passed=false`, `exit_code=1`. Seri kanıttaki `prior-run/orchestration.json` onun tam bayt kopyası. Birleşik provenance ve seri üst rapor da **`matrix_parent_reexecuted=false`**, **`original_matrix_parent_exit_code=1`** değerlerini koruyor.

`prior-run`, üst orkestrasyon ve parent loglarının kopyasıdır; bütün başarısız shard'ın arşivi değildir. Orijinal R3 shard-01 sonuç/alt logları R3 ağacında ayrıca duruyor. Final kanıt arşivinin bunları ve iki önceki başarısız koşunun arşivlerini ayrı başlık altında koruması gerekir. Parent'ın planladığı `create-final-evidence.py` seçimi bu kapsamı içeriyor; oluşan arşiv ayrıca doğrulanacaktır.

İlk matris okumasında seri üst rapor **running/false** durumundaydı. O anda geçen matris kapısı genel teslim başarısına çevrilmedi. O aşamada bekleyen kapılar şunlardı; 1–4 aşağıdaki son incelemeyle kapandı, 5 ayrı arşiv üretildikten sonraki denetime aittir:

1. Gerçek rc1→rc2 aynı ürün sürümü x64 lifecycle ve dört settings-retry fazı.
2. Aynı kapsamın x86 lifecycle/settings-retry kanıtı.
3. Tamamlanmış seri orchestration'ın bütün gerçek exit/log ve başlangıç/son kaynak bağları.
4. Finalizer, son delivery receipt ve ZIP'in her üyesinin gerçek byte/hash kimliği.
5. Nihai kanıt arşivinde child/provenance/orchestration ve başarısız geçmişin eksiksiz korunması.

Canonical finalizer ek `verified-host-fixture-provenance.json` ve `resume-orchestration.json` dosyalarını otomatik delivery içine taşımaz. Bu nedenle bunların ve iki gerçek child dizininin ayrı kanıt arşivinde tutulması önemini koruyor. Bu matris gerçek oyun, fiziksel GPU, görüntü sürekliliği veya FPS ölçümü değildir.


## Tamamlanan x64 ve x86 lifecycle denetimi

İki normal lifecycle raporunun kaynak/fixture SHA'ları, exact rc1 ve rc2 kimlikleri, standard paket kimliği, PowerShell 7.4.6 dosya SHA'sı ve `input_immutable=true` kayıtları mevcut dosyalara bağlandı. Normal raporların 14 komutunun ve settings raporlarındaki sekiz fazın bütün logları gerçek boyut ve SHA-256 ile doğrulandı. Üst orkestrasyondaki normal recipe `lifecycle` argv'leri de aynı standard, NR paket, exact previous104 ağacı, PowerShell ve verified-host girdilerini kullanıyor.

| Kapı | x64 | x86 |
| --- | --- | --- |
| Normal lifecycle | 9/9 gerçek PowerShell komutu, exit 0 | 5/5 gerçek PowerShell komutu, exit 0 |
| Settings-retry | 4/4 gerçek faz, exit 0 | 4/4 gerçek faz, exit 0 |
| Üst recipe süreci | exit 0; 265.058956 saniye | exit 0; 227.919598 saniye |
| Girdi değişmezliği | true | true |
| Windows / GPU / oyun / NeuralHub yürütme | false / false / false / false | false / false / false / false |

### Gerçek 1.04 rc1 → 1.04 rc2 → rc1 → rc2 geçişi

Her iki paketin ürün sürümü **1.04**; geçişi belirleyen exact source/package/seal kimliğidir. Güncel kaynak ile önceki kaynak, kritik mühür ve core baytları birbirinden farklıdır.

| Normal aynı sürüm fazı | Paket kaynağı | Core SHA-256 | Durum |
| --- | --- | --- | --- |
| install-previous | `fab212075782a749a39608a410ffc29a0f935253` | `a8c304de4209fbafdcf7b371261165aa219d80c4878eaf155c45c09fc3898fc3` | rc1 kurulu |
| update | `5366a762494729e3e8c5c15e19392a5218b1ee59` | `3aedfef4ab472eef54ebe5d9b0eff887c7fe250835774287640579a6befdb4d4` | rc2 kurulu |
| rollback | `fab212075782a749a39608a410ffc29a0f935253` | `a8c304de4209fbafdcf7b371261165aa219d80c4878eaf155c45c09fc3898fc3` | rc1 kurulu |
| reapply | `5366a762494729e3e8c5c15e19392a5218b1ee59` | `3aedfef4ab472eef54ebe5d9b0eff887c7fe250835774287640579a6befdb4d4` | rc2 kurulu |
| uninstall | Paket mühürü yok | Yönetilen core kaldırılmış | Korunan kullanıcı dosyaları kalmış |

Bu SHA dizisi x64'te `version.dll`, x86'da `OptiScaler64/OptiScaler.dll` için normal raporda saklanmıştır; mevcut iki paketin gerçek DLL dosyaları ve manifestleriyle eşittir. x86 raporundaki altı hedef — d3d9 proxy, x64 helper host, core, NR runtime, Daniel carrier ve sidecar — ilgili fazdaki gerçek paket dosyalarına bütünüyle eşleşiyor. NR runtime ve carrier rollback'te exact rc1 baytlarına dönüyor. x64 fresh install ve repair ayrıca yeni core ile yeni mühürü, uninstall ise kaldırılmış durumu doğruluyor.

Normal senaryolardaki korunan haritalar frozen fixture'ın deterministik kullanıcı baytlarından yeniden oluşturuldu ve raporun **tam kümesiyle** karşılaştırıldı. Fresh sırası 6 → 15 → 15; aynı sürüm sırası 6 → 15 → 17 → 17 → 17 girdidir. Artışlar fixture'ın kullanıcı ayarlarını ve update sonrasında iki yeni özel modeli eklemesidir. Son model eklenişinde index dosyası bilinçli güncellenmiş; sonraki rollback/reapply/uninstall bu yeni index'i ve bütün kullanıcı dosyalarını korumuştur. Game.exe, save.dat, ilk FG/NR modelleri, store ayarları, özel host/model yolları, iki yardımcı INI, iki RTXMFG preset ve aktif Daniel INI hashleri beklenen değerlerdir.

### Settings-retry, F5 ve Fast kayıtları

`recipe.settings_fixture().verify_report` iki tamamlanmış rapor üzerinde salt okunur geçti. Bu profil bağlamı `LegacyFlowEngine=1` şeklindeki önceden kaydedilmiş F5 seçimini de içerir. Gerçek fixture dosyası **13289 bayt**, SHA-256 **`3c338bc75d6671478f2ec40ce65e05ec2b73bab7a390809b9f782c7c268913b1`**; iki rapora ve canonical kaynak manifestine eşittir.

Sekiz fazın her birinde ürün sürümü 1.04'tür. Sıra **install-previous(rc1) → upgrade(rc2) → retry(rc2) → rollback(rc1)**. İlk iki faz `legacy.ini`, son iki faz `saved.ini` baytlarını korur. Legacy'de Daniel NR/FG etkin, `DanielNrPasses=3`, `LegacyFlowEngine=1` ve özel RuntimePath/DataPath vardır. Saved dosyası legacy'ye yalnız `DanielNrFastEnabled=false` ve `DanielNrFastStrength=2.3` ayarlarının eklenmiş halidir. Her fazda 14 korunan girdinin tam kümesi — özel FG/NR modelleri/index, store settings, gerçek pinned host, iki yardımcı INI, iki preset ve ilgili profil — eşleşti.

Settings raporu kurulu core SHA'sını ayrı alan olarak saklamaz; dondurulmuş fixture her fazda exact paket kimliğini kullanarak gerçek core baytlarını denetler. Yukarıdaki old/new/old/new tablosu normal lifecycle'ın kalıcı kaydıdır. Geçici oyun fixture dizinleri işlem sonunda temizlenmiştir; bu son denetim kalıcı rapor/INI/log baytlarını ve kaynak sözleşmesini inceler.

| Kalıcı rapor / bağ | Bayt | SHA-256 |
| --- | ---: | --- |
| x64 normal results | 21411 | `3f514da9315795d91fcf2f7cac1924297208e08d71b326cc14f1c2d831bb2d93` |
| x86 normal results | 17871 | `c8ced8aeb6b9207e8050af23e12c31e8a0864cf3357891613dd84ac0a0e1f561` |
| x64 settings results | 10159 | `1824056c76a1ab50cd580d1fd2dff04d65593db5beee4dcc4b920dc70f4b6ab9` |
| x86 settings results | 10835 | `eaf95621cc3a99d313df9c1e92c93393822f955f1e907571109455247c837e5e` |
| x64 canonical host bağı | 316 | `dce695abae8f208326acc8449c75cc7ad0fa44eb94de2cdf951681141ba60424` |
| x86 canonical host bağı | 316 | `a0c50ff92dc958dc8004c274cd073b03a8e90a2aa2c3e13de120289de560c852` |

Her settings raporundaki `lifecycle_sha256`, üstteki kendi normal raporunun gerçek SHA'sıdır. Host kayıtları adapter/host sabitleri ve aynı normal results SHA'sının tam beş alanlı canonical nesnesidir; host çalıştırılmamıştır.

## Son build çıktılarının payload'a bağlanması

Önceden bağımsız doğrulanmış başarılı R2 build yeniden çalıştırılmadı. Mevcut yedi raw `build-result.json`, paket içindeki yedi build evidence kopyası ve `BUILD-INFO.json.builds` nesneleri karşılaştırıldı; bütün alanları eşit. Her gerçek package PE dosyası kendi build dizinindeki fiziksel ikiliyle aynı boyut/SHA'ya sahip. PE mimarileri ve export kimlikleri gerçek dosyadan okundu. Kaynak revizyonları 5366a76; build özeti raw report hashlerine bağlı.

| Rol | PE mimarisi | Bayt | Paket ve build ortak SHA-256 |
| --- | --- | ---: | --- |
| core | x64 | 36956160 | `3aedfef4ab472eef54ebe5d9b0eff887c7fe250835774287640579a6befdb4d4` |
| host | x64 | 193024 | `ae201219d346c9a8a9829e8eacd43def869aecfbd7345861a7ca4bfee1ed8199` |
| nr-runtime | x64 | 2613248 | `165497964f6bfd55b5be2b2d46e0de10ed6bf09806aaff173ce2c9f778a0dd6a` |
| dxgi | x86 | 278528 | `80bae6aaf164191dd9d2d074a1a15933e74a590b603d944669fecbccc96e9385` |
| d3d9 | x86 | 212480 | `9a5793928297d45f717b3e991a129633cd892958188604b20d25908f83f06a31` |
| opengl32 | x86 | 215552 | `30a8cc744131658cbad454fcc26c58dbe7cd84acda6256b548ecc274a654a4df` |
| daniel-carrier | x64 | 140288 | `0215790b7c6537d747dd725d0ef65429387c5b48909a926fd3b8f0b89bd6b64d` |

Daniel carrier'ın dokuz export sözleşmesi, `LemmylevniFfxCopyRetainSource` dahil, korunuyor. Export SHA'sı `ff293ffc9f6bf5fd0c7668205d872a31db038cf060ec1ab0eb69ec6c613d82b4`; sidecar dosyası DLL SHA'sı ve tek newline ile birebir eşittir.

Mevcut 45 adımlı CPU raporu ve paket içindeki kopyası byte-identical; SHA-256 `254c9526aecbcfd5b8cd589f334219f945e271677304c5becce4220a7313ec86`. Üç standalone shader sonuç dosyasının gerçek hashleri önceden denetlenmiş `build-gates-summary-r2.json` kayıtlarıyla eşleşti. AE ve native preview derleme/kimlik kanıtıdır; MotionViews readback yazılım Vulkan/llvmpipe ortamındadır. Bu kayıtlar fiziksel GPU veya oyunda çalışma iddiasına dönüştürülmedi.

R3'ün tamamlanan `standard-assemble`, `nr-assemble` ve `int4-arguments` komutları exact argv, gerçek exit 0 ve log hashleriyle korunmuş. INT4 raporu **665 bayt**, SHA-256 `abaa5246b08ecb688429f1a968922ba4ac34d925973ee4a16f3903b94a1aa501`; `Passed=true`, `PowerShellExpressionsExecuted=true`, `NativeModelGenerationExecuted=false`. Üç gerçek argümanın veri dizini mevcut `normal/dlssnr-amd/int4` yoludur; yinelenen `compat-model-tools/int4` yoktur. Bu kapı argüman sınırını doğrular; native model üretimini yürüttüğünü iddia etmez.

## Rc1'e göre son payload ve ayar kapsamı

Ayrı bağımsız dosya denetimi **mevcut 5366a76 paketinin bütün gerçek dosyalarını** exact fab2120 rc1 ağacıyla yeniden hash'ledi; eski dc570a7 karşılaştırması genellenmedi. İki ağaçta da 1983 dosya, aynı ad/path kümesi ve sıfır symlink var. Eklenen/silinen dosya yok; **1931 dosya boyut ve SHA bakımından aynı, 52 dosya farklı**. Toplam içerik 860730573 → 860743171 bayt, artış 12598 bayt.

Çalışma payload'ındaki dört farkın tam listesi:

1. `opennr/OptiScaler.dll`.
2. `opennr/MochizukiNrRuntime.dll`.
3. `opennr/OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll`.
4. Aynı carrier'ın `.sha256` sidecar'ı.

Kalan 48 fark: 8 kullanıcı dokümanı, 30 evidence dosyası, 3 kök build/source/test metadata dosyası, NeuralHub ekinde 2 metadata dosyası ve installer'ın 5 metadata/seal dosyasıdır. **Installer'ın 14 PowerShell dosyası tamamen aynı.**

| Korunan kapsam | Birebir eşleşen dosya |
| --- | ---: |
| normal | 759/759 |
| bundled | 44/44 |
| compat-assets | 330/330 |
| mfg | 3/3 |
| Tarihsel | 165/165 |
| Dağıtılan INI | 3/3 |
| .bin model/veri dosyası | 279/279 |
| XeSS / XeFG / XeLL DLL | 4/4 |
| ANR alt dizini | 30/30 |
| x86 helper/proxy dosyaları | 4/4 |

Resmi NR DLL `Ekler/NeuralHub-NR/nvngx_dlssnr.dll` de **266424944 bayt**, SHA-256 `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f` olarak aynıdır. Bu ek dizinin iki metadata dosyası değiştiği için dizinin tamamının aynı olduğu söylenmez. Yeni build makbuzunun varlığı, x86 helper/proxy baytlarının değiştiği anlamına gelmez. Açıklanamayan payload veya kullanıcı ayarı değişikliği bulunmadı.

## Tamamlanmış orkestrasyon, finalize ve son ZIP

Seri üst rapor artık **status=passed, passed=true, exit_code=0**, errors boş. Toplam **13 gerçek üst komutun** her biri exit 0 ve kayıtlı gerçek log hash/boyutuyla eşleşiyor; iki operation da passed ve kendi loguyla bağlı. Start/pre-finalize/end kaynak kayıtları aynı; üç evrede revizyon 5366a76, temiz çalışma ağacı ve aynı on helper/kaynak pinidir. 61 özgün R3 evidence pini hâlâ gerçek dosyalara eşittir.

`serial_package_wrapper_executed=false` ve `matrix_parent_reexecuted=false` korunuyor. Tam seri wrapper'ın veya eski başarısız parent matrisinin geçtiği iddia edilmiyor. Başarı, korunan gerçek 17/43 child, tamamı yeniden seri yürütülen 17/43 child, exact birleşim ve ardından çalışan lifecycle/finalize girişlerine aittir.

Finalize'in gerçek exit'i **0**; stdout JSON'u delivery receipt ile birebir aynı içeriğe bağlı. Teslim evidence kopyalarının tam dosya kümeleri doğrulandı: **89 installer, 20 x64, 15 x86**, toplam 124 dosya. Her biri test edilmiş kaynak evidence dosyasının tam boyut/SHA kopyasıdır. Birleşik matrisin ek provenance dosyası canonical delivery'e otomatik kopyalanmaz; ayrıca kanıt arşivinde korunacaktır.

| Son teslim nesnesi | Bayt | SHA-256 |
| --- | ---: | --- |
| Ürün ZIP'i | **517942396** | **`1c13db4e77c538ea121f1eb0c471905676dd4236efaf9ba85980f82cebc78ded`** |
| delivery-receipt.json | 9247 | `3045f7dfefbc3c6f6893c895a156f728a219ea0cc2411ed362b0f35b3f0df5aa` |
| resume-orchestration.json | 59536 | `4c38588248b67035b037dc063bb9965ba31a1e9ac8d49ec3efb17aedeb14ee73` |
| Makine tarafından okunabilir bu denetim | 8965 | `5540f6c25cfb4449d85e59386706ffcead8356fdb397633de70d02af74bb5839` |

Gerçek ürün ZIP yolu: `/workspace/scratch/b4ba078c15c2/daniel104/package-rc2-serial/delivery/Lemmylevni-1.04-NR-Dahil.zip`.

ZIP'in **1983 üyesinin tamamı** açılarak okundu. Her üyenin CRC denetimi, SHA-256'sı ve açılmış boyutu gerçek immutable paket ağacına eşit. Üye kümesi tam, adlar benzersiz ve case-fold çakışmasız; bütün girdiler düzenli dosya, şifresiz ve beklenen tek kök altındadır. Toplam açılmış içerik **860743171 bayt**. ZIP, receipt ve source/package manifest/critical/inventory kimlikleri aynı ürünü gösteriyor. Kaynak denetim sonunda da temiz HEAD 5366a76 / tree58be66c olarak kaldı.

Paket `release_build=rc2`, `release_channel=candidate`, `stable_release_accepted=false` taşıyor. Kabul seviyesi **release candidate**; Windows/GPU/oyun, FPS veya görsel eşdeğerlik sonucu yok.

## Başarısız geçmişin korunduğu sınır

- **dc570a7:** Tam build ve genel matris geçmişti; aynı ürün sürümü settings-retry upgrade fazı, fixture'ın yanlış version karşılaştırması nedeniyle eski core'u bekleyerek başarısız oldu. Bu başarısız kanıt başarısız olarak kaldı. 5366a76 değişikliği yalnız `settings_retry.py` kimlik seçimi ve `test_release.py` regresyonudur; üretim/installer kodu değişmedi. Yeni kaynak için fresh build ve bütün yeni gerekli kapılar yürütüldü.
- **5366 R2, matrix jobs4:** İlk rollback'lerde genel hata. Seri fresh64 tanısı 6/6 geçti. Genel installer catch exception tipini saklamadığı için kesin errno/ENOSPC iddiası yok; kayıtlı disk bütçesi sorunu ayrı tutuldu.
- **5366 R3, matrix jobs2:** Birinci child tam başarılı, ikinci child upgrade64 uninstall'da başarısız; parent exit 1 korundu. Seri devam başarılı child'ı byte-identical kullandı ve başarısız 17 vakalık grubun tamamını yeniden çalıştırdı.

İlk iki başarısız arşiv:

- `failed-dc570a7-verification.zip`: `58dfdca27ac36006aba9b7a5db0c8099caa0e896d316692c96f04a2a69c8e241`.
- `failed-parallel-5366a76-verification.zip`: `ce580f14a917052db73016bdaabb0649906fc9613623a44cb4e43de087b4de96`.

Bu donmuş raporun sonunda ürün ZIP'i/receipt/kapı kabulü tamamdır. Ayrı final kanıt arşivi, bu rapor ile gerçek child/provenance/orchestration ve R3 başarısız alt loglarını topladıktan sonra arşivin kendi tam üye/hash denetimi ayrıca yapılmalıdır; arşiv henüz oluşmadan burada geçmiş gibi gösterilmemiştir.
