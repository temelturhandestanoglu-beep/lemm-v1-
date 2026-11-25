# 1.0 tek kurulum paketi

26 Kasım 2026 kullanıcı kararıyla yeni sürüm çizgisi `1.0` olarak başlar.
Son teslim tabanı ve yükseltme/geri alma girdisi `2.3.8.2` kalır.
Önceki `v2383` aday profili ve tarihsel sürüm sözleşmeleri değişmez.

Bu profil 2.3.1 montaj tabanını ve mühürlü 2.3.8.2 yükseltme girdisini
kullanır. Kaynak, binary ve kurucu kimlikleri birlikte doğrulanır.

```sh
bash packaging/v100/build-product.sh /pinned/support /new/build
bash packaging/v100/package-product.sh /new/build /new/package \
  /inputs/Lemmylevni-2.3.1-final.zip /inputs/Lemmylevni-2.3.1-final \
  /inputs/Lemmylevni-2.3.8.2-NR-Dahil \
  /inputs/Lemmylevni-2.3.8.2-NR-Dahil/Ekler/NeuralHub-NR \
  /tools/pwsh /fixtures/neuralhub_host.dll
python3 -B -m unittest discover -s packaging/v100 -p 'test_*.py' -v
```

`build-product.sh` temiz kaynakta yedi Windows hedefli native bileşeni
derler ve güncel CPU iş akışını çalıştırır. `package-product.sh`, yeni
makbuzları doğrular; tam kurucu matrisi ve x64/x86 yaşam döngüsü
tamamlanmadan son ZIP'i üretmez. Bu işlemler fiziksel GPU/oyun testi değildir.

Dokuz NR export'u, önceki profilde olduğu gibi bu profilin ayrı builder
örneğinde sabittir. Eski profillerin ABI ve kaynak kapıları değiştirilmez.
