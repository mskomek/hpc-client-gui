# Yükseltme ve Kaldırma

> English: [[Upgrading-and-Uninstalling]]

Kullanıcı verileri uygulamadan ayrı saklanır. Bir şeyi kaldırmadan önce
[[Dosyaların Saklandığı Yerler|Where-Files-Are-Stored-TR]] sayfasına bakın.

## Güncelleme

**Windows onedir ZIP:** uygulama, doğrulanmış güncellemeyi uygulama içinden
denetleyip kurabilir. Güncelleme penceresi sürüm değişikliğini ve dosya sayılı
ilerlemeyi gösterir, ardından uygulamayı yeniden başlatır. Kurulum başarısız
olursa hatayı bildirip önceki sürümü geri yükler. 2.0.1 sürümü, uygulama klasörü yolunda boşluk olduğunda güncelleme yeniden başlatma sorununu düzeltmişti; güncel sürüm 2.0.2'dir. Elle geri dönüş için yeni ZIP'i
indirip yeni klasöre çıkararak içindeki EXE'yi başlatın. Yeni sürüm açılana kadar
eski klasörü tutun.

**Linux AppImage:** uygulama, AppImage'ın bulunduğu dizine yazma izni varsa
doğrulanmış güncellemeyi uygulama içinden kurabilir. Güncelleyici dosyayı
değiştirip başlatır; başlangıç başarısızsa önceki dosyayı geri koyar. Bu mümkün
değilse yeni AppImage'ı indirip doğrulayın, çalıştırılabilir yapın ve elle
değiştirin veya eski dosyanın yanına kaydedin.

**macOS DMG:** İmza durumu için güncel sürümün güvenlik metadata'sını kontrol edin. Elle kurulum gerekiyorsa işlemci mimarinize uygun DMG'yi indirip doğrulayın, Applications içindeki uygulamanın yerine koyun ve Gatekeeper adımlarını izleyin. Otomatik macOS kurulum yolu yalnızca imza ve Gatekeeper denetimlerinden geçen imzalı bir güncellemede kullanılabilir.

**Kaynak veya pip ortamı:** checkout'ı güncelleyin, aynı sanal ortamı etkinleştirin
ve `pip install -e .` komutuyla yeniden kurun. Geliştirme bağımlılıkları da
gerekiyorsa `pip install -e .[test]` kullanın.

## Sürüm düşürme

Eski platform paketini veya kaynak sürümünü kurun. Yapılandırma sürümler arasında
ortaktır; eski sürüm kullanamıyorsa uygulamadan çıkın, veri klasöründeki
`config.json` dosyasını yedekleyip başka yere taşıyın. Profilleri yeniden
oluşturmanız gerekebilir.

## Kaldırma

1. Uygulamadan çıkın.
2. Windows'ta ayıklanmış uygulama klasörünü, örneğin
   `C:\Users\<siz>\Apps\HPC Client GUI` konumunu kaldırın. Linux'ta seçili
   sürüm numaralı AppImage'ı (örneğin `~/Applications/` altındaki dosyayı)
   Çöp Kutusu'na taşıyın. macOS'ta uygulama paketini; kaynak kurulumda sanal
   ortamı ve checkout'ı kaldırın.
3. Tüm yerel verileri kaldırmak için [[Dosyaların Saklandığı Yerler|Where-Files-Are-Stored-TR]]
   sayfasında işletim sisteminize uyan veri ve log klasörlerini silin. Bu işlem
   profilleri, güvenilen ana makine anahtarlarını, eklentileri, önbellekleri,
   geçmişi ve logları da kaldırır.

Ubuntu ekran görüntüsü yalnızca ayrı 2.0.0 test kopyasının Çöp Kutusu'na
taşındığını gösterir; yürüyüş önceki 2.0.1 AppImage sürümünü belgeliyor. Kullanıcı
verilerini silmeden önce saklamak istediğiniz profil veya dosyaları kopyalayın.

Aşağıdaki ekran görüntüleri v2.0.1'e yükseltme sürecini belgeleyen eski bir incelemedir; sürüm etiketleri o tarihteki güncel sürümü gösterir. Güncel sürüm v2.0.2'dir.

## Ekran görüntüleriyle adımlar

### Windows

1. Ayrı v2.0.0 kopyası başlatıldığında güncelleme teklifi görünüyor
   ![Ayrı v2.0.0 kopyası başlatıldığında güncelleme teklifi görünüyor](assets/windows/110-v200-start.png)

2. Güncelleyici v2.0.1 indirmeye başlıyor
   ![Güncelleyici v2.0.1 indirmeye başlıyor](assets/windows/111-v200-update-progress.png)

3. Güncelleme paketi indirildi ve doğrulandı
   ![Güncelleme paketi indirildi ve doğrulandı](assets/windows/112-v200-update-progress.png)

4. Güncellemeden sonra test kopyası Karşılama ekranıyla yeniden başlıyor
   ![Güncellemeden sonra test kopyası Karşılama ekranıyla yeniden başlıyor](assets/windows/114-v200-restart-state.png)

5. Hakkında ekranı 2.0.1 sürümünü doğruluyor
   ![Hakkında ekranı 2.0.1 sürümünü doğruluyor](assets/windows/116-post-update-about.png)

6. Güncelleme denetimi o tarihte en güncel sürümün v2.0.1 olduğunu bildiriyor
   ![Güncelleme denetimi en güncel sürümün v2.0.1 olduğunu bildiriyor](assets/windows/118-current-updates.png)

7. Boşluk içeren yolda ayıklanmış uygulama dosyaları
   ![Boşluk içeren yolda ayıklanmış uygulama dosyaları](assets/windows/10-extracted-folder.png)

### Ubuntu (Linux)

1. Güncelleyici o tarihte 2.0.1 sürümünün güncel olduğunu doğrular
   ![Güncelleyici 2.0.1 sürümünün güncel olduğunu doğrular](assets/linux/103-update-check-current.png)

2. v2.0.0, v2.0.1 güncellemesini sunar
   ![v2.0.0, v2.0.1 güncellemesini sunar](assets/linux/104-update-offer-2-0-0.png)

3. Güncelleme paketi indirme ilerlemesi
   ![Güncelleme paketi indirme ilerlemesi](assets/linux/105-update-progress.png)

4. Güncelleme paketi indirildi ve doğrulandı
   ![Güncelleme paketi indirildi ve doğrulandı](assets/linux/106-update-ready-verified.png)

5. Hakkında penceresi yeniden başlayan uygulamanın 2.0.1 olduğunu doğrular
   ![Hakkında penceresi yeniden başlayan uygulamanın 2.0.1 olduğunu doğrular](assets/linux/107-update-about-new-version.png)

6. Applications klasöründe AppImage ve sağlama toplamı bulunur
   ![Applications klasöründe AppImage ve sağlama toplamı bulunur](assets/linux/120-applications-folder.png)

7. Silinmek üzere ayrı test kopyası klasörü seçildi
   ![Silinmek üzere ayrı test kopyası klasörü seçildi](assets/linux/121-test-copy-uninstall-target.png)

8. Test kopyası klasörü Çöp Kutusu'na taşındı
   ![Test kopyası klasörü Çöp Kutusu'na taşındı](assets/linux/122-uninstall-test-copy-removed.png)

## Ayrıca bakın

[[Windows Kurulumu|Installation-Windows-TR]] · [[Linux Kurulumu|Installation-Linux-TR]] · [[macOS Kurulumu|Installation-macOS-TR]]
