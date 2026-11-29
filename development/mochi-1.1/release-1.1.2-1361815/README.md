# Lemmylevni 1.1.2 kaynak kurtarma kaydı

Kaynak commit’i `13618158c033429e921c77a0c854d4480dc97499`, kaynak ağacı `cf584044f5ad3ef16dec8ff52d8df3239967a99b`. Bu kayıt kurucu profillerini, paketleme kodunu ve test kaynaklarını içerir. Çalıştırılmış son paket testleri ayrı teslim edilir.

Önce `work/daniel-installer-fix-377a3c0` dalındaki `development/mochi-1.1/daniel-installer-fix/` kaydıyla `377a3c08527be9a83a327aab25e37ff74adbcfd9` kaynak commit’ini geri yükleyin. Bu dizindeki dosyaları aynı dizine indirin. Orada `sha256sum -c SHA256SUMS` çalıştırın. Ardından kaynak deposunda aşağıdaki komutları kullanın.

```sh
git bundle verify /tam/yol/source-1.1.2.bundle
git fetch /tam/yol/source-1.1.2.bundle HEAD
git switch --detach FETCH_HEAD
git rev-parse HEAD HEAD^{tree}
```

Son iki kimlik yukarıdaki commit ve ağaç ile eşleşmelidir. `source-changes.patch` aynı tabandan yapılan tam indeksli ikili farktır. Paketin içinde ayrıca daha eski HF7 tabanından başlayan kurtarma zinciri bulunur.
