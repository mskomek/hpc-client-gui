# GUI Özellik Rehberi

> English: [[GUI-Feature-Guide]]

2.0.1 sürümünün masaüstü arayüzü wxPython kullanır. Ana çalışma alanında
bağlantı profilleri, terminal, uzak dosyalar, işler ve çıktılar, betik
düzenleyici, eklenti yönetimi, ayarlar, yardım ve tanılama bulunur.

## Bağlantılar ve terminal

Kaydedilmiş bir SSH profili oluşturun veya düzenleyin; anahtar ya da parola
kimlik doğrulamasını seçip bağlanın. Terminal, bağlı oturumda uzak komutları
çalıştırır. İsteğe bağlı X11 yönlendirme, uzak grafik programlarını yerel
masaüstünde açar. Bkz. [[Bağlantı ve Profiller|Connecting-and-Profiles-TR]]
ve [[X11 Yönlendirme|X11-Forwarding-TR]].

## Dosyalar ve aktarımlar

Files görünümü yerel ve uzak dizinlerde gezinir, dosya işlemlerini destekler ve
uzak dosyaları yerel düzenleyicide açar. Aktarımlarda Auto, ASCII ve Binary
modları, çakışma davranışı, isteğe bağlı doğrulama ve paralellik ayarları vardır.
Auto, bilinen metin uzantılarında satır sonlarını dönüştürür; Binary baytları
korur. Bkz. [[Uzak Dosya Yöneticisi|Remote-File-Manager-TR]] ve
[[Dosya Aktarımları|File-Transfers-TR]].

## İşler ve çıktılar

Jobs görünümü Slurm durumunu listeler ve yeniler, betik gönderir ve iş
işlemlerini destekler. Çıktı görünümleri stdout ile stderr'i izleyebilir ve
sunulan sekme veya pencerelerde açılabilir. Yenileme ve izleme tercihleri
[[Ayarlar Referansı|Settings-Reference-TR]] sayfasındadır.

## Betik düzenleyici ve eklentiler

Betik düzenleyici uzak ve yerel dosyaları, sekmeleri, şablonları ve uyumlu bir
lint aracı yüklüyse lint işlemini destekler. Bildirimsel eklentiler küme
profilleri, iş şablonları ve lint kuralları sağlar; ANSYS lint aracı onaylı bir
güvenilir araçtır. Bkz. [[Betik Düzenleyici|Script-Editor-TR]] ve
[[Eklentiler|Plugins-TR]].

## Güncellemeler ve yardım

Uygulama menüsünde güncelleme denetimi, Help Center, hızlı tur, log/tanılama
gönderimi ve About bulunur. Windows ve yazılabilir Linux AppImage kurulumları
doğrulanmış güncellemeyi uygulama içinden yapabilir. 2.0.1 macOS DMG'leri
imzasız ve notarize edilmemiş olduğundan uygulama elle kuruluma yönlendirir. Bkz.
[[Yükseltme ve Kaldırma|Upgrading-and-Uninstalling-TR]].

## Ayrıca bakın

[[Ayarlar Referansı|Settings-Reference-TR]] · [[Sorun Giderme|Troubleshooting-TR]]
