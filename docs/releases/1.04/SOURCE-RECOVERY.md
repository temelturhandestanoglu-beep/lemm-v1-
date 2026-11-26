# 1.04 kaynak ve yeniden üretim

SOURCE_REVISION.txt bu paketin üretim commit'ini, evidence/1.04/source-manifest.json izlenen kaynakların SHA-256 envanterini verir. Taban teslim edilmiş 1.03 rc1 commit'i 82267b8a0402b99c930b62a4b70336cfeccb5040 ve kanonik envanter e87797f4686d0fbf6e14250a4d5fc5513bd6fef7aaf45bf3d6ece7303470fdfa'dır.

packaging/v104/build-product.sh aynı temiz kaynakta yedi üretim rolü ve bütün CPU iş akışını çalıştırır. packaging/v104/package-product.sh doğrulanmış 2.3.1 montaj tabanı ve gerçek 1.03 yükseltme girdisiyle tam NR paketini üretir. Önceki 1.03 ZIP SHA-256: f9c607f2e757451d92c5ea6fbab2a7d97617f838e9608b6c98de5f43b5a31090.

Kaynak checkpoint'i ve delta kurtarma bilgisi proje GitHub deposunda sürüme ayrı kaydedilir. Derleme ve kurulum çıktısı kaynak kimliğiyle eşleşmeden teslim mührü üretilmez. Doğrulama arşivi çalıştırılmış komutları, logları ve hash'leri içerir; Linux çapraz derleme Windows/GPU'da çalıştırma olarak sayılmaz.
