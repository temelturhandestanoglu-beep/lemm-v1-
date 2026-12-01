# A4 WIP — sınırlı hizalama deneyi

- Taban: 8d38652b92adefd81e071dd0ccfa5e1cf4afb9db
- Aday: WIP-A4-8d38652b.patch, commit 7c91c8fa72b1554ae17f03b4b2bd56d5bc18b062.
- 12 dosya, 31 hunk; her hunk bağlamı GitHub'dan okunan taban metninde tekil eşleşti. Git apply ve ürün derlemesi yapılmadı.
- İkinci packed alan: tools/dx9-x86/bridge.h, request.textCount; std::min öncesinde uint32_t yerel kopya.

Bağımsız küçük C++ fixture (ürünün 56 bayt Frame ve 100 bayt LifecycleFrame düzeni, softDeadline offset 92; -fshort-wchar):

    clang++ -std=c++20 -fshort-wchar -fsanitize=address,undefined -fno-sanitize-recover=all -g packed.cpp -o red
    clang++ -std=c++20 -fshort-wchar -fsanitize=address,undefined -fno-sanitize-recover=all -g -DGREEN packed.cpp -o green
    ASAN_OPTIONS=detect_leaks=0 ./red
    ASAN_OPTIONS=detect_leaks=0 ./red textCount
    ASAN_OPTIONS=detect_leaks=0 ./green
    ASAN_OPTIONS=detect_leaks=0 ./green textCount

RED deadline: exit 1; reference binding to misaligned address for type const unsigned long, requires 8 byte alignment.
RED textCount: exit 1; reference binding to misaligned address for type const unsigned int, requires 4 byte alignment.
GREEN deadline: exit 0; deadline=1050.
GREEN textCount: exit 0; count=12.

Bu deney yalnız iki packed-field ifadesini yeniden üretir; E5'in 11 testi, kapalı eşitlik, ölçüm satırı testi, etkilenen CPU grupları ve Windows hedefli derleme yerine geçmez. Sızıntı denetimi kapalıdır. Yerel Git clone: Could not resolve host: github.com. Ürün dalı değiştirilmedi. WIP kabul edilmiş series'e eklenmedi. Windows/GPU/oyun testi yok.
