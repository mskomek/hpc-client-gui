# Sürüm Geçmişi

> English: [[Release-History]]

Değişiklik günlüğü kanoniktir ve depoda bulunur:

- [`src/hpc_gui/docs/CHANGELOG.md`](https://github.com/mskomek/hpc-client-gui/blob/main/src/hpc_gui/docs/CHANGELOG.md)

Yayımlanmış çıktılar ve sürüm notları
[sürümler sayfasındadır](https://github.com/mskomek/hpc-client-gui/releases).
Geçerli sürüm **2.0.1**.

## v2.0.1 — 2026-12-17

- Uygulama klasörünün yolu boşluk içerdiğinde, Windows uygulama içi
  güncellemeden sonraki yeniden başlatma döngüsü düzeltildi.
- Windows güncelleme penceresi artık sürüm değişikliğini, dosya sayılı ilerlemeyi,
  yeniden başlatma bilgisini ve yerelleştirilmiş hata/geri alma mesajlarını gösteriyor.

## v2.0.0 — 2026-12-17

- wxPython masaüstü çalışma zamanı ve Windows uygulama içi güncelleme akışı sunuldu.
- İş çıktısı izleme, son iş durumu algılama, dosya tarama ve betik düzenleyici
  sekme davranışı iyileştirildi.
- Linux için yalnızca x86_64 AppImage yayımlandı; Linux `.deb` ve Flatpak
  sürüm/yazılım içi otomatik güncelleme desteği sona erdi.
- Parola istemi ve keyboard-interactive SSH kimlik doğrulaması iyileştirildi.
- Eklenti uyumluluğu ve bütünlük doğrulaması geliştirildi.

Tüm düzeltme ve değişiklik listesi için kanonik changelog'a bakın.

## Bilinmesi gereken iki nokta

- **v1.2.0**, lisansı MIT'den PolyForm Noncommercial 1.0.0'a değiştirdi. Zaten
  dağıtılmış olan eski sürüm kopyaları için MIT izni geri alınmamıştır. Bkz.
  [[Lisanslama ve Ticari Kullanım|Licensing-and-Commercial-Use-TR]].
- Eski Linux sürüm hatlarında AppImage ve `.deb` çıktıları bulunuyordu. V2
  yalnızca AppImage yayımlar; Linux dağıtım uyumluluk kontrolleri kapsamda
  kalır. Bkz. [[Linux Kurulumu|Installation-Linux-TR]].

## Uygulama içi değişiklik günlüğü

Uygulama, çalıştırdığınız sürüme ait değişiklik günlüğünü yardım yüzeyinden
gösterir; neyin değiştiğini görmek için GitHub'a gitmeniz gerekmez.

## Ayrıca bkz.

[[Sürüm Süreci|Release-Process-TR]] · [[Yükseltme ve Kaldırma|Upgrading-and-Uninstalling-TR]]
