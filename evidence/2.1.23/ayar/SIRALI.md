# Ardışık kayıt kontrolü

[save223.py](../../../tests/lab222/save223.py) ile [GCC 14.2](save-gcc.txt) ve [Clang 19.1.7](save-clang.txt) aynı 540 durumu çalıştırdı. İki derleyicide de 1.620 pasif veya geçici ayar kaydı, 2.160 etkin yöntem değişimi ve 540 ortak güce dönüş geçti. Tüm açılışlarda özgün SimpleIni ile ayrı diske yazıldı. Kaynak, `220dcbfa9a6f9dc2db7a733a99154d78ba81c18c` içindeki ayar kodudur. Çıkış kodu 0 için üç güç alanı, çalışma zamanı yöntemi ve güç değeri tam eşleşmelidir.

Sabit dizi C, tr-TR, en-US, hızlı geçiş açık ve kapalı, iki yöntem, beş ortak değer ve her bağımsız alanda eksik, açık veya otomatik değerleri birleştirir. Her iki derleme Linux x64 üzerinde C++23 ve NDEBUG kullandı. Clang, Microsoft dil uzantılarıyla çalıştı. İlk derlemede Clang’ın C++20 sonrası kullanım dışı bıraktığı gecikmeli şablon çözümleme bayrağı ve önceden var olan `std::isfinite` ifadeleri için derleyici tanıları görüldü. Son Clang derlemesinde gecikmeli çözümleme kaldırıldı ve sonlu olmayan sayılar korundu. GCC’de tam `-ffast-math` açık kaldı. Her iki derleyicide uyarılar hata sayıldı.

`OptiScaler.vcxproj` ana yapılandırmaları `stdcpplatest` kullanır. `Config.h` yeni başlığı doğrudan içerir. Daha önce aynı kaynakta kullanılmış `from_chars` ve `to_chars` için ek çalışma zamanı bağımlılığı yoktur. Kaynak incelemesinde Windows makro çakışması saptanmadı. Windows/MSVC sonucu bu yerel sınamadan çıkarılamaz.

```sh
CXX=g++ python3 -IB tests/lab222/save223.py
CXX=clang++ python3 -IB tests/lab222/save223.py
```
