# HPC Client GUI v2.0.1 — Linux AppImage M01–M10 Kabul Raporu

**Uygulama sonucu: FAIL.** M04 dosya içeriği/hash eşitliği başarısız oldu. M05 yerel-uzak ve uzak-yerel sürükle-bırak ile Files/transfer ayırıcısı sürükleme kontrolleri başarısız oldu. Diğer gözlenen senaryolar geçti.

## Paket ve hazırlık

- Paket: `/home/test/acceptlin/hpc-client-gui-2.0.1-x86_64.AppImage`
- SHA-256: `fdac45262cf0918c8bcebe2adbaaeadff4fa48a365440e1d7a6c503d33ef702a` — verilen değerle eşleşti.
- Ön koşul olarak `accept-lab` profili oluşturuldu: `192.168.77.10:22`, kullanıcı `accept`, test anahtar dosyası yolu ile anahtar dosyası kimlik doğrulaması. Parola girilmedi.
- Plugin Manager üzerinden ANSYS Fluent Tools kuruldu; kurulum sırasında sunulan sürüm 0.3.0 idi ve eklenti etkin durumdaydı.
- Yalnız Linux test alanı `/home/accept/acctest-linux` talimat verilen reset betiğiyle sıfırlandı. Yerel indirme alanı temizlendi.
- Hazırlık uygulamasının M01 öncesi kapatılmasından hemen sonra Ubuntu “internal error” rapor penceresi gösterdi. Rapor gönderilmedi. M09 ve M10 normal kapatmalarında bu pencere tekrarlanmadı.
- Keyring kilitliydi. M01–M08 çalıştırmasında bir, M10 yeniden bağlanma çalıştırmasında bir prompt çıktı; ikisinde de Cancel seçildi. Hiçbir tek uygulama çalıştırmasında birden fazla prompt görülmedi. M09 ve yalnız pencere boyutu kontrolü için kullanılan ek çalıştırmalarda prompt çıkmadı.
- Test anahtarı içeriği veya herhangi bir parola okunmadı/gösterilmedi.

## Senaryo sonuçları

### M01 — PASS — Paket başlatma

AppImage gerçek GUI oturumunda açıldı; ana pencere boş veya hatalı kalmadı. Pencere yaklaşık 1000×580 boyutuna küçültülüp yeniden boyutlandırıldı; sekmeler ve temel bağlantı kontrolleri görünür kaldı. Kanıt: `M01-launch.png`, `M01-main-window.png`, `M01-window-resized.png`, `M01-final-quit.png`. Ayrıntı: `M01.log`.

### M02 — PASS — Bağlantı ve yeniden bağlanma

`accept-lab` ile bağlantı kuruldu, SFTP hazır duruma geldi, normal Disconnect yapıldı ve yeniden bağlanıldı. Yeniden bağlandıktan sonra Files uzak paneli `/home/accept` dizinini `.cache`, `.local`, `.ssh` girdileriyle gösterdi; boş `/` görünmedi. Bağlantıda host-key fingerprint penceresi gösterilmedi; fingerprint bu çalışmada bağımsız olarak görüntülenip doğrulanamadı. Bir keyring promptu Cancel ile kapatıldı. Kanıt: `M02-connected.png`, `M02-disconnected.png`, `M02-reconnect.png`, `M02-files-home-after-reconnect.png`. Ayrıntı: `M02.log`.

### M03 — PASS — Terminal

`pwd` → `/home/accept`; `hostname` → `test-Virtual-Machine`. `sleep 30` Ctrl+C ile kesildi ve istem geri döndü. Seçilen terminal metni Ctrl+Shift+C ile Find alanına yapıştırıldı (`test-Virtual-Machin`). `stty size`, A+ öncesi `33 148`, A+ sonrası `31 138` gösterdi. Kanıt: `M03-pwd.png`, `M03-hostname.png`, `M03-interrupt-return.png`, `M03-paste-find.png`, `M03-stty-before.png`, `M03-stty-after.png`. Ayrıntı: `M03.log`.

### M04 — FAIL — Dosya yükleme/indirme ve SHA-256

`upload-a.txt` `/home/test/acctest` konumundan `/home/accept/acctest-linux` konumuna yüklendi ve `/home/test/acctest/dl` içine indirildi. Üç SHA-256 aynı çıkmadı:

- Yerel özgün dosya, 33 bayt: `b49287f4ce25712d676c2e9c666da3dd17339243511b01a7ed2060ad3c221d82`
- Uzak dosya, 32 bayt: `5ed42b5cefd6b54fe2bc45e6407d538f325ea13a0a6f0e4d95e8fd247eddb3c2`
- İndirilen dosya, 32 bayt: `5ed42b5cefd6b54fe2bc45e6407d538f325ea13a0a6f0e4d95e8fd247eddb3c2`

`cat -A`, yerel özgün dosyanın CRLF (`^M$`), indirilenin LF (`$`) kullandığını gösterdi; fark satır sonunun CR karakteridir. Uzak ve indirilen kopyalar eşleşti, özgün dosyayla eşleşmedi. Kanıt: `M04-local-folder.png`, `M04-remote-folder.png`, `M04-upload-complete.png`, `M04-download-finished.png`. Ayrıntı: `M04.log`.

### M05 — FAIL — Navigasyon, çakışma ve sürükleme

Yerel Back/Forward çalıştı. İki dosyalı yükleme planı görüntülendi. Çakışmada Skip sonrasında SSH `stat`, `upload-a.txt` dosyasını 32 bayt ve `2026-12-17 18:32:46.723841288 +0300` mtime ile aynı gösterdi. Overwrite sonrasında boyut 32 bayt kaldı, mtime `2026-12-17 18:36:07.472719361 +0300` oldu. Çoklu seçim, çakışma ekranı, Skip ve Overwrite davranışları gözlendi.

Stepped drags ile yerel→uzak ve uzak→yerel denemelerinde transfer başlamadı; Completed sayısı artmadı ve `sample.jou` yerelde oluşmadı. Files/transfer ayırıcısını iki kez dikey sürükleme denemesi de ayırıcının konumunu değiştirmedi. Bu üç sürükleme kontrolü başarısızdır. Kanıt: `M05-local-back.png`, `M05-local-forward.png`, `M05-multiupload-plan.png`, `M05-conflict-prompt.png`, `M05-skip-result.png`, `M05-overwrite-result.png`, `M05-drag-local-remote.png`, `M05-drag-remote-local.png`, `M05-divider-drag.png`, `M05-divider-attempt2.png`. Ayrıntı: `M05.log`.

### M06 — PASS — Slurm işi ve çıktı

Terminalden `sbatch hello.sbatch` gönderildi; Slurm job ID `15` verdi. Jobs görünümünde `hello`, `debug`, RUNNING görüldü. Details StdOut ve Show output Path alanlarının ikisi de `/home/accept/acctest-linux/hello-15.out` idi. Gönderimden sonra 90 saniyeden fazla beklendi, Jobs yenilendi; durum COMPLETED, çıktı durumu Completed oldu ve `tick 1`–`tick 6` görüldü. Son kontrolde `squeue -u accept` boştu; hostta accounting kapalı olduğundan `sacct` beklenen şekilde kullanılamıyor. Paylaşılan host Jobs görünümünde ayrıca job ID 16 görüldü; kaynağı belirlenemedi ve bu kontrol için kullanılmadı. Kanıt: `M06-submit.png`, `M06-jobs-list.png`, `M06-job-details.png`, `M06-show-output.png`, `M06-output-after-wait.png`, `M06-jobs-refresh.png`. Ayrıntı: `M06.log`.

### M07 — PASS — Eklenti ve Fluent lint

ANSYS Fluent Tools kurulu sürüm 0.3.0 ile Plugin Manager’da görüldü; Disable ve Enable turu tamamlandı ve etkin duruma geri döndü. Uzak `sample.jou` için Lint sonucu `0 error(s), 1 warning(s), 0 info`; uyarı `FLUENT001` idi: Fluent TUI sürümü belirtilmemiş. Kullanıcı talimatındaki sapma kaydı: allowlist’teki `org.hpcclient.ansyslint` yürütülebilir aracı resmi registry’de bulunmuyor. Kanıt: `M07-manager.png`, `M07-plugin-disabled.png`, `M07-plugin-enabled.png`, `M07-lint-result.png`. Ayrıntı: `M07.log`.

### M08 — PASS — Dosya düzenleme

Uzak `/home/accept/acctest-linux/edit.txt` Script Editor’da açıldı; `acceptance append` satırı eklendi, kaydedildi, kapatıldı ve yeniden açıldı. SSH `cat -A` sonucu:

```text
edit me$
acceptance append
```

Eklenen son satırın sonunda newline yok. Kanıt: `M08-editor-open.png`, `M08-editor-appended.png`, `M08-editor-saved.png`, `M08-editor-reopened.png`. Ayrıntı: `M08.log`.

### M09 — PASS — Aktarım sırasında kapanma

400 MB `big.bin` indirmesi başladı; kapanma öncesi ekran 64.0/400.0 MB ilerleme gösterdi. Uygulama pencere kapatma kontrolüyle kapatıldı; mount yolundaki uygulama süreci kalmadı. Yerelde tamamlanmış `big.bin` yoktu; bilinen kısmi dosya `/home/test/acctest/dl/big.bin.part` 318,767,104 bayt olarak kaldı. Yeniden başlatma başarılı oldu. Kanıt: `M09-download-starting.png`, `M09-close-mid-transfer.png`, `M09-relaunch.png`, `M09-relaunch-ready.png`. Ayrıntı: `M09.log`.

### M10 — PASS — Ayar kalıcılığı ve tekrar oturumu

Jobs & Outputs yenileme aralığı 15 saniyeden spin düğmesiyle 18 saniyeye çıkarıldı. Apply ve Close kullanıldı. Uygulama kapatılıp yeniden başlatıldı; Settings’te değer 18 olarak kaldı. Yeniden bağlantıda tek keyring promptu Cancel ile kapatıldı; terminal `pwd` komutu `/home/accept` döndürdü. Files üzerinden düzenlenmiş `edit.txt` yeniden açıldı. Sonunda Disconnect ve normal kapatma yapıldı. Kanıt: `M10-interval-changed.png`, `M10-settings-apply.png`, `M10-persisted-settings.png`, `M10-reconnect.png`, `M10-terminal-pwd.png`, `M10-edit-reopened.png`, `M10-disconnected.png`, `M10-final-quit.png`. Ayrıntı: `M10.log`.

## Yedi MANUAL_CHECKS

| MANUAL_CHECK | Sonuç | Gerekçe |
|---|---|---|
| launch | PASS | Paket başladı; pencere küçültülüp yeniden boyutlandırıldı, temel kontroller görünür kaldı. |
| connection | PASS | Bağlantı, Disconnect/reconnect ve `/home/accept` listelemesi çalıştı. |
| terminal | PASS | Girdi/çıktı, Ctrl+C, kopyalama ve terminal boyutu değişimi çalıştı. |
| files | FAIL | M04 SHA-256 eşitliği başarısız; M05 iki sürükleme yönü ve ayırıcı sürüklemesi başarısız. |
| jobs | PASS | Job 15 tamamlandı; doğru StdOut/Path ve tick 1–6 doğrulandı. |
| plugins | PASS | ANSYS Fluent Tools etkinleştirme turu ve beklenen lint sonucu görüldü. |
| shutdown | PASS | M09 sırasında süreçler kapandı ve yeniden başlatma çalıştı; M10 normal kapatma tamamlandı. |

## Kayıt notu

Testler bu VM’de ajan tarafından GUI üzerinden yürütüldü. Kabul kayıt aracı çalıştırılmadı ve kabul kaydı oluşturulmadı. Bu rapor sonuçları release owner incelemesi içindir.


---

# Ek: Hazırlıktaki Ubuntu "internal error" penceresi

Release sahibi adına inceleme (Claude): `/var/crash` altında 2.0.1 için rapor yok. 18:28'de gösterilen pencere, 17:19 tarihli eski bir pytest çökme raporuna (ekransız test çalıştırması) ve sabahki 1.5.9 raporlarına aitti. 2.0.1 uygulamasının çökmesi değildir.

---

# Ek: M04 ve M05 yeniden çalıştırma (run-201b)

İlk çalıştırmadaki M04 FAIL, test hazırlığındaki CRLF yerel dosyadan kaynaklandı (uygulamanın Auto aktarım modu .txt dosyalarını Linux uzakta LF olarak saklar; bu tasarım gereğidir). Yerel dosya LF olarak düzeltildi. İlk çalıştırmadaki M05 sürükleme denemeleri otomasyon tekniği nedeniyle başlamadı; sürükleme kodu v2.0.0 ile aynıdır. Her iki senaryo aynı paket ve aynı VM ile yeniden yürütüldü. İlk çalıştırmanın M04/M05 kanıtları `superseded-run1/` altında saklandı. Aşağıdaki sonuçlar geçerlidir.

# HPC Client GUI 2.0.1 — Linux yeniden çalıştırma raporu

Bu rapor yalnızca M04 ve M05 senaryolarını kapsar. Test, Linux AppImage üzerinde GUI otomasyonu ve SSH doğrulamasıyla gerçekleştirildi. M01–M03 ve M06–M10 yeniden çalıştırılmadı. Ekran görüntüleri ve ayrıntılı günlükler `evidence/` altındadır.

## M04 — Dosya gezinme ve aktarım: PASS

- **Hazırlık:** `/home/test/acctest/upload-a.txt`, çalıştırmadan önce `cat -A` ile `upload-a acceptance test file 1$` olarak doğrulandı; `wc -c` sonucu 32 bayt. AppImage SHA-256 değeri verilen değerle eşleşti. Linux uzak klasörü talimatla sıfırlandı ve yerel `dl/` boşaltıldı.
- **Bağlantı ve gezinme:** Mevcut `accept-lab` profiliyle bağlanıldı. Dosyalar sekmesinde Auto aktarım modu etkin/etkiliydi. Yerel ve uzak paneller test klasörlerine getirildi. Uygulama çalıştırması başına bir anahtarlık istemi çıktı; Cancel seçildi. İkinci istem çıkmadı.
- **Yükleme/indirme:** `upload-a.txt` GUI üzerinden yüklendi; Completed sayısı 1 oldu. Uzak listede dosya 32 B göründü. Dosya yerel `dl/` klasörüne indirildi; Completed sayısı 2 oldu ve yerel listede 32 B göründü.
- **İçerik kontrolü:** Yerel özgün, SSH ile okunan uzak kopya ve indirilen yerel kopyanın SHA-256 değeri aynıydı: `5ed42b5cefd6b54fe2bc45e6407d538f325ea13a0a6f0e4d95e8fd247eddb3c2`. Her biri 32 bayttı.
- **Kanıt:** `evidence/M04.log`; `M04-*.png` ekran görüntüleri.

## M05 — Dizin ve aktarım korumaları: PASS

- **Geri/ileri ve seçim:** Yerel Back ve Forward gezinmesi hata vermeden çalıştı. İki yerel dosya çoklu seçildi ve iki dosyalı aktarım planı gösterildi. Seçili dosyalara ve seçili olmayan `sample.jou` satırına sağ tıklama bağlam menülerini açtı.
- **Skip:** Mevcut uzak `upload-a.txt` ve `upload-b.txt` için çatışma isteminde Skip seçildi. Önce ve sonra uzak boyutlar (32 B) ile mtime değerleri değişmedi. İki atlanan/çözümlenen aktarım uygulamanın Completed sayısını 3'ten 5'e çıkardı.
- **Overwrite:** Yerel `upload-b.txt` test için geçici olarak 50 B yapıldı. Çatışma penceresi yerel 50 B ve uzak 32 B gösterdi. Overwrite sonrasında SSH uzak dosyayı 50 B ve mtime `2026-12-17 19:11:03.014061728 +0300` olarak doğruladı; SHA-256 `cb8608c96aa7917397abf269240dfafa148f2f7a180c3593f64ebd8cee4685c4` oldu. Yerel fixture sonrasında 32 B özgün içeriğine döndürüldü.
- **Sürükle-bırak:** `upload-b.txt` yerelden uzak listeye sürüklendi; onay planı açıldı, aktarım tamamlandı ve SSH ile 32 B dosya doğrulandı. `sample.jou` uzak listeden yerel listeye sürüklendi; dosya yerelde 205 B olarak belirdi ve Completed sayısı 7 oldu. Her iki dosya sürüklemesi de ilk dikkatli, küçük adımlı varyasyonda başarılıydı. Ara ekran görüntülerinde sürükleme simgesi görüldü.
- **Bölücü:** İlk deneme y=570 konumundan 80 px üzeri sürüklemede bölücüyü hareket ettirmedi. İkinci denemede y=568 konumundan 86 px yukarı sürükleme bölücüyü yaklaşık y=482'ye taşıdı. Üçüncü adımlı sürükleme bölücüyü yaklaşık y=568'e geri getirdi. Boyutlandırma çalıştı.
- **Temizlik:** Yalnızca bu senaryolarda oluşturulan uzak `upload-a.txt` ve `upload-b.txt`, yerel `sample.jou` ve `dl/upload-a.txt` kaldırıldı. Uzak klasör başlangıç listesine döndü; yerel `dl/` boş.
- **Kanıt:** `evidence/M05.log`; `M05-*.png` ekran görüntüleri.

## Sonuç

M04 ve M05 PASS. Bu yeniden çalıştırmada doğrulanmış uygulama hatası gözlenmedi. Anahtarlık istemi sayısı beklenen bir adet oldu. Ayrıntılı adımlar, değerler ve ekran görüntüsü listeleri `evidence/M04.log` ve `evidence/M05.log` dosyalarındadır.
