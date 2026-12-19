# Windows Kurulumu

> English: [[Installation-Windows]]

Windows için önerilen kurulum **taşınabilir ZIP** paketidir. Python gerekmez.
Sürüm Windows x64 içindir ve wxPython masaüstü uygulamasını içerir.

## Kurulum

1. [Sürümler sayfasını](https://github.com/mskomek/hpc-client-gui/releases)
   açın ve 2.0.1 sürümü için Windows ZIP dosyasını indirin.
2. ZIP dosyasına sağ tıklayıp **Extract All** seçin. Örneğin
   `C:\Users\<siz>\Apps\HPC Client GUI` gibi yazma izniniz olan bir klasörü
   hedef seçin. Bu klasör yolunda boşluk vardır.
3. Ayıklanan klasördeki `hpc-client-gui.exe` dosyasını çalıştırın.

Uygulamayı doğrudan ZIP görüntüleyicisinin içinden çalıştırmak güvenilir
biçimde işlemez — önce ayıklayın.

## İlk çalıştırma

Windows SmartScreen indirdiğiniz uygulamayı bilinmeyen yayımcı olarak
gösterebilir. Önce ZIP dosyasının resmî sürümden geldiğini ve SHA-256 değerinin
eşleştiğini doğrulayın; ardından indirmeye güveniyorsanız **Daha fazla bilgi →
Yine de çalıştır** seçeneğini kullanın. İlk açılışta küme sunucu adınız ve
kullanıcı adınızla profil oluşturup bağlanın. Bkz.
[[Bağlantı ve Profiller|Connecting-and-Profiles-TR]].

Uygulama verileri — yapılandırma, döngüsel günlük ve kaydedilen ana bilgisayar
anahtarları — `~/.truba_slurm_gui` dizinine, yani
`C:\Users\<siz>\.truba_slurm_gui` yoluna yazılır. Dizin adı eskiden kalmadır ve
mevcut kurulumlarla uyumluluk için korunmaktadır.

## İsteğe bağlı X11 yardımcıları

X11 yönlendirmesi yalnızca uzak **grafiksel** uygulamalar için gereklidir.
Terminal iş yükleri, dosya aktarımları veya Slurm iş yönetimi için gerekmez.

2.0.1 Windows ZIP'i VcXsrv'i veya `plink.exe` dosyasını **içermez**; yalnızca
bu bileşenlerin lisans metinlerini içerir. X11 yönlendirmesi gerekiyorsa ikisini
de ayrıca kurun:

- **VcXsrv:** [en son VcXsrv sürümünden](https://github.com/marchaesen/vcxsrv/releases/latest)
  normal `vcxsrv-64.<sürüm>.installer.exe` dosyasını indirin.
  `C:\Program Files\VcXsrv\` konumuna kurulur ve uygulama bu konumu
  otomatik bulur. Yönetici izniniz yoksa `...installer.noadmin.exe` kullanın;
  kurulum klasörünü kullanıcı `PATH` değişkenine ekleyin veya
  `%LOCALAPPDATA%\Programs\VcXsrv\` içine koyun.
- **PuTTY:** [resmî PuTTY indirme sayfasından](https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html)
  64 bit MSI'yi kurun; `plink.exe` dosyasını `C:\Program Files\PuTTY\`
  içine koyar ve `PATH` değişkenine ekler. Yönetici izni yoksa resmî
  `putty.zip` dosyasını açıp klasörünü kullanıcı `PATH` değişkenine ekleyin.

X11 bağlantısı gerektiğinde VcXsrv'i uygulama başlatır; XLaunch'ı başlatmayın.
Sunucu yalnızca loopback üzerinde erişim çereziyle çalışır. 2.0.1 sürümü,
uygulama klasörü yolu boşluk içerdiğinde tekrarlanan yeniden başlatma sorununu
da düzeltir. Ayrıntılar: [[X11 Yönlendirme|X11-Forwarding-TR]].

## Kurumsal ortamlar

Güvenlik duvarı ve virüsten koruma ilkeleri çalıştırılabilir dosyayı, yardımcı
indirmelerini veya giden SSH bağlantısını engelleyebilir. Yönetilen
ortamlarda uygulamanın bağlanabilmesi için BT biriminizin onayı gerekebilir.

## Komut satırı arayüzü

Taşınabilir paket, kaynaktan kurulumla aynı komut satırı arayüzünü sunar. Bkz.
[[CLI Kılavuzu|CLI-Guide-TR]].

## Sonraki adımlar

[[Hızlı Başlangıç|Quick-Start-TR]] · [[Yükseltme ve kaldırma|Upgrading-and-Uninstalling-TR]] · [[Sorun Giderme|Troubleshooting-TR]]

## Ekran görüntüleriyle adımlar

### Windows

1. GitHub sürüm sayfası ve açılmış Varlıklar listesi
   ![GitHub sürüm sayfası ve açılmış Varlıklar listesi](assets/windows/01-release-assets.png)

2. Sürümden Windows paketi indirildi
   ![Sürümden Windows paketi indirildi](assets/windows/04-download-windows.png)

3. ZIP bağlam menüsünde Tümünü Ayıkla seçeneği
   ![ZIP bağlam menüsünde Tümünü Ayıkla seçeneği](assets/windows/08-extract-context-menu.png)

4. Ayıklama hedefini seçin
   ![Ayıklama hedefini seçin](assets/windows/09-extract-dialog.png)

5. Boşluk içeren yolda ayıklanmış uygulama dosyaları
   ![Boşluk içeren yolda ayıklanmış uygulama dosyaları](assets/windows/10-extracted-folder.png)

6. İlk başlatmada Windows SmartScreen uyarısı gösteriliyor
   ![İlk başlatmada Windows SmartScreen uyarısı gösteriliyor](assets/windows/11-first-launch.png)

7. SmartScreen Daha fazla bilgi seçeneği Çalıştır düğmesini gösteriyor
   ![SmartScreen Daha fazla bilgi seçeneği Çalıştır düğmesini gösteriyor](assets/windows/12-smartscreen-more-info.png)

8. Karşılama iletişim kutusundan sonra ana pencere
   ![Karşılama iletişim kutusundan sonra ana pencere](assets/windows/14-main-window.png)

### Ubuntu (Linux)

1. Resmi GitHub en son sürüm sayfası
   ![Resmi GitHub en son sürüm sayfası](assets/linux/100-release-latest-page.png)

2. Ubuntu AppImage için genişletilmiş sürüm varlıkları
   ![Ubuntu AppImage için genişletilmiş sürüm varlıkları](assets/linux/101-release-assets-list.png)

3. Applications klasöründe AppImage ve sağlama toplamı bulunur
   ![Applications klasöründe AppImage ve sağlama toplamı bulunur](assets/linux/120-applications-folder.png)

4. AppImage Özellikleri Program olarak çalıştırılabilir seçeneğinin açık olduğunu gösterir
   ![AppImage Özellikleri Program olarak çalıştırılabilir seçeneğinin açık olduğunu gösterir](assets/linux/119-appimage-properties-executable.png)

5. chmod ve sağlama toplamı doğrulaması başarılı
   ![chmod ve sağlama toplamı doğrulaması başarılı](assets/linux/123-checksum-verify-cli.png)

6. Ubuntu FUSE paketi durumu
   ![Ubuntu FUSE paketi durumu](assets/linux/124-libfuse-package-status.png)
