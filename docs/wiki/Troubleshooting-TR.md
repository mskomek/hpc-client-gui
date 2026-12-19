# Sorun Giderme

> English: [[Troubleshooting]]

Belirtiye göre ilerleyin. Ayrıntılar çoğunlukla
`~/.truba_slurm_gui/app.log` içindedir. Bkz.
[[Loglar ve Tanılama|Logs-and-Diagnostics-TR]].

## Uygulama başlamıyor

**Ubuntu 24.04'te AppImage FUSE hatası veriyor veya başlamıyor.**
`dpkg-query -W libfuse2t64` ile denetleyin; eksikse
`sudo apt install libfuse2t64` çalıştırın ve ardından AppImage'ı
`chmod +x <dosya>.AppImage` ile çalıştırılabilir yapın. `.sha256` dosyasını da
doğrulayın. GNOME oturum anahtarlığını açmanızı isterse Cancel bu oturum için
anahtarlığı kilitli bırakır; bu AppImage başlatma hatası değildir. Anahtar
dosyasıyla bağlantı kurulabilir. Bkz. [[Linux Kurulumu|Installation-Linux-TR]].

**Windows'ta EXE'ye çift tıklayınca bir şey olmuyor.** ZIP görüntüleyicisinden
çalıştırmak yerine arşivi ayıkladığınızdan emin olun; güvenlik yazılımının
engelleyip engellemediğini kontrol edin. Bkz.
[[Windows Kurulumu|Installation-Windows-TR]].

**Yükseltme veya sürüm düşürmeden sonra başlamıyor.** Eski sürüm yeni sürümün
yazdığı yapılandırmayı anlamayabilir. `config.json` dosyasını veri klasöründe
başka yere taşıyıp uygulamanın yeniden oluşturmasını sağlayın; profilleri
yeniden girmeniz gerekir.

**Windows X11 uygulamayı tekrar tekrar başlatıyor.** 2.0.1 bu sorunu uygulama
klasörü yolu boşluk içerdiğinde düzeltir. 2.0.1 sürümüne güncelleyin.

**X11 penceresi yaklaşık beş saniye sonra kapanıyor.** Bu, 2.0.0 ve 2.0.1
sürümlerindeki bilinen bir hatadır; bkz. [[X11 Yönlendirme|X11-Forwarding-TR]], “2.0.0 ve 2.0.1'deki bilinen sorun” bölümü.

## Bağlantı başarısız

Önce yerel ve uzak sorunları ayırmak için tanılamaları çalıştırın:

```bash
hpc-client-gui doctor environment
hpc-client-gui --profile mycluster doctor connection
```

**Çıkış kodu 3.** Oturum açılamadı veya kimlik doğrulanamadı. Ana makine adını,
portu, kullanıcı adını ve anahtar yolunu kontrol edin. İstenen profilin
bulunmaması da bağlantı için kod `3` üretir.

**Çıkış kodu 124.** İşlem zaman aşımına uğradı. `--timeout` değerini artırın;
VPN gereksinimi olabileceğini de kontrol edin.

**Başka yerde çalışan anahtar kimlik doğrulaması burada başarısız.** Profilde
özel anahtarın seçildiğini ve kümede eşleşen açık anahtarın kayıtlı olduğunu
doğrulayın. Bazı siteler anahtarın ayrıca kaydedilmesini ister.

## Bilinmeyen veya değişen ana bilgisayar anahtarı

**Bilinmeyen anahtar.** `accept-new` ilkesiyle güvenip kaydetme, bir kez güvenme
veya iptal seçenekleri sunulur. `strict` ilkesi bağlantıyı reddeder.

**Anahtar değişmiş.** Her iki ilkede de bağlantı reddedilir. Uyarıyı susturmak
için `known_hosts` girdisini silmeyin. Parmak izini bağlantı dışı bir kanaldan
küme yöneticinizle doğrulayın.

## Komut satırı komutu çalışmayı reddediyor

**"Remote CLI access is disabled."** **Menü → Ayarlar → Bağlantı ve X11** bölümünü açıp **Harici CLI'nin uzak
komutlara erişmesine izin ver** seçeneğini açın; ardından profili düzenleyip
**Bu bağlantının CLI üzerinden kullanılmasına izin ver** seçeneğini etkinleştirin. Tam ret iletisi `Remote CLI access is disabled.
Enable "Allow external CLI access to remote commands" in Settings to use this
command.` şeklindedir. Kapı, başka yerel süreçlerin açık onayınız olmadan kayıtlı
profiller üzerinden uzak kaynaklara erişmesini önlemek için varsayılan olarak
kapalıdır. Bkz. [[CLI Kılavuzu|CLI-Guide-TR]].

**Silme, gönderme veya iptal komutunda çıkış kodu 2.** Komut açık onay ister;
`--yes` ekleyin.

## Aktarımlar

**Büyük aktarım yarıda kaldı.** CLI'de `--if-exists resume`, arayüzde Resume
seçeneğini kullanın. Bkz. [[Dosya Aktarımları|File-Transfers-TR]].

**Dosyanın sağlam geldiğini doğrulamak istiyorsunuz.** SHA-256 denetimi için
`--verify` kullanın. Auto/ASCII metin modları satır sonlarını dönüştürebilir;
bayt bazında hash karşılaştırması gerekiyorsa Binary seçin.

## Slurm çıktısı yanlış veya boş görünüyor

Slurm çıktısının ayrıştırılması site özelleştirmesine göre değişebilir. Ham
komutla karşılaştırın:

```bash
hpc-client-gui --profile mycluster sh -- squeue -u "$USER"
```

Ham çıktı doğruysa ama görünüm değilse, destek isteğine o işleme ait log
satırlarını ekleyin.

## X11 uygulamaları görünmüyor

**Uzak terminalde `DISPLAY` boş.** Profilde X11'i açın ve kümenin SSH X11
yönlendirmesine izin verdiğini kontrol edin. Terminaldeki `[X11]` durum satırına
bakın.

**`Error: Can't open display:` veya pencere görünmüyor.** 2.0.1 Windows'ta
PuTTY `plink.exe` ve VcXsrv'i ayrıca kurun; uygulamanın X11 kurulum kılavuzu
ikisinin de algılanıp algılanmadığını gösterir. Linux'ta sistem OpenSSH, yerel
`DISPLAY` ve `xauth` gereklidir. macOS'ta XQuartz, `/opt/X11/bin/xauth` ve
`DISPLAY` gereklidir. Kümede de `xauth` bulunmalı ve X11 yönlendirme izni
verilmelidir.

**Kısıtlı X11 kurulumu başarısız.** Uygulama kendiliğinden güvenilir
yönlendirmeye geçmez. Yalnızca program gerektiriyorsa ve uzak programa
güveniyorsanız profilde Trusted X11'i açın.

**Pencere açılıyor ama yavaş.** X11 ağ gecikmesi ve bant genişliğine bağlıdır;
hızlı bağlantı gerektiren durumlarda sitenizin uzak masaüstü seçeneğini sorun.

## Hâlâ takıldıysanız

**2.0.1'de Yardım Merkezi araması hata gösteriyor.** İlgili wiki sayfasını
doğrudan kullanın; uygulama içindeki X11 araması paketlenmiş bir yardım
belgesini bulamayabilir.

Tanılama paketini oluşturup içeriğini inceleyin, ardından destek talebine
ekleyin. Güvenlik etkisi olan sorunları özel bildirim kanalıyla iletin. Bkz.
[[Çökme Raporları ve Log Gönderme|Crash-Reports-and-Send-Logs-TR]] ve
[[Güvenlik Modeli|Security-Model-TR]].

## Ekran görüntüleriyle adımlar

### Windows

1. X11 olmadan xeyes görüntünün açılamadığını bildiriyor
   ![X11 olmadan xeyes görüntünün açılamadığını bildiriyor](assets/windows/87-xeyes-without-x11.png)

2. Başlangıç tanılamaları PuTTY ve VcXsrv yürütülebilir dosyalarının eksik olduğunu kaydediyor
   ![Başlangıç tanılamaları PuTTY ve VcXsrv yürütülebilir dosyalarının eksik olduğunu kaydediyor](assets/windows/124-plink-missing-logs.png)

3. Küme xeyes’in kurulu olmadığını bildiriyor
   ![Küme xeyes’in kurulu olmadığını bildiriyor](assets/windows/144-xeyes-run.png)

4. Harici CLI erişimi genel ayarı etkin
   ![Harici CLI erişimi genel ayarı etkin](assets/windows/90-cli-access-setting.png)

### Ubuntu (Linux)

1. Ubuntu FUSE paketi durumu
   ![Ubuntu FUSE paketi durumu](assets/linux/124-libfuse-package-status.png)

2. Profilde X11 yönlendirmesi kapalıyken xeyes başarısız olur
   ![Profilde X11 yönlendirmesi kapalıyken xeyes başarısız olur](assets/linux/117-xeyes-without-x11.png)

3. X11 Hazır durumuna rağmen xeyes başarısız
   ![X11 Hazır durumuna rağmen xeyes başarısız](assets/linux/76-xeyes-with-x11.png)

4. CLI bağlantı denetimi erişim ayarı nedeniyle engellendi
   ![CLI bağlantı denetimi erişim ayarı nedeniyle engellendi](assets/linux/87-cli-doctor-connection.png)

5. Kilitli GNOME anahtarlık istemi
   ![Kilitli GNOME anahtarlık istemi](assets/linux/116-keyring-cancel.png)
