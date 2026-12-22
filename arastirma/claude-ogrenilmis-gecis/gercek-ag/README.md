# Ağı GPU olmadan çalıştırmak

Mochi'nin RDNA2 shader'ları 32'lik alt grup ister. Mesa lavapipe 32 bildirir ama hesap gövdesini 16 şeritle kurar. [surucu_yama.py](surucu_yama.py) sürücünün **özel bir kopyasını** 32 şeride açar, sistem sürücüsüne dokunmaz.

1. Sürücü: Ubuntu 24.04, Mesa `26.0.8-1ubuntu0.3`, LLVM 20.1, x86-64. Betik SHA-256 denetler, başka sürümde durur.
2. `python3 surucu_yama.py /usr/lib/x86_64-linux-gnu/libvulkan_lvp.so libvulkan_lvp32.so`
3. Sürücünün ICD json dosyasını kopyalayın, `library_path` yeni dosyayı göstersin.
4. Ortam: `VK_DRIVER_FILES=<yeni json>`, `LP_NATIVE_VECTOR_WIDTH=1024`, `GALLIVM_PERF=no_aos_sampling`, `NR_RDX_DIRECT_READBACK=1`.
5. Aygıt açılırken `VK_KHR_workgroup_memory_explicit_layout` ve bütün Vulkan 1.1–1.3 özellikleri etkinleştirilir.

Ağırlıklar (`dlssnr.bin`) bu depoda yok. Hız ölçümü için kullanılmaz, süreler GPU ile ilgisizdir. İki çekirdekte 320×320 bir ağ çağrısı yaklaşık 4 saniye sürer. Doğruluk: saklanmış bir RX 9070 XT karesine 47,67 dB.
