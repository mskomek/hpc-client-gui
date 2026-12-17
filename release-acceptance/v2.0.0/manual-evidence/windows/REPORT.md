# HPC Client GUI 2.0.0 — Kabul Raporu (Windows, candidate 7)

Paket SHA-256 doğrulandı: `20767e1a864ac000c0665a61b7fd8dcfc7a641a314f7e65ad3e701d951ca0533`.

## Senaryo sonuçları

- **M01 — PASS (launch):** Uygulama açıldı, karşılama penceresi kapatıldı, ana arayüz görüntülendi ve pencere küçültülüp büyütülünce düzen uyarlandı. Kanıt: `M01-launch.png`, `M01-ready.png`, `M01-restored.png`.
- **M02 — PASS (connection):** `accept-lab` profiliyle bağlanıldı, bağlantı kesilip yeniden kuruldu. Yeniden bağlantıdan sonra Dosyalar bölmesi `/home/accept` konumunda dolu liste gösterdi. Kanıt: `M02-connected.png`, `M02-disconnected.png`, `M02-reconnected-files.png`.
- **M03 — PASS (terminal):** `pwd` `/home/accept`, `hostname` `test-Virtual-Machine`; `sleep 30` Ctrl+C ile kesildi ve istem geri geldi. Terminal ölçüsü `34 159` iken A− sonrası `31 148` oldu. Ctrl+Shift+C ile seçilen terminal metni Bul alanına yapıştırıldı. Kanıt: `M03-pwd-output.png`, `M03-hostname.png`, `M03-interrupt.png`, `M03-stty-before2.png`, `M03-stty-after.png`, `M03-copy-retry.png`.
- **M04 — PASS (files):** `upload-a.txt` yüklendi ve `dl` klasörüne indirildi. Yerel asıl ve indirilen dosya SHA-256 değerleri eşleşti: `47B9235078770C1D04AAA597B4780DE11EF58EE9DE8B3E5004360A126B28FCC7`. Uzak kopya 31 B; Auto satır sonu dönüşümü beklendiği gibi. Kanıt: `M04-uploaded.png`, `M04-download-queued.png`; hash PowerShell çıktısında gözlendi.
- **M05 — PASS (files):** Yerel Back/Forward, çoklu seçim, çoklu yükleme, çakışmada Skip ve Overwrite, iki yönde sürükle bırak ve aktarım bölmesi ayıracı denendi. Uzak `upload-a.txt` 31 B olarak gözlendi; overwrite sonrasında değiştirilme zamanı güncellendi. Uzak→yerel sürüklemede `remote-1.txt` indirildi. Ayıraç yukarı sürüklenince aktarım alanı büyüdü. Kanıt: `M05-back.png`, `M05-forward.png`, `M05-multiselect.png`, `M05-conflict-skip.png`, `M05-overwrite-done.png`, `M05-drag-skip.png`, `M05-drag-download.png`, `M05-divider-y529.png`.
- **M06 — PASS (jobs):** Slurm işi 13 gönderildi ve en az 90 saniye beklendi. İş `COMPLETED`; StdOut ve Outputs Path `/home/accept/acctest-windows/hello-13.out`; çıktı `tick 1`…`tick 6` içerdi. Kanıt: `M06-submit.png`, `M06-refresh.png`, `M06-job-details.png`, `M06-output.png`.
- **M07 — PASS (plugins):** ANSYS Fluent Tools devre dışı bırakılıp yeniden etkinleştirildi. `sample.jou` Script Editor’da açıldı; lint sıfır hata ve bir `FLUENT001` uyarısı verdi. Araç `org.hpcclient.ansyslint` resmi kayıtlı araç listesinde bulunmadığı için bu sapma kaydedildi. Kanıt: `M07-disabled.png`, `M07-edit-click.png`, `M07-lint.png`.
- **M08 — PASS (files):** `edit.txt` sonuna `acceptance edit` eklendi, kaydedildi, kapatılıp yeniden açıldı. SSH `cat -A` ile kaydedilen metin doğrulandı. Kanıt: `M08-dirty.png`, `M08-saved.png`, `M08-reopen.png`.
- **M09 — PASS (shutdown):** 400 MB `big.bin` indirmesi görünür biçimde başlatıldı; uygulama transfer sırasında kapatıldı. Kapatma sırasında `big.bin.part` devam uyarısı çıktı. Sonrasında HPC Client süreci kalmadı; yerel klasörde 0 B `.part` vardı, tamamlanmış `big.bin` yoktu. Yeniden başlatma çalıştı. Kanıt: `M09-transfer-status.png`, `M09-closed-mid-transfer.png`, `M09-partial-skipped.png`, `M09-close-again.png`, `M09-relaunch-ready.png`.
- **M10 — PASS (launch, connection, terminal, files, shutdown):** Jobs & Outputs yenileme aralığı 75’ten 90 saniyeye ayarlandı, Apply edildi, uygulama yeniden başlatıldı ve ayarın kalıcı olduğu görüldü. Yeniden bağlantıdan sonra terminal açıldı ve `edit.txt` değişikliğiyle yeniden açıldı. Normal kapatma masaüstüne döndü ve süreç kalmadı. Kanıt: `M10-settings.png`, `M10-bottom.png`, `M10-persisted.png`, `M10-reconnected.png`, `M10-terminal.png`, `M10-edit-reopened.png`, `M10-normal-shutdown.png`.

## MANUAL_CHECKS

`launch` PASS (M01/M10); `connection` PASS (M02/M10); `terminal` PASS (M03/M10); `files` PASS (M04/M05/M08); `jobs` PASS (M06); `plugins` PASS (M07); `shutdown` PASS (M09/M10).

