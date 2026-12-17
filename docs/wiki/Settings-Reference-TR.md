# Ayarlar Referansı

> English: [[Settings-Reference]]

Bu sayfada güncel wx Ayarlar ve profil denetimleri listelenir. Varsayılanlar v2
ayar modelinin ilk değerleridir; profil değerleri seçilen bağlantı profiliyle
kaydedilir. Ekran görüntülerinde sanal makinelerin mevcut değerleri görünür:
Jobs & Outputs yenileme aralığı Windows'ta 16, Ubuntu'da 18 saniyeydi; kaynak
koddaki varsayılan 15 saniyedir.

## Aktarımlar ve Dosyalar

| Denetim | Varsayılan | Etkisi |
|---|---:|---|
| Varsayılan aktarım türü | Auto | GUI dosya aktarımları için Auto, Binary veya ASCII seçer. |
| Uzak dizin listeleme önbelleği | Açık | Ziyaret edilen klasör listelerini bellekte tutar; Temizle önbelleği boşaltır. |
| Aktarımları SHA-256 ile doğrula | Kapalı | Açıkken tamamlanan aktarımları doğrular. |
| Yükleme planı onayı göster | Açık | Aktarımdan önce yükleme planını gösterir. |
| Aktarım paralelliği (profil) | 1 | Paralel aktarım kanalı sayısı; profil denetimi 1–16 aralığındadır. |
| Dosya ilişkilendirmeleri | Yok | Uzantıyı açmak için yüklü yerel program seçin; değiştirilebilir veya temizlenebilir. |
| Akıllı Aç tercihleri | Uzantı başına kayıtlı seçim yok | Bir uzantıyı sistem uygulamasında mı düzenleyicide mi açacağınızı hatırlar; **Reset Smart Open** tercihleri temizler. |
| Klavye kısayolları | Platform varsayılanları | Tek bir kısayolu değiştirebilir/sıfırlayabilir veya tümünü varsayılana döndürebilirsiniz. |
| Aktarım hızı testi boyutu | 8 MiB | Bağlı uzak aktarım testi için 8, 32 veya 100 MiB seçenekleri sunulur. |
| Varsayılan Home ve Scratch yolları (profil) | Seçili küme şablonundan | Uzak kısayollardır; Sıfırla küme varsayılanlarını geri yükler. |

## İşler ve çıktılar

| Denetim | Varsayılan | Etkisi |
|---|---:|---|
| Jobs ve Outputs yenileme aralığı | 15 saniye | Yenileme aralığı, 1–3600 saniye. |
| Canlı izleme uyarı aralığı | 60 saniye | Uyarı sıklığı; 0 uyarıyı kapatır. |
| Simge durumuna küçültülünce canlı izlemeyi duraklat | Açık | Küçültülmüşken çıktı izlemeyi duraklatır. |
| İzleme pencerelerini simge durumunda aç | Açık | Yeni izleme pencerelerini simge durumunda başlatır. |
| squeue'yu otomatik yenile | Açık | Kuyruktaki/çalışan işleri yeniler. |
| sacct'i otomatik yenile | Açık | Muhasebe verisini yeniler. |
| lssrv'yi otomatik yenile | Kapalı | Küme kaynak durumunu yeniler. |
| sbatch sonrası izleme | Outputs sekmesi | Seçenekler: hiçbiri, Outputs sekmesi, bölünmüş yeni sekmeler, birleşik pencere veya ayrı pencereler. |

## Bağlantı ve X11

| Denetim | Varsayılan | Etkisi |
|---|---:|---|
| SSH bağlantı denemesi | 5 | Genel yeniden deneme sayısı; 1–5 aralığı. |
| SSH zaman aşımı (profil) | 0 / taşıma varsayılanı | Profil denetimi 0–300 saniye; sıfır taşıma varsayılanını kullanır. |
| Keepalive aralığı (profil) | 30 saniye | Sıfır keepalive'i kapatır; üst sınır 3600 saniyedir. |
| X11 yönlendirmeyi etkinleştir (profil) | Kapalı | Bu bağlantı için X11'i etkinleştirir. |
| Güvenilir X11 (profil) | Kapalı | Güvenilir yönlendirmeyi seçer; yalnızca yazılım gerektiriyorsa açın. |
| When X11 is enabled, set up the built-in X server automatically | Açık | Windows’ta ayrıca kurulmuş VcXsrv algılanınca başlatır. Kılavuz yine de “Built in. Nothing to install.” yazabilir. |
| Çıkışta VcXsrv'yi kapat | Açık | Uygulamanın başlattığı X sunucusunu çıkışta kapatır. |
| Çıkışta X11/SSH süreçlerini kapat | Açık | Uygulamanın başlattığı yardımcı süreçleri kapatır. |
| Panoyu X11 ile paylaş | Kapalı | Uzak X programlarıyla pano paylaşımını açar; X sunucusu başladığında uygulanır. |
| Harici CLI'nin uzak komutlara erişmesine izin ver | Kapalı | Menü → Ayarlar → Bağlantı ve X11 bölümündedir. Kaydedilmiş profillerle uzak CLI işlemlerine izin verir; profillerde ayrıca izin gerekir. Güvenlik için öntanımlı olarak kapalıdır. |
| Varsayılan CLI profili | Yok | `--profile` verilmediğinde kullanılan profildir; Bağlantı ve X11 bölümündedir. |

## CLI ve grafikler

| Denetim | Varsayılan | Etkisi |
|---|---:|---|
| Bu bağlantının CLI üzerinden kullanılmasına izin ver (profil) | Kapalı | Bağlantı profilini düzenlerken açılır; kaydedilmiş profili CLI uzak işlemleri için seçmeye izin verir. |
| Terminal grafik modu | Auto | Auto, Compatibility ve Accelerated seçenekleri vardır; Sıfırla Auto'ya döner. |

## Uygula ve sıfırla

Ayarları kaydetmek için **Apply** kullanın. Profil denetimleri seçili bağlantıya
kaydedilir. Kısayol tercihleri ve yerel dosya ilişkilendirmeleri kendi
denetimlerinden yönetilir. Bkz. [[CLI Rehberi|CLI-Guide-TR]],
[[Dosya Aktarımları|File-Transfers-TR]] ve [[X11 Yönlendirme|X11-Forwarding-TR]].

## Ekran görüntüleriyle adımlar

### Windows

1. Türkçe ana menü Ayarlar ve güncelleme denetimini gösteriyor
   ![Türkçe ana menü Ayarlar ve güncelleme denetimini gösteriyor](assets/windows/102-settings-menu-tr.png)

2. Türkçe Ayarlar iletişim kutusu
   ![Türkçe Ayarlar iletişim kutusu](assets/windows/103-settings-tr.png)

3. Ayarlar CLI, grafik ve yol varsayılanlarını gösteriyor
   ![Ayarlar CLI, grafik ve yol varsayılanlarını gösteriyor](assets/windows/57-settings-middle.png)

4. Ayarlar klavye kısayolları ve SSH varsayılanlarını gösteriyor
   ![Ayarlar klavye kısayolları ve SSH varsayılanlarını gösteriyor](assets/windows/58-settings-lower.png)

### Ubuntu (Linux)

1. Ana menü Ayarlar ve Güncellemeleri Denetle
   ![Ana menü Ayarlar ve Güncellemeleri Denetle](assets/linux/41-main-menu.png)

2. Türkçe Ayarlar ilk ekranı
   ![Türkçe Ayarlar ilk ekranı](assets/linux/113-settings-tr.png)

3. İş, aktarım ve X11 ayarları
   ![İş, aktarım ve X11 ayarları](assets/linux/43-settings-middle.png)

4. X11 ve terminal grafik ayarları
   ![X11 ve terminal grafik ayarları](assets/linux/44-settings-x11.png)

5. Varsayılan yollar ve sıfırlama kontrolleri
   ![Varsayılan yollar ve sıfırlama kontrolleri](assets/linux/45-settings-lower.png)

6. Harici CLI erişimini ve varsayılan profili etkinleştir
   ![Harici CLI erişimini ve varsayılan profili etkinleştir](assets/linux/79-cli-settings-enable.png)
