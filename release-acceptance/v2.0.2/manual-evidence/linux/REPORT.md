# HPC Client GUI 2.0.2 Linux AppImage — M01–M10 Kabul Raporu

**Testçi:** Agent tarafından yürütüldü; serbest bırakma sahibi için kanıt kaydı.  
**Tarih:** 19 Aralık 2026 (VM saati, Europe/Istanbul)  
**Paket:** `/home/test/acceptlin/hpc-client-gui-2.0.2-x86_64.AppImage`  
**SHA-256:** `7c041c03dc41202e3b4f5247b1f43ded1729e2d9dd930cf76d9b6de3ce425874` — verilen değerle eşleşti.

## Kurulum ve test ortamı

- `accept-lab` profili oluşturuldu: `192.168.77.10:22`, kullanıcı `accept`, SSH key-file kimlik doğrulaması. Parola girilmedi.
- Plugin Manager içinden **ANSYS Fluent Tools 0.3.0** resmi eklenti kaynağından kuruldu ve etkinleştirildi.
- Uygulama kurulumdan sonra kapatılıp temiz bir oturumla yeniden başlatıldı. İlk deneme oturumunda kurulum yapıldığından, temiz M01 lansmanı kanıtı kurulum sonrası sonraki lansmandır.
- Yalnızca `/home/accept/acctest-linux` uzak test klasörü kullanıldı. Başlangıç sıfırlaması istenen komutla yapıldı; yerel `dl/`, `remote-*.txt` ve `*.part` başlangıçta temizlendi.
- GNOME login keyring istemi ilk ve ikinci uygulama çalıştırmalarında birer kez çıktı ve iptal edildi; hiçbir çalıştırmada birden fazla istem görülmedi. Temiz M01 lansmanında istem çıkmadı.

## Senaryo sonuçları

| Senaryo | Sonuç | Kontroller ve gözlemler | Kanıt |
|---|---|---|---|
| M01 — Paket lansmanı | **PASS** | Kurulum sonrası temiz lansman açıldı; ana wx arayüzü, sekmeler ve temel kontroller göründü. Pencere boyutu küçültüldüğünde arayüz kullanılabilir kaldı. | `M01-clean-launch.png`, `M01-resize.png` |
| M02 — SSH bağlantısı | **PASS** | Profil kaydedildi; bağlanma, normal kopma ve yeniden bağlanma başarılı. Yeniden bağlanınca Dosyalar uzak bölmesi `/home/accept` konumunda liste gösterdi; boş `/` değildi. | `M02-profile-saved.png`, `M02-connected.png`, `M02-disconnected.png`, `M02-reconnect.png` |
| M03 — Terminal ve kısayollar | **PASS** | `pwd` → `/home/accept`; `hostname` → `test-Virtual-Machine`. `sleep 30` Ctrl+C ile durdu ve istem geri geldi. Seçili terminal metni Ctrl+Shift+C ile Find alanına yapıştırıldı. `stty size` 33×148 iken A+ sonrası 31×138 oldu. | `M03-pwd.png`, `M03-hostname.png`, `M03-interrupt.png`, `M03-copy-find.png`, `M03-stty-before.png`, `M03-stty-after.png` |
| M04 — Dosya aktarımı | **PASS** | `upload-a.txt` uzak test klasörüne yüklendi, `dl/` içine indirildi. Üç SHA-256 aynı: `5ed42b5cefd6b54fe2bc45e6407d538f325ea13a0a6f0e4d95e8fd247eddb3c2`. Boyut 32 bayt; Linux LF içerik karşılaştırması tutarlı. | `M04-upload-complete.png`, `M04-downloaded.png`; ayrıntılar `M04.log` |
| M05 — Dosya ve transfer korumaları | **FAIL** | Geri/İleri, iki dosyalı çoklu yükleme planı, Skip, Overwrite ve transfer ayırıcısını sürükleme çalıştı. Skip sonrası uzak `upload-a.txt` 32 bayt ve mtime epoch `1797684368` olarak kaldı. Overwrite sonrası uzak `upload-b.txt` 22 bayt, mtime epoch `1797684732`, SHA-256 `636ea5ba28f38344d923c05bac5926bef87bdf5b05219dccc959a6a33df0372c` oldu. Ancak adımlı yerel→uzak ve uzak→yerel sürükle-bırak denemeleri kuyrukta tamamlanan aktarım oluşturmadı. Seçili/seçili olmayan öğe bağlam menüleri gözlemlenmedi. | `M05-multiselect.png`, `M05-skip.png`, `M05-overwrite-conflict.png`, `M05-overwrite-done.png`, `M05-back.png`, `M05-forward.png`, `M05-drag-local-remote.png`, `M05-drag-remote-local.png`, `M05-divider.png` |
| M06 — Slurm işi ve çıktı | **PASS** | İş No. **25** (hello), `debug`; önce PENDING sonra RUNNING. Details StdOut ve Show output Path: `/home/accept/acctest-linux/hello-25.out`. 90 saniyeden uzun bekleme sonrası durum Completed; tick 1–6 görüldü. Host muhasebesi kapalı olduğundan `sacct` kullanılamaması beklenen durumdur. | `M06-submit.png`, `M06-jobs.png`, `M06-details.png`, `M06-show-output.png`; Completed/tick 1–6 ayrıca `M10-settings-bottom.png` |
| M07 — Eklenti ve lint | **PASS (sapma notuyla)** | ANSYS Fluent Tools 0.3.0 resmi eklenti kaynağından kuruldu, etkin durumda doğrulandı; devre dışı bırakma/yeniden etkinleştirme başarılı. `sample.jou` lint sonucu 0 hata, 1 `FLUENT001` uyarısı. İstenen test açıklaması, allowlist çalıştırılabilir aracı `org.hpcclient.ansyslint`'in resmi kaynakta bulunmadığını belirtiyor. Bu çalıştırmada Plugin Details kaynağı “Official plugin registry”, lint ayrıntısı aracı `org.hpcclient.fluent / 0.3.0` olarak gösterdi; kimlik farkı ve açıklamadaki kayıt sapması not edildi. | `M07-installed.png`, `M07-disabled.png`, `M07-enabled.png`, `M07-details.png`, `M07-lint-result.png` |
| M08 — Dosya düzenleme | **PASS** | Uzak `edit.txt` içine `acceptance edit appended` satırı eklendi. Kirli işareti kaydetmeden önce vardı, kaydetmeden sonra kalktı. SSH `cat -A`: `edit me$`, boş satır, `acceptance edit appended`. Sekme kapatılıp yeniden açıldı; içerik korundu ve tek edit.txt sekmesi vardı. | `M08-open-edit.png`, `M08-dirty.png`, `M08-saved.png`, `M08-tab-closed.png`, `M08-reopened.png` |
| M09 — Aktarım sırasında kapanış | **PASS** | 400 MB `big.bin` indirmesi 24.0/400.0 MB (%6 civarı), 31.2 MB/s, kalan 0:12 iken uygulama kapatıldı. `/tmp/.mount_hpc` süreci kalmadı. Yerel nihai `big.bin` yoktu; bilinen davranış olarak `big.bin.part` 260,046,848 bayt kaldı. Uygulama yeniden açıldı. | `M09-transfer-start.png`, `M09-closed-mid-transfer.png`, `M09-relaunch.png` |
| M10 — Ayar ve kısa tekrar oturumu | **PASS** | İş/çıktı yenileme aralığı 15'ten 16 saniyeye çıkarıldı; Apply ve Close kullanıldı. Uygulama yeniden açıldıktan sonra 16 değeri korundu. Bağlantı, terminal ve `edit.txt` tekrar açma başarılı; uygulama normal kapatıldı. | `M10-value-16.png`, `M10-applied.png`, `M10-persisted.png`, `M10-reconnect.png`, `M10-reopen-edit.png`, `M10-normal-shutdown.png` |

## MANUAL_CHECKS özeti

| MANUAL_CHECK | Sonuç | Kanıt özeti |
|---|---|---|
| launch | **PASS** | M01 temiz lansmanı ve M10 yeniden açılışı başarılı. |
| connection | **PASS** | M02 bağlan/kop/yeniden bağlan ve M10 tekrar bağlantısı başarılı. |
| terminal | **PASS** | M03 komut, kesme, kopyalama ve boyut değişimi; M10 terminal açılışı başarılı. |
| files | **FAIL** | M04 aktarım/hash, M08 düzenleme ve diğer Dosyalar kontrolleri başarılı; M05 iki yönlü drag-and-drop başarısız gözlendi. |
| jobs | **PASS** | İş 25 tamamlandı ve doğru çıktı yolu/tick 1–6 görüldü. |
| plugins | **PASS (sapma notuyla)** | Eklenti kurulumu/aktifliği ve lint sonucu gözlendi; kayıt/arac kimliği sapması yukarıda. |
| shutdown | **PASS** | M09 transfer sırasında normal kapanış ve yeniden açılış; M10 normal çıkış başarılı. |

## Ek kontrol — X11 forwarding (M01–M10 dışında)

**PASS (yetkilendirme uyarısıyla):** `accept-lab` profiline X11 forwarding açıldı, Trusted X11 kapalı bırakıldı. Terminal `[X11] Ready (restricted)` satırını ve `/usr/bin/xauth: file /home/accept/.Xauthority does not exist` uyarısını gösterdi. `xclock &` penceresi hemen açıldı ve 31 saniye sonra hâlâ açıktı; terminalde `X connection ... broken` görünmedi. Pencere kapatıldı; profilde X11 forwarding kapatılıp kaydedildi. Linux VM'de Windows Firewall istemi çıkmadı.

Kanıt: `X11-connected.png`, `X11-xclock-now.png`, `X11-xclock-30s.png`, `X11-xclock-closed.png`, `X11-profile-disabled.png`, `X11-profile-saved-disabled.png`.

## Çalıştırma sınırları ve dosyalar

Tüm ekran görüntüleri ve loglar `/home/test/run-202/evidence/` ve `/home/test/run-202/` altında tutuldu. Uygulama kaynağı/test betikleri değiştirilmedi; kayıt aracı çalıştırılmadı. Başka platformun uzak klasörüne veya seed/ortak klasörlere dokunulmadı. `DONE`, senaryolar tamamlandığını belirtir; M05 başarısızlığı raporda açıkça işaretlenmiştir.


---

# Ek: M05 yeniden calistirma (run-202b)

# Linux M05 yeniden koşumu

**Sonuç: PASS** — yalnızca M05 çalıştırıldı. M01–M04 ve M06–M10 bu yeniden koşumun kapsamında değildi. Uygulama AppImage SHA-256 değeri yönergedeki değerle eşleşti. Var olan `accept-lab` profili kullanıldı; bir kez görünen kilitli giriş anahtarlığı penceresinde **Cancel** seçildi, parola girilmedi ve bağlantı kuruldu.

## M05 kontrolleri

- **Yerel Back/Forward: PASS.** `/home/test/acctest` konumundan Back ile `/home/test`, Forward ile tekrar `/home/test/acctest` açıldı; hata görülmedi. Kanıt: `M05-08-local-path.png`, `M05-09-local-back.png`, `M05-10-local-forward.png`.
- **Bağlam menüleri: PASS.** Yerel ve uzak listelerde seçili satır menüleri açıldı. Başka bir satır seçiliyken seçili olmayan `upload-a.txt` ve `remote-1.txt` üzerinde sağ tıklayarak menüler de açıldı. Yerel menü için Menu/Shift+F10 da denendi. Kanıt: `M05-13-remote-menu-selected.png`, `M05-14-remote-menu-unselected.png`, `M05-17-local-menu-keyboard.png`, `M05-45-local-selected-menu.png`, `M05-46-local-unselected-menu.png`.
- **Çoklu yükleme: PASS.** Yerel `upload-a.txt` (32 B) ve `upload-b.txt` (22 B) birlikte seçilip yüklendi; iki aktarım tamamlandı. Kanıt: `M05-18-multiselect.png`, `M05-19-upload-dialog.png`, `M05-20-multiupload-complete.png`.
- **Çakışma — Skip: PASS.** Var olan uzak `upload-b.txt` için çakışma penceresinde Skip seçildi. SSH üzerinden boyut 22 B ve değişiklik zamanı `2026-12-19 16:40:19.346722132 +0300` olarak önceki değerinde kaldı. Kanıt: `M05-21-conflict-plan.png`–`M05-23-skip-result.png`.
- **Çakışma — Overwrite: PASS.** Aynı dosyada Overwrite seçildi. Uzak değişiklik zamanı `2026-12-19 16:41:22.183572501 +0300` oldu; uzak SHA-256 yerel kaynakla eşleşti (`636ea5ba28f38344d923c05bac5926bef87bdf5b05219dccc959a6a33df0372c`). Kanıt: `M05-24-conflict-overwrite-prompt.png`, `M05-25-overwrite-result.png`.
- **Yerelden uzağa sürükle-bırak: PASS.** Önce seçili `upload-b.txt` üzerinde kademeli sürükleme yapıldı; sürükleme geri bildirimi ve yükleme planı görüldü. Bu ilk deneme kopya dosya çakışmasıyla sonuçlandığı için Skip seçildi. Taze aktarımı doğrulamak amacıyla yalnızca bu çalışmada oluşturulmuş uzak test kopyası silindi, SSH ile yokluğu doğrulandı ve dosya yeniden kademeli sürüklemeyle aktarıldı. Completed sayısı 7 oldu; `upload-b.txt` uzak listede göründü. SSH boyutu 22 B, mtime `2026-12-19 16:48:25.642037265 +0300`; yerel ve uzak SHA-256 aynı. Kanıt: `M05-51-local-remote-fresh-drag-mid.png`, `M05-53-local-remote-fresh-drop-plan.png`, `M05-54-local-remote-drag-completed.png`, `M05-55-uploadb-visible-after-drag.png`.
- **Uzaktan yerele sürükle-bırak: PASS.** Uzak `sample.jou`, `/home/test/acctest/dl` içine sürüklendi. Completed sayısı 5'ten 6'ya çıktı ve dosya yerelde göründü. Yerel/uzak boyut 205 B; SHA-256 eşleşti (`13d3f7990a1017654ec6e01126c3b2ad96633952eafe89f19b8b572d78847ed6`). Kanıt: `M05-35-sample-visible.png`–`M05-38-remote-local-attempt1-result.png`.
- **Files/Transfers bölücüsü: PASS.** Yatay sash yaklaşık 110 px dikey sürüklendi; geri bildirim çizgisi ve bölme boyutlarında değişiklik görüldü. Ardından başlangıç yüksekliğine geri taşındı. Kanıt: `M05-39-divider-hover.png`, `M05-40-divider-mid.png`, `M05-42-divider-result.png`, `M05-43-divider-restored.png`.

Tam gözlemler ve aktarım zamanları [M05.log](evidence/M05.log) dosyasındadır. Kayıt aracı çalıştırılmadı ve kabul kaydı oluşturulmadı.
