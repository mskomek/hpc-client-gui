# Uyumluluk ve Destek Matrisi

> English: [[Compatibility-and-Support-Matrix]]

Geçerli sürüm: **2.0.2**

v2.0.2 sürümüyle yayımlandı.

## Platformlar ve paketler

| Platform | Sürüm paketi | Notlar |
|---|---|---|
| Windows x64 | `hpc-client-gui_windows_onedir.zip` | Taşınabilir onedir paketi; Python gerekmez. |
| macOS 13+ Apple Silicon | `hpc-client-gui_macos_arm64.dmg` | İmza durumunu sürüm güvenlik metadata'sından kontrol edin; gerekirse Gatekeeper adımlarını izleyin. |
| macOS 13+ Intel | `hpc-client-gui_macos_x86_64.dmg` | İmza durumunu sürüm güvenlik metadata'sından kontrol edin; gerekirse Gatekeeper adımlarını izleyin. |
| Linux x86_64 | `hpc-client-gui-2.0.2-x86_64.AppImage` | Yayımlanan tek Linux paketi; ARM64 dosyası yoktur. |
| Kaynak kurulumu | `pip install -e .` | Python 3.14.x ve proje bağımlılıkları gerekir. |

Linux'ta kaynaktan kullanım x86_64 üzerinde Ubuntu LTS, Fedora ve openSUSE için
belgelenmiştir. Release iş akışı AppImage CLI smoke testini Ubuntu 24.04, Fedora
43 ve openSUSE Leap 16.0 üzerinde çalıştırır. Yayımlanan paket biçimi değişse de
Linux dağıtım uyumluluk kontrolleri test kapsamındadır.

Linux `.deb` ve Flatpak sürüm paketleri kaldırılmıştır. Sürüm checksum'ları için
[[İndirme ve Doğrulama|Downloads-and-Verification-TR]] sayfasına bakın.

## Çalışma zamanı ve X11 bileşenleri

| Bileşen | Paketli uygulama | Kaynak kurulumu |
|---|---|---|
| wxPython masaüstü çalışma zamanı | Paketle gelir | Proje bağımlılıklarından kurulur (`wxPython>=4.3.1`). |
| Python | Sürüm paketleri için gerekmez | Python 3.14.x. |
| Windows X sunucusu | Windows sürüm ZIP'inde paketlidir; X11 için uygulama başlatır | VcXsrv ayrıca kurulmalıdır. |
| Windows X11 SSH yardımcısı | PuTTY `plink.exe` Windows ZIP paketine dahildir. | PuTTY `plink.exe` ayrıca kurulmalıdır. |
| Linux X11 | Sistem OpenSSH, yerel X11/XWayland oturumu ve `xauth` | Aynısı. |
| macOS X11 | XQuartz, `/opt/X11/bin/xauth`, `DISPLAY` ve sistem OpenSSH | Aynısı. |

## Küme gereksinimleri

Küme SSH erişimi ve kullandığınız özelliklerin gerektirdiği Slurm komutlarını
sağlamalıdır. X11 için sunucu tarafında yönlendirme izni ve `xauth` da gerekir.
Site ilkeleri, tahsisler, modüller ve depolama yolları küme yöneticisinin
denetimindedir.

## Bağlantı ve yönlendirme

| Senaryo | Davranış |
|---|---|
| SSH anahtar kimlik doğrulaması | Desteklenir. |
| Parola kimlik doğrulaması | Normal bağlantılarda desteklenir. macOS X11 başlatma için anahtar veya agent gerekir. |
| Windows X11 | Paketle gelen PuTTY `plink.exe` ve VcXsrv bileşenlerini kullanır; ayrıca kurulum gerekmez. |
| Linux X11 | Sistem OpenSSH'sini ve geçerli yerel X11/XWayland oturumunu kullanır. |
| macOS X11 | Sistem OpenSSH'sini ve XQuartz'u kullanır. |
| `accept-new` ana makine anahtarı ilkesi | Bilinmeyen anahtar için güvenip kaydet, bir kereliğine güven veya iptal sorar; değişen anahtar reddedilir. |
| `strict` ana makine anahtarı ilkesi | Bilinmeyen anahtarları reddeder; değişen anahtarlar da reddedilir. |

## Bilinen sınırlar

- Slurm çıktısı, siteye özgü oturum başlıkları ve komut çıktısı nedeniyle değişebilir.
- X11 yanıt süresi ağ gecikmesine ve bant genişliğine bağlıdır.
- X11 etkileşimli iş davranışı sitenin Slurm yapılandırmasına bağlıdır; etkileşimli
  tahsisler için sitenin belgelemiş olduğu yöntemi kullanın.

Bkz. [[Windows Kurulumu|Installation-Windows-TR]],
[[Linux Kurulumu|Installation-Linux-TR]], [[macOS Kurulumu|Installation-macOS-TR]]
ve [[X11 Yönlendirme|X11-Forwarding-TR]].
