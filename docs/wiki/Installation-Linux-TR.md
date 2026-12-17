# Linux Kurulumu

> English: [[Installation-Linux]]

Linux sürümleri **x86_64** hedefler ve yalnızca AppImage olarak yayımlanır.
ARM64 derlemesi yoktur. Uygulama bir wxPython (wxWidgets) masaüstü programıdır;
Qt (PySide6) platform kitaplıkları gerekmez.

## Çıktı dosya adları

2.0.1 sürümü için sürüm araçları şunları üretir:

- `hpc-client-gui-2.0.1-x86_64.AppImage`

Her dosya, eşleşen bir `.sha256` dosyasıyla birlikte yayımlanır.

## İndirmeyi doğrulayın

```bash
sha256sum -c hpc-client-gui-2.0.1-x86_64.AppImage.sha256
```

Sağlama toplamı doğrulanmayan bir dosyayı kurmayın.

## AppImage

```bash
chmod +x hpc-client-gui-2.0.1-x86_64.AppImage
./hpc-client-gui-2.0.1-x86_64.AppImage
```

AppImage kurulum gerektirmeden çalışır. Yürüyüşte dosya
`~/Applications/hpc-client-gui-2.0.1-x86_64.AppImage` konumundaydı ve `.sha256`
dosyası yanındaydı. Ubuntu 24.04'te çalıştırmadan önce
FUSE 2 çalışma zamanını `dpkg-query -W libfuse2t64` ile denetleyin. Eksikse
`sudo apt install libfuse2t64` ile kurun. Başlatmadan önce AppImage'ı
çalıştırılabilir yapın. GNOME oturum anahtarlığını açmanızı isterse **İptal**
diyebilirsiniz; bu, anahtarlığı bu oturumda kilitli bırakır ve parola girmez ya da
değiştirmez. Anahtar dosyasıyla bağlantı yine kurulabilir.

Önceki `.deb` ve Flatpak kurulumları artık uygulama tarafından
güncellenmez. AppImage'ı indirip elle geçiş yapın ve eski paketi dağıtımınızın
paket yöneticisiyle kaldırın. Yazılabilir bir AppImage doğrulanmış güncellemeyi
uygulama içinden kurabilir; bulunduğu dizin yazılamıyorsa yeni AppImage'ı elle
indirin. Uygulama verileri `~/.truba_slurm_gui` dizininde kalır.

## Linux'ta X11 yönlendirme

Linux'ta X11 yönlendirmesi **sistem OpenSSH istemcisini** (`ssh -X/-Y`)
kullanır. Windows'un plink/VcXsrv yolunu kullanmaz ve hiçbir yardımcı
indirilmez. Uzak grafiksel uygulamaları başlatmadan önce istemcinin kurulu
olduğundan ve oturumunuzda `DISPLAY` değişkeninin ayarlı olduğundan emin olun.
Ayrıntılar: [[X11 Yönlendirme|X11-Forwarding-TR]].

## Uygulama verileri

Yapılandırma, döngüsel günlük ve kaydedilen ana bilgisayar anahtarları
`~/.truba_slurm_gui` dizininde bulunur. Dizin adı eskiden kalmadır ve mevcut
kurulumlarla uyumluluk için korunmaktadır.

## Sonraki adımlar

[[Hızlı Başlangıç|Quick-Start-TR]] · [[Kaynaktan kurulum|Installation-From-Source-TR]] · [[Yükseltme ve kaldırma|Upgrading-and-Uninstalling-TR]]

## Ekran görüntüleriyle adımlar

### Windows

1. Sürümden Windows paketi indirildi
   ![Sürümden Windows paketi indirildi](assets/windows/04-download-windows.png)

2. PowerShell SHA-256 denetimi sürüm dosyasıyla eşleşiyor
   ![PowerShell SHA-256 denetimi sürüm dosyasıyla eşleşiyor](assets/windows/06-checksum-evidence.png)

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
