# Lemmylevni 1.4.0 kaynak arşivi

`SOURCE_REVISION.txt` derlenen Git revizyonunu, `SOURCE-SHA256.json` arşivdeki dosyaların boyut ve SHA-256 kimliklerini kaydeder. `tracked` işareti Git ağacındaki dosyaları ayırır. `Ek-Bilesenler` klasörü devralınan ikililerin lisans ve dosya kimliklerini içerir. Sürüm farkı, 1.3.9 teslim revizyonundan başlar.

## Yeniden derleme

Windows x64 ana DLL ve Mochizuki DLL için `packaging/h025/rebuild` altındaki çapraz derleyici betiklerini kullan. Komutların gerektirdiği Clang/LLD, MSVC CRT/Windows SDK, DXC ve glslang araçlarının kimlikleri ayrı test kanıtı arşivinde kayıtlıdır. `tools/build-dx9-host-cross.py` ve `tools/build-nr-replay-cross.py` kaynak kimliği ve dosya hash'lerini arşivden doğrulayabilir. x86 köprüleri için kanıt arşivindeki derleme tarifi kullanılır.

`python tools/build-nr-fast-single.py --check --glslang <glslang-yolu>` kaynak GLSL'den Method 4 SPIR-V dosyalarını yeniden üretip arşivdeki dosyalarla karşılaştırır. Yeni paket hazırlanırken kurucunun temel çalışma zamanı listesi oluşturulduktan sonra `--install-package <paket-klasörü>` kullanılır. Bu adım iki SPIR-V, GLSL kaynağı, manifest ve lisans ekler.

RenoDX SPIR-V modülleri ve özgün GLSL kaynakları eksik olan iki teşhis modülü devralınmış baytlardır. Kaynak ağacı, bunların tümünü yeniden üretmek için gereken özgün gölgelendirici kaynaklarını içermiyor. Test kanıtı ayrı arşivde yer alır. Kapalı NVIDIA model dosyaları dağıtıma dahil edilmedi.
