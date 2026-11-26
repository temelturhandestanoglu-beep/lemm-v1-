# Kaynak ve yeniden üretim

Paketin SOURCE_REVISION.txt dosyası üretim commit'ini, evidence/1.03/source-manifest.json bütün izlenen kaynakların SHA-256 envanterini verir. Tam 1.02 tabanı 11e61de0e013d894f4ff7e43965a00a2bd48b2df ve kanonik envanter 35dd9f65d154e47480050dd92c48568d319269ecf173615b107a63b39a2c1231 üzerinden yeniden kuruldu; eski 0.7 aktarımı yeni kaynak yerine kullanılmadı.

packaging/v103/build-product.sh temiz kaynakta bütün üretim rollerini ve CPU workflow'unu çalıştırır. package-product.sh pinned 2.3.1 montaj tabanı ve gerçekten teslim edilmiş 1.02 yükseltme girdisiyle tam NR paketini üretir. Model/paket girdileri pinned hash'lerle denetlenir. Tam build ve ZIP, byte envanteri ve kurucu işlemleri tamamlandıktan sonra mühürlenir.

Kurtarma kaydı kaynak farkını, commit geçmişini ve doğrulama manifestlerini içerir. Üretim ZIP'i parser-only test PE'lerinden veya kaynak-only taslaktan oluşmaz. Fiziksel oyun kabulü kaynak derlemesinden ayrı bir gate'tir.
