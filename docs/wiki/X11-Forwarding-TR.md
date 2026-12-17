# X11 Yönlendirme

> English: [[X11-Forwarding]]

X11 yönlendirme, uzak sunucudaki **grafik** bir programı (örneğin MATLAB ya da
ParaView) kendi ekranınızda gösterir. Toplu işler, terminal çalışması, dosya
aktarımı ve iş yönetimi için **gerekmez**. Kapalı tutmanın bir bedeli yoktur.

X11, MobaXterm'de olduğu gibi normal terminal oturumunun içinde çalışır. Ayrı
bir X11 sekmesi yoktur: bağlantı profilinde X11'i işaretler, bağlanır ve grafik
programın komutunu terminale yazarsınız.

## Adım adım

1. Bağlantı profilini açın ve **X11 yönlendirme (grafik arayüzlü uygulamalar
   için)** kutusunu işaretleyin.
2. Bağlanın. Terminalde bir durum satırı görünür, örneğin
   `[X11] Hazır (kısıtlı)`.
3. Terminale grafik bir program yazın, örneğin `xclock`. Programın penceresi
   masaüstünüzde açılır.

## Çalıştığını sınama

Önce bağlantıyı kontrol edin:

```bash
echo $DISPLAY
```

Bu komut `localhost:10.0` gibi bir değer yazmalıdır. Boş çıkarsa yönlendirme
kurulmamıştır; nedeni terminaldeki `[X11]` satırında yazar.

Sonra bir deneme penceresi açın. Klasik deneme şudur:

```bash
xclock
```

Birçok kümede `xclock` ya da `xeyes` gibi küçük X araçları kurulu değildir; o
zaman terminal `xclock: command not found` yazar. Bu, X11'in bozuk olduğu
anlamına **gelmez**. Bunun yerine neredeyse her zaman kurulu olan Python'u
kullanın:

```bash
python3 -c "import tkinter as t; r=t.Tk(); r.title('X11 testi'); t.Label(r,text='X11 calisiyor',padx=40,pady=30).pack(); r.after(8000,r.destroy); r.mainloop()"
```

8 saniyeliğine küçük bir "X11 testi" penceresi açılır. 2.0.1 incelemesinde
`xclock` hem Windows hem Ubuntu üzerinde açıldı. Windows laboratuvar
ama bilgisayarı `xeyes: command not found` yanıtını verdi; `xclock` veya
`xeyes` bulunamazsa küme yöneticinize sorun ya da yukarıdaki Python tkinter
denemesini kullanın. Ubuntu'da `xeyes` bulundu ancak uzak sunucuda
`XInputExtension` olmadığı için çalışmadı. Yönlendirme kapalıyken terminalde
`Error: Can't open display:`; açıkken `[X11] Ready (restricted)` göründü.
Ubuntu'da `xeyes`, uzak sunucuda `XInputExtension` bulunmadığı için çalışmadı;
çalışan `xclock` ayrı bir denetim olarak kullanılabilir.

## 2.0.0 ve 2.0.1'deki bilinen sorun

2.0.0 ve 2.0.1 sürümlerinde yönlendirilen bir X11 penceresi açıldıktan yaklaşık
beş saniye sonra kendiliğinden kapanır ve terminalde
`X connection to localhost:10.0 broken (explicit kill or server shutdown).`
yazar. Bu, kurulumunuzdan ya da kümeden değil, uygulamanın X11 köprüsündeki bir
hatadan kaynaklanır. Daha yeni bir sürüm çıktığında kurun (Yardım → Güncellemeleri Denetle).

## Windows: X11 yardımcılarını kurma

2.0.1 Windows ZIP'i VcXsrv'i veya PuTTY `plink.exe` dosyasını içermez
(yalnızca lisans metinleri vardır). İkisini ayrıca kurun. [En son sürümdeki](https://github.com/marchaesen/vcxsrv/releases/latest)
normal VcXsrv yükleyicisi `C:\Program Files\VcXsrv\` konumunu kullanır;
uygulama bu konumu otomatik bulur. Yönetici izni yoksa yönetici gerektirmeyen
yükleyiciyi kullanıp klasörünü kullanıcı `PATH` değişkenine ekleyin veya
`%LOCALAPPDATA%\Programs\VcXsrv\` altına koyun. [Resmî PuTTY sayfasındaki](https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html)
64 bit MSI, `plink.exe` dosyasını `C:\Program Files\PuTTY\` içine kurar ve
`PATH` değişkenine ekler. Yönetici izni yoksa resmî `putty.zip` dosyasını açıp
klasörünü kullanıcı `PATH` değişkenine ekleyin.

Uygulama gerektiğinde VcXsrv'i kendisi başlatır ve çıkışta başlattığı süreci
kapabilir. XLaunch'ı başlatmayın. Ayrı kurulu VcXsrv algılansa da uygulama içi
kılavuz “Built in. Nothing to install.” yazabilir; durum/kaynak metni kurulumu
belirler. Windows bir kez VcXsrv'nin ağı kullanıp kullanamayacağını sorabilir;
yalnızca özel ağlara izin vermek yeterlidir.

- Uygulama sunucuya `127.0.0.1` üzerinden bağlanır ve sunucu yalnızca
  uygulamanın gizli çerezine sahip programları kabul eder. Erişim denetimi
  kapalı (`-ac`) olarak asla başlatılmaz. Windows bir kez VcXsrv'nin ağı
  kullanıp kullanamayacağını sorabilir; yalnızca özel ağlara izin vermek
  yeterlidir.
- Bir programın penceresi açılması gerekirken görünmüyorsa bağlantı
  penceresindeki **X11 kurulum kılavuzu…** düğmesini kullanın. Sunucunun durumunu ve
  sonraki adımı gösterir.

## Linux: masaüstü X sunucusu

Linux sistem OpenSSH istemcisini ve masaüstünüzün X sunucusunu kullanır. X11
veya XWayland masaüstü oturumu `DISPLAY` sağlamalı ve yerelde `xauth` bulunmalıdır.
Uygulama X sunucusu indirmez.

## macOS: XQuartz

XQuartz'ı kurup oturumu kapatıp açın, ardından bağlanın. Uygulama sistem
OpenSSH'sini kullanır; `/opt/X11/bin/xauth` ve geçerli `DISPLAY` bekler.
XQuartz'ı kurmaz veya yönetmez. macOS'ta X11 komutunu başlatmak için SSH
anahtarı veya agent gerekir; yalnızca parola ile kimlik doğrulama desteklenmez.

## Kısıtlı mı, güvenilir mi?

- **Kısıtlı** (varsayılan, `ssh -X` gibi): uzak programlar diğer pencerelerin
  ekran görüntüsünü alamaz ve diğer programların tuş vuruşlarını okuyamaz.
  Programların çoğu bu modda çalışır.
- **Güvenilir** (`ssh -Y` gibi): profilde **Güvenilir X11 (ssh -Y gibi)** kutusunu
  işaretleyin. Yalnızca bir program kısıtlı modda çalışmadığında kullanın;
  güvenilir programlar diğer pencereleri ve tuş vuruşlarını okuyabilir.

Kısıtlı mod kurulamazsa o oturumda X11 kapalı kalır. Kendiliğinden güvenilir
moda geçmez. Kümede de `xauth` kurulu olmalı ve SSH sunucusu X11 yönlendirmeye
izin vermelidir.

## Pano

Windows'ta panoyu X programlarıyla paylaşmak **varsayılan olarak kapalıdır**:
açıkken uzak programlar, kısıtlı modda bile Windows panosunu okuyabilir.
Windows ile X programları arasında kopyala-yapıştır gerekiyorsa Ayarlar'da
Bağlantı bölümünden açın. Değişiklik, açık X11 oturumu kalmadığında bir sonraki
bağlantıda uygulanır.

## Başarım

X11'in hızı ağa bağlıdır. Ağır 3B programlar yavaş olabilir ve hiçbir istemci
ayarı yavaş bir bağlantıyı telafi edemez. Uzun etkileşimli çalışmalar için
merkezinizin uzak masaüstü ya da web tabanlı bir seçenek sunup sunmadığını
sorun.

## Ekran görüntüleriyle adımlar

### Windows

1. Resmî VcXsrv sürüm sayfası
   ![Resmî VcXsrv sürüm sayfası](assets/windows/63-vcxsrv-download-page.png)

2. VcXsrv yönetici gerektirmeyen paketi seçildi
   ![VcXsrv yönetici gerektirmeyen paketi seçildi](assets/windows/64-vcxsrv-noadmin-download.png)

3. VcXsrv yükleyici seçenekleri
   ![VcXsrv yükleyici seçenekleri](assets/windows/67-vcxsrv-noadmin-installer.png)

4. VcXsrv kurulum konumu
   ![VcXsrv kurulum konumu](assets/windows/68-vcxsrv-install-location.png)

5. Yeni PowerShell oturumu taşınabilir plink.exe yolunu buluyor
   ![Yeni PowerShell oturumu taşınabilir plink.exe yolunu buluyor](assets/windows/134-new-terminal-plink-found.png)

6. Türkçe gelişmiş X11 profil denetimleri
   ![Türkçe gelişmiş X11 profil denetimleri](assets/windows/101-x11-setup-tr.png)

7. Gelişmiş profil ayarlarında X11 yönlendirme ve Güvenilir X11 bulunuyor
   ![Gelişmiş profil ayarlarında X11 yönlendirme ve Güvenilir X11 bulunuyor](assets/windows/60-profile-x11-advanced.png)

8. Bağlantı için X11 yönlendirmesini etkinleştirin
   ![Bağlantı için X11 yönlendirmesini etkinleştirin](assets/windows/72-enable-x11-profile.png)

9. Güvenilir X11 seçeneği ve güvenlik uyarısı
   ![Güvenilir X11 seçeneği ve güvenlik uyarısı](assets/windows/73-trusted-x11-warning.png)

10. Gömülü terminalde kısıtlı X11 bağlantısı hazır
   ![Gömülü terminalde kısıtlı X11 bağlantısı hazır](assets/windows/142-connect-x11-with-plink.png)

11. xclock uygulamanın yanında X penceresi açıyor; kapatmak görüntü bağlantısını kesiyor
   ![xclock uygulamanın yanında X penceresi açıyor; kapatmak görüntü bağlantısını kesiyor](assets/windows/145-xclock-error.png)

12. Küme xeyes’in kurulu olmadığını bildiriyor
   ![Küme xeyes’in kurulu olmadığını bildiriyor](assets/windows/144-xeyes-run.png)

13. X11 olmadan xeyes görüntünün açılamadığını bildiriyor
   ![X11 olmadan xeyes görüntünün açılamadığını bildiriyor](assets/windows/87-xeyes-without-x11.png)

### Ubuntu (Linux)

1. Bu profil için X11 varsayılan olarak kapalı
   ![Bu profil için X11 varsayılan olarak kapalı](assets/linux/65-profile-x11-controls.png)

2. Profil için X11 yönlendirmeyi etkinleştir
   ![Profil için X11 yönlendirmeyi etkinleştir](assets/linux/66-profile-x11-enabled.png)

3. Türkçe X11 kurulum kılavuzu
   ![Türkçe X11 kurulum kılavuzu](assets/linux/115-x11-setup-dialog-tr.png)

4. X11 kurulum rehberinde küme gereksinimleri
   ![X11 kurulum rehberinde küme gereksinimleri](assets/linux/68-x11-setup-report.png)

5. X11 kullanım adımları ve performans notu
   ![X11 kullanım adımları ve performans notu](assets/linux/69-x11-setup-instructions.png)

6. X11 açıkken yeniden bağlanma
   ![X11 açıkken yeniden bağlanma](assets/linux/75-connected-with-x11.png)

7. xclock penceresi masaüstünde görünür
   ![xclock penceresi masaüstünde görünür](assets/linux/77-xclock-x11-error.png)

8. Profilde X11 yönlendirmesi kapalıyken xeyes başarısız olur
   ![Profilde X11 yönlendirmesi kapalıyken xeyes başarısız olur](assets/linux/117-xeyes-without-x11.png)

9. X11 Hazır durumuna rağmen xeyes başarısız
   ![X11 Hazır durumuna rağmen xeyes başarısız](assets/linux/76-xeyes-with-x11.png)

## Ayrıca bkz.

[[Terminal ve Uzak Komutlar|Terminal-and-Remote-Commands-TR]] · [[Ayarlar Referansı|Settings-Reference-TR]] · [[Sorun Giderme|Troubleshooting-TR]]
