# Hızlı Başlangıç

> English: [[Quick-Start]]

Bu rehber 2.0.2 indirmesinden Slurm işini göndermeye kadar ilerler. Slurm
kümesinde hesabınızın, ana makine adının, kullanıcı adının ve sitenizin istediği
kimlik doğrulama yönteminin hazır olması gerekir.

## 1. İndirin ve başlatın

- Windows: `hpc-client-gui_windows_onedir.zip` dosyasını indirin, arşivin
  tamamını yazma izniniz olan bir klasöre çıkarın ve içindeki
  `hpc-client-gui.exe` dosyasını çalıştırın.
- Linux x86_64: `hpc-client-gui-2.0.2-x86_64.AppImage` dosyasını indirin,
  `.sha256` yan dosyasıyla doğrulayın, çalıştırılabilir yapıp başlatın.
- macOS: Apple Silicon için `arm64`, Intel için `x86_64` DMG'yi indirin, yan
  dosyasıyla doğrulayın, uygulamayı Applications klasörüne kopyalayıp açın.
  DMG'ler imzasız ve notarize edilmemiştir; Gatekeeper için macOS kurulum
  rehberine bakın.

İndirmeleri [[İndirme ve Doğrulama|Downloads-and-Verification-TR]] sayfasına
göre doğrulayın.

## 2. Profil oluşturup bağlanın

Küme ana makine adı, SSH portu ve hesap adını içeren bir bağlantı profili
oluşturun. Sitenizin istediği özel anahtarı veya parolayı seçin. İlk bağlantıda
ana makine anahtarının parmak izini inceleyin; yalnızca küme yöneticinizden
aldığınız bilgiyle eşleşiyorsa güvenin. Bkz.
[[Bağlantı ve Profiller|Connecting-and-Profiles-TR]].

## 3. Betik ve girdileri yükleyin

**Files** sekmesinde kümenizin izin verdiği dizine gidip iş betiğini ve girdi
verilerini yükleyin. Auto aktarım modu tanınan UTF-8 metin dosyalarının satır
sonlarını yerel ve uzak sisteme göre dönüştürür. Baytların ve checksum'ların
aynı kalması gerekiyorsa Binary seçin. Bkz.
[[Dosya Aktarımları|File-Transfers-TR]].

## 4. Toplu iş betiği hazırlayın

Yerelde veya uzakta `job.sh` oluşturun. Kaynak isteklerini sitenizin kurallarına
göre düzenleyin; bu genel örnek, küme kaynaklarının tahsis edileceğini garanti
etmez:

```bash
#!/bin/bash
#SBATCH --job-name=first
#SBATCH --time=00:10:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
echo "hello from $(hostname)"
```

Gerekirse dosyayı yükleyin; ardından Jobs görünümünden veya terminalde
`sbatch job.sh` ile gönderin. Bkz. [[Slurm İşleri|Slurm-Jobs-TR]] ve
[[İş Betiği Şablonları|Job-Script-Templates-TR]].

## 5. İşi izleyin

Kuyruğu yenileyin ve stdout ile stderr'i izlemek için işin çıktı görünümünü açın.
İşin ne zaman başlayacağını ve çıktı konumunu küme belirler. Bkz.
[[İş Çıktıları|Job-Outputs-TR]].

## Uzak grafik pencereleri gerekiyor mu?

Windows 2.0.2'de profilin **X11 yönlendirme (grafik arayüzlü uygulamalar için)** seçeneğini işaretleyin, bağlanın ve `xclock &` çalıştırın; ayrıca kurulum gerekmez. Güvenlik Duvarı “VcXsrv windows xserver” için sorarsa iptal edebilir veya yalnızca özel ağlara izin verebilirsiniz. Linux yerel X oturumu ve `xauth`, macOS ise XQuartz gerektirir. Bkz. [[X11 Yönlendirme|X11-Forwarding-TR]].

## Bir şey çalışmazsa

Uygulama hatasını ve logunu inceleyip [[Sorun Giderme|Troubleshooting-TR]]
adımlarını izleyin. Tanılama ve log konumları için [[Loglar ve Tanılama|Logs-and-Diagnostics-TR]] sayfasına bakın.

## Ekran görüntüleriyle adımlar

### Windows

1. GitHub sürüm sayfası ve açılmış Varlıklar listesi
   ![GitHub sürüm sayfası ve açılmış Varlıklar listesi](assets/windows/01-release-assets.png)

2. Sürümden Windows paketi indirildi
   ![Sürümden Windows paketi indirildi](assets/windows/04-download-windows.png)

3. PowerShell SHA-256 denetimi sürüm dosyasıyla eşleşiyor
   ![PowerShell SHA-256 denetimi sürüm dosyasıyla eşleşiyor](assets/windows/06-checksum-evidence.png)

4. İngilizce hızlı başlangıç penceresi ve ana pencere
   ![İngilizce hızlı başlangıç penceresi ve ana pencere](assets/windows/13-first-run.png)

5. Yeni profil formu zorunlu ana bilgisayar ve isteğe bağlı alanları gösteriyor
   ![Yeni profil formu zorunlu ana bilgisayar ve isteğe bağlı alanları gösteriyor](assets/windows/15-profile-dialog.png)

6. Türkçe bağlantı profili düzenleyicisi
   ![Türkçe bağlantı profili düzenleyicisi](assets/windows/100-profile-tr.png)

7. Bağlı terminal laboratuvar sunucusunu gösteriyor
   ![Bağlı terminal laboratuvar sunucusunu gösteriyor](assets/windows/19-connect-result.png)

8. Yükleme planı proje dizinini hedefliyor
   ![Yükleme planı proje dizinini hedefliyor](assets/windows/28-upload-file-completed.png)

9. Uzak dosya menüsünde sbatch ile gönder seçeneği var
   ![Uzak dosya menüsünde sbatch ile gönder seçeneği var](assets/windows/35-submit-menu.png)

10. 19 numaralı iş TAMAMLANDI durumuna ulaşıyor
   ![19 numaralı iş TAMAMLANDI durumuna ulaşıyor](assets/windows/38-jobs-completed.png)

11. Çıktı görüntüleyici tamamlanan iş çıktısını gösteriyor
   ![Çıktı görüntüleyici tamamlanan iş çıktısını gösteriyor](assets/windows/40-job-output.png)

### Ubuntu (Linux)

1. Resmi GitHub en son sürüm sayfası
   ![Resmi GitHub en son sürüm sayfası](assets/linux/100-release-latest-page.png)

2. Ubuntu AppImage için genişletilmiş sürüm varlıkları
   ![Ubuntu AppImage için genişletilmiş sürüm varlıkları](assets/linux/101-release-assets-list.png)

3. chmod ve sağlama toplamı doğrulaması başarılı
   ![chmod ve sağlama toplamı doğrulaması başarılı](assets/linux/123-checksum-verify-cli.png)

4. AppImage Özellikleri Program olarak çalıştırılabilir seçeneğinin açık olduğunu gösterir
   ![AppImage Özellikleri Program olarak çalıştırılabilir seçeneğinin açık olduğunu gösterir](assets/linux/119-appimage-properties-executable.png)

5. İlk çalıştırma hızlı başlangıç ekranı
   ![İlk çalıştırma hızlı başlangıç ekranı](assets/linux/01-first-run-welcome.png)

6. Bağlantı profili formu ve varsayılan bağlantı noktası
   ![Bağlantı profili formu ve varsayılan bağlantı noktası](assets/linux/03-add-connection-dialog.png)

7. Türkçe bağlantı profili iletişim kutusu
   ![Türkçe bağlantı profili iletişim kutusu](assets/linux/109-connection-profile-dialog-tr.png)

8. Bağlandı durumu ve uzak terminal
   ![Bağlandı durumu ve uzak terminal](assets/linux/12-connect-status.png)

9. Yerel yükleme dosyası ve klasörü hazır
   ![Yerel yükleme dosyası ve klasörü hazır](assets/linux/47-transfer-local-files.png)

10. Toplu iş gönderim onayı
   ![Toplu iş gönderim onayı](assets/linux/17-submit-job-dialog.png)

11. İşler listesinde tamamlanmış iş
   ![İşler listesinde tamamlanmış iş](assets/linux/19-jobs-list-results.png)

12. Çıktılar görünümünde bitmiş iş çıktısı
   ![Çıktılar görünümünde bitmiş iş çıktısı](assets/linux/21-output-view.png)
