# Lemmylevni 1.02 teslim profili

`build-product.sh` temiz kaynak üzerinde çekirdek, Mochizuki NR, x64 yardımcı host, x86 DXGI/D3D9/OpenGL vekilleri ve Daniel taşıyıcı DLL'ini üretir. Güncel CPU iş akışı aynı kaynaktan çalışır. Yazılımsal Vulkan kullanılan Linux makinesinde kurulu ICD'nin JSON dosyasını **LEMMYLEVNI_VULKAN_ICD** ile belirtin.

```sh
bash packaging/v102/build-product.sh /pinned/support /new/build
bash packaging/v102/package-product.sh /new/build /new/package \
  /inputs/Lemmylevni-2.3.1-final.zip /inputs/Lemmylevni-2.3.1-final \
  /inputs/Lemmylevni-1.0-NR-Dahil /inputs/Lemmylevni-1.0-NR-Dahil/Ekler/NeuralHub-NR \
  /tools/pwsh /fixtures/neuralhub_host.dll
python3 -B -m unittest discover -s packaging/v102 -p 'test_*.py' -v
```

Paketleme, doğrulanmış 2.3.1 montaj tabanını ve teslim edilmiş 1.0 yükseltme girdisini kullanır. Kurucu matrisi bir işçiyle çalışır. x64 ve x86 yaşam döngüleri ardışık yürütülür. Kurulum, yükseltme, geri alma, yeniden uygulama, kaldırma ve kullanıcı/model dosyası koruması doğrulanmadan son ZIP oluşturulmaz. Açık F5 seçimi, 1.0 kullanıcısının mevcut INI'sine yükseltmeden önce yazılıp her aşamada byte düzeyinde kontrol edilir.

Tanılama araçları paketin **tanilama/** klasöründe bulunur. Kaynak envanteri, derlenmiş dosyalar ve kurucu kimliği son teslim makbuzuna bağlanır. Çapraz derleme ve PowerShell kurulum testlerinin sonuçları, fiziksel oyun/GPU ölçümünden ayrı raporlanır.
