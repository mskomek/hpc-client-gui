# HPC Client GUI v2.0.0 — Linux AppImage — candidate 7

**Durum: PASS — M01–M10 ve yedi MANUAL_CHECKS kontrolü tamamlandı.** `record_manual_acceptance.py` kullanılmadı. Sonuçlar gerçek GUI gözlemlerine dayanır; M03, M05, M08 ve M10 için release owner'ın belirttiği adımlarla GUI tekrarlandı. Başka senaryoların kanıtları korunmuştur.

## Aday ve ortam

- Paket: `/home/test/acceptlin/hpc-client-gui-2.0.0-c7-x86_64.AppImage`
- Ölçülen SHA-256: `7abf93c96acfe392302f1b2790f54e60fbd24ea12dab48b16cb9f4a737969622` — sağlanan hash ile eşleşti.
- Test sistemi: Ubuntu 24.04 x86_64, xrdp/X11.
- Test edilen uzak klasör: `/home/accept/acctest-linux`.
- Ana GUI kanıtları `evidence/` altında, ayrıntılı gözlem günlükleri `M01.log`–`M10.log` dosyalarında.
- Keyring istemi run başına en çok bir kez çıktı; parola girilmeden Cancel seçildi.

## Senaryolar

| Senaryo | Sonuç | Kontrol özeti |
|---|---|---|
| M01 Launch | **PASS** | Hash doğrulandı; ana pencere açıldı; Welcome kapatıldı; pencere büyütme/küçültme sonrasında ana sekmeler ve eylemler görünür kaldı. Kanıt: `evidence/M01-launch.png`, `evidence/M01-welcome-closed.png`, `evidence/M01-unmaximized.png`, `evidence/M01-maximized-after-resize.png`. |
| M02 Connection | **PASS** | `accept-lab` bağlantısı Connected oldu; Disconnect/reconnect çalıştı; reconnect sonrası Files paneli `/home/accept` listesini gösterdi. Kanıt: `evidence/M02-connected.png`, `evidence/M02-disconnected.png`, `evidence/M02-reconnected.png`, `evidence/M02-files-after-reconnect.png`. |
| M03 Terminal | **PASS** | `pwd` → `/home/accept`; `hostname` → `test-Virtual-Machine`; `sleep 30` Ctrl+C ile kesildi; seçili metin Find alanına kopyalandı. Retestte `stty size` A+ öncesi `33 146`, A+ sonrasında `31 136` gösterdi. Kanıt: `evidence/M03-stty-before-retest.png`, `evidence/M03-stty-after-retest.png` ve korunan diğer M03 kanıtları. |
| M04 Files / transfer | **PASS** | upload-a.txt yüklendi ve `dl/` içine indirildi. Orijinal, indirilen ve uzak dosya 36 B; SHA-256 üçünde de `b93f69d21abdf1482aab06aaf509d4ea463e57e244ec56a7e16a5beaf79edaec`. Completed sayacı 2 oldu. Kanıt: `evidence/M04-upload-plan.png`, `evidence/M04-upload-complete.png`, `evidence/M04-download-plan.png`, `evidence/M04-download-complete.png`. |
| M05 Files / safeguards | **PASS** | Back/Forward, iki dosyalı çoklu seçim/yükleme planı, çakışmada Skip ve Overwrite, iki yönlü drag-drop ve divider sürükleme çalıştı. Skip sonrası uzak upload-a.txt mtime ve hash değişmedi; Overwrite sonrası boyut/hash aynı, mtime güncellendi. Retestte daha önce seçilmemiş remote `big.bin` satırına sağ tıklanınca satır seçildi ve bu satırın context menu'sü açıldı. Kanıt: `evidence/M05-unselected-context.png` ve korunan M05 transfer kanıtları. |
| M06 Jobs | **PASS** | Terminalden `sbatch hello.sbatch` → job 14. Jobs listesi RUNNING gösterdi. Details StdOut ve Outputs Path `/home/accept/acctest-linux/hello-14.out`; `slurm-14.out` değildi. 90 saniyeden fazla sonra Completed; çıktı tick 1–6 içerdi. Kanıt: `evidence/M06-submitted.png`, `evidence/M06-jobs-refreshed.png`, `evidence/M06-job-details.png`, `evidence/M06-show-output.png`, `evidence/M06-jobs-after-wait.png`. |
| M07 Plugin | **PASS** | ANSYS Fluent Tools 0.3.0 disable→enable turu tamamlandı. sample.jou Script Editor içinde lint edildi: 0 error, bir FLUENT001 warning. Not: allowlisted executable `org.hpcclient.ansyslint` resmi registry'de bulunmuyor. Kanıt: `evidence/M07-manager.png`, `evidence/M07-plugin-disabled.png`, `evidence/M07-plugin-enabled.png`, `evidence/M07-editor-sample.png`, `evidence/M07-lint-result.png`. |
| M08 Editor | **PASS** | edit.txt düzenlendi ve kaydedildi; uzak içerik `edit me` ve `accepted change` satırlarını içeriyor. Retestte edit.txt sekmesi Ctrl+W ile kapatıldı. Liste tamamen görünürken edit.txt çift tıklanıp yeniden açıldı; Remote alanı `/home/accept/acctest-linux/edit.txt`, içerikte kaydedilen satır doğrulandı. Kanıt: `evidence/M08-reopen-confirmed.png` ve korunan ilk düzenleme/kaydetme kanıtları. |
| M09 Shutdown | **PASS** | big.bin (400.0 MB) indirme Running görünürken uygulama kapatıldı. Uygulama süreci sonlandı; yerel final `big.bin` oluşmadı. `big.bin.part` 218103808 B kaldı (bilinen davranış). AppImage yeniden başlatıldı ve Welcome/ana pencere geldi. Kanıt: `evidence/M09-transfer-started.png`, `evidence/M09-closed-mid-transfer.png`, `evidence/M09-relaunch.png`. |
| M10 Repeat session | **PASS** | Jobs refresh interval 25→26 saniye yapıldı, Apply edildi; restart sonrası 26 kaldı. AppImage relaunch edip accept-lab ile reconnect edildi. Uzak edit.txt satırı tamamen görünürken açıldı; Remote alanı `/home/accept/acctest-linux/edit.txt` ve kaydedilen `accepted change` satırı doğrulandı. Kanıt: `evidence/M10-relaunch.png`, `evidence/M10-persist-settings-open.png`, `evidence/M10-reconnected.png`, `evidence/M10-edit-reopened-confirmed.png`, `evidence/M10-shutdown.png`. |

## Yedi MANUAL_CHECKS

| MANUAL_CHECK | Sonuç | Gerekçe |
|---|---|---|
| launch | **PASS** | M01 açılış ve pencere resize kontrolü geçti. |
| connection | **PASS** | M02 bağlanma, kopma ve yeniden bağlanma geçti. |
| terminal | **PASS** | M03 terminal temel işlemleri geçti; A+ sonrasında `stty size` `33 146` değerinden `31 136` değerine değişti. |
| files | **PASS** | M04 transfer, M05 seçilmemiş satırın bağlam menüsü, M08 ve M10 dosyayı kapatıp yeniden açma/içerik doğrulamaları geçti. |
| jobs | **PASS** | Job 14 Completed oldu ve stdout doğrulandı. |
| plugins | **PASS** | Disable/enable ve lint sonucu doğrulandı; FLUENT001 uyarısı ve registry notu kaydedildi. |
| shutdown | **PASS** | M09 aktarım sırasında kapanma ve yeniden başlatma; M10 relaunch ve reconnect geçti. |

## Kayıtlar

- `M01.log`–`M10.log`: senaryo bazlı gözlemler.
- `evidence/`: GUI ekran görüntüleri; hedefli retestler için yeni kanıtlar eklendi, diğer kanıtlar korundu.
- `record/`: boş; recorder çalıştırılmadı.
