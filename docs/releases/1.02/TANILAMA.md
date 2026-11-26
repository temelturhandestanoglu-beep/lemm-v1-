# Oyun kaydı alma

D3D12 cihaz kaybı için DRED çıktısı alacaksanız DRED seçeneğini oyunu başlatmadan ve cihaz oluşturulmadan önce etkinleştirin. Yakalama betiği oyun yapılandırmasını değiştirmez ve DRED'i etkinleştirmez.

1. Windows'ta oyunu açın. Görev Yöneticisi'nin **Ayrıntılar** sekmesinden oyunun gerçek süreç kimliğini (PID) alın. x86 oyunla birlikte çalışan x64 yardımcı süreç ayrı bir PID kullanır. Hangi süreci ölçtüğünüzü kaydedin.
2. PresentMon 2.x veya 3.x konsol sürümünü ayrıca kurun ve yürütülebilir dosyasının yolunu belirleyin. Paket içindeki **tanilama** klasöründe PowerShell 7 (pwsh) açın. Kullanılan betiğin parametrelerini görüntüleyin.

    ```powershell
    Get-Help .\capture-stability102.ps1 -Detailed
    ```

3. Hedef PID'yi, PresentMon yolunu ve yeni bir çıktı klasörünü belirtin. Aşağıdaki örnekteki `1234` değerini ve yolları kendi sisteminize göre değiştirin. İlgili ürün günlüğü varsa `-LogPath` ile ekleyin.

    ```powershell
    .\capture-stability102.ps1 -PresentMonPath C:\Araclar\PresentMon.exe -GameProcessId 1234 -DurationSeconds 60 -OutputDirectory C:\Kayitlar\Oturum-1
    ```

    Her ölçümde oyun rotasını, çözünürlüğü, NR/FG sağlayıcısını, modeli, geçiş sayısını ve grafik ayarlarını aynı tutun. Çıktı klasöründeki ham verileri ve kimlik dosyalarını birlikte saklayın.
4. Analiz için Python 3 kullanın. Bir kayıt klasörünü incelemek için aşağıdaki komutu çalıştırın. Klasörün içindeki **analysis.json** ölçümün geçerlilik durumunu ve swapchain başına sonuçları taşır.

    ```powershell
    py -3 .\analyze-stability102.py --capture C:\Kayitlar\Oturum-1
    ```

Donanım, oyun veya kullanım senaryosu değişirse iki kayıt doğrudan FPS/frametime karşılaştırması vermez. Hazır host, API çağrısı, sağlayıcının kabul ettiği kare ve monitöre gösterilmiş kare için ayrı kanıt gerekir.
