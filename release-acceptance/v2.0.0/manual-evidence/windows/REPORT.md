# Windows M01–M10 Acceptance Report (candidate 6)

Sonuçlar gözlemlenebildiği ölçüde kaydedilmiştir. Paket SHA-256: `9d5cd38578b13de13b1b0671f104fc6e0c8953ea9968142718f623c8b1ef9b16` (eşleşti).

- **M01 PASS** — Uygulama normal kullanıcı olarak açıldı, Welcome kapatıldı, pencere geri boyutlandı ve yerleşim uyarlandı. Kanıt: `M01-launch.png`, `M01-resize-final.png`.
- **M02 PASS** — `accept-lab` profiliyle bağlantı, kopma ve yeniden bağlanma yapıldı; yeniden bağlantı sonrası Files uzak bölmesi `/home/accept` içinde liste gösterdi ve test klasörüne gidildi. Kanıt: `M02-connected.png`, `M02-disconnect.png`, `M02-reconnect-files.png`, `M02-testdir.png`.
- **M03 PASS** — Terminalde `pwd` → `/home/accept`, `hostname` → `test-Virtual-Machine`; `sleep 30` Ctrl+C ile kesildi; seçili metin Find alanına kopyalandı; `stty size` 31 148'den 34 159'a değişti. Kanıt: `M03-pwd.png`, `M03-hostname.png`, `M03-interrupt.png`, `M03-copy.png`, `M03-size-after.png`, `M03-size-changed.png`.
- **M04 PASS** — `upload-a.txt` yüklendi (uzakta 31 B), `dl` klasörüne indirildi (33 B). Yerel özgün ve indirilen SHA-256 eşleşti: `47B9235078770C1D04AAA597B4780DE11EF58EE9DE8B3E5004360A126B28FCC7`. Kanıt: `M04-upload-complete.png`, `M04-downloaded.png`.
- **M05 PASS** — Yerel gezinme, iki dosyalı upload planı, Skip ve Overwrite çatışma akışları doğrulandı; Skip sonrası uzak boyut 31 B kaldı, overwrite sonrası SSH `stat` 31 B ve mtime `1797468128` gösterdi. Yerelden uzağa `drag-c4.txt`, uzaktan yerele `remote-1.txt` sürükle-bırak tamamlandı. Transfers ayıracı yukarı sürüklenerek panel büyütüldü. Kanıt: `M05-back-forward.png`, `M05-multi-plan.png`, `M05-skip.png`, `M05-overwrite-conflict.png`, `M05-overwrite-complete.png`, `M05-drag-lr-complete.png`, `M05-drag-rl.png`, `M05-divider-before.png`, `M05-divider-after.png`.
- **M06 PASS** — Slurm job 11 gönderildi; Details StdOut `/home/accept/acctest-windows/hello-11.out`; 90 saniyeden fazla beklendi ve çıktı `tick 1`–`tick 6`, durum Completed olarak gözlendi. Kanıt: `M06-submit.png`, `M06-job11-details.png`, `M06-completed.png`.
- **M07 PASS** — ANSYS Fluent Tools kurulu görüldü, disable/enable turu yapıldı; `sample.jou` lint sonucu 0 hata ve FLUENT001 uyarısı. Resmî registry sapması görev talimatında belirtildi. Kanıt: `M07-manager.png`, `M07-disabled.png`, `M07-enabled.png`, `M07-lint-result.png`.
- **M08 PASS** — Uzak `edit.txt` açıldı, `acceptance edit` satırı eklendi/kaydedildi ve SSH `cat -A` ile doğrulandı; tekrar açıldığında içerik mevcuttu. Kanıt: `M08-edit-open.png`, `M08-saved.png`, `M08-closed-editor.png`, `M10-edit-reopened.png`.
- **M09 PASS** — 400 MB `big.bin` indirmesi sırasında uygulama kapatıldı; app süreci ve nihai dosya yoktu, yalnızca 285212672 baytlık `.part` kaldı (bilinen davranış). Yeniden başlatma başarılı. Kanıt: `M09-transfer-started.png`, `M09-closed-midtransfer.png`, `M09-relaunch.png`.
- **M10 PASS** — Jobs & Outputs yenileme aralığı 60'tan 75 saniyeye ayarlanıp uygulandı; uygulama yeniden başlatıldıktan sonra 75 olarak kaldı. Bağlantı, terminal ve `edit.txt` yeniden açma doğrulandı. Kanıt: `M10-settings.png`, `M10-settings-updated.png`, `M10-applied.png`, `M10-persisted.png`, `M10-reconnected.png`, `M10-edit-reopened.png`.

## Yedi MANUAL_CHECKS

`launch`, `connection`, `terminal`, `files`, `jobs`, `plugins`, `shutdown`: **PASS** (yukarıdaki senaryo kanıtları).

`M07` sonucu 0 hata / 1 FLUENT001 uyarısıdır; `M09` testinde `.part` kalıntısı gözlendi.
