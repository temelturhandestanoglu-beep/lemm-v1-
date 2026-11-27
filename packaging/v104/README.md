# Lemmylevni 1.04 teslim profili

`build-product.sh` temiz kaynak üzerinde çekirdek, Mochizuki NR, x64 yardımcı host, x86 DXGI/D3D9/OpenGL vekilleri ve Daniel taşıyıcı DLL'ini üretir. Güncel CPU iş akışı aynı kaynaktan çalışır. Yazılımsal Vulkan kullanılan Linux makinesinde kurulu ICD'nin JSON dosyasını **LEMMYLEVNI_VULKAN_ICD** ile belirtin.

```sh
bash packaging/v104/build-product.sh /pinned/support /new/build
bash packaging/v104/package-product.sh /new/build /new/package \
  /inputs/Lemmylevni-2.3.1-final.zip /inputs/Lemmylevni-2.3.1-final \
  /inputs/Lemmylevni-1.04-NR-Dahil /inputs/Lemmylevni-1.04-NR-Dahil/Ekler/NeuralHub-NR \
  /tools/pwsh /fixtures/neuralhub_host.dll
python3 -B -m unittest discover -s packaging/v104 -p 'test_*.py' -v
```

Paketleme, doğrulanmış 2.3.1 montaj tabanını ve teslim edilmiş `1.04 rc1` yükseltme girdisini kullanır. Önceki paket, `fab212075782a749a39608a410ffc29a0f935253` kaynak revizyonu ile tam dosya envanteri, manifest ve kritik dosya mühürlerine sabittir. Ürün sürümü her iki tarafta `1.04` olsa da yükseltme ve geri alma, farklı kaynak revizyonları ve paket mühürleriyle `same-version` yaşam döngüsünde doğrulanır.

Kurucu matrisi bir işçiyle çalışır. x64 ve x86 yaşam döngüleri ardışık yürütülür. Kurulum, yükseltme, geri alma, yeniden uygulama, kaldırma ve kullanıcı/model dosyası koruması doğrulanmadan son ZIP oluşturulmaz. Açık F5 seçimi, `1.04 rc1` kullanıcısının mevcut INI'sine yükseltmeden önce yazılıp her aşamada byte düzeyinde kontrol edilir.

Tanılama araçları paketin **tanilama/** klasöründe bulunur. Kaynak envanteri, derlenmiş dosyalar ve kurucu kimliği son teslim makbuzuna bağlanır. Çapraz derleme ve PowerShell kurulum testlerinin sonuçları, fiziksel oyun/GPU ölçümünden ayrı raporlanır.

Bu profil `1.04 rc2` adayını üretir; aynı ürün sürümünü taşıyan eski `rc1` başlığı güncel derleme girdisi olarak reddedilir. Raporun gerçek Windows/RX 9070 XT kabul kapıları ölçülmeden `final` kanalı veya stabilite başarısı yayımlanmaz. `RAPOR-KAPSAMI.md` uygulanmış değişikliklerle açık teknik sınırları ayrı listeler.
