# HPC Client GUI 2.0.1 — Windows manuel kabul raporu

**Aday:** candidate 2 (run-201)  
**Platform:** Windows 11, kullanıcı `home`, Türkçe UI  
**Paket SHA-256:** `b0f00651ac83cfa98de066ddec82ef9e8193f2ddae650baf23e4c45f1660aacc` (beklenenle eşleşti)  
**Uzak test dizini:** `/home/accept/acctest-windows`  
**Yürütme:** Agent tarafından gerçek GUI üzerinde gerçekleştirilmiştir.  
**Sonuç:** M01–M10 ve yedi MANUAL_CHECKS PASS.

## Başlangıç kurulumu

Uzak test dizini yalnızca yönergede belirtilen reset betiğiyle sıfırlandı. `accept-lab` profili GUI ile oluşturuldu (`accept@192.168.77.10`, test key dosya yolu `C:\accept\app_test`). Plugin Manager Online görünümünden ANSYS Fluent Tools 0.3.0 kuruldu ve etkin bırakıldı. Recorder çalıştırılmadı; acceptance record oluşturulmadı.

## Senaryo sonuçları

| Senaryo | Sonuç | Eylem ve gözlem | Günlük / kanıt |
|---|---|---|---|
| M01 | PASS | 2.0.1 ana pencere hatasız açıldı, Welcome kapatıldı; restore/resize ile yerleşim adaptasyonu görüldü. | `M01.log`; `M01-launch.png`, `M01-restored.png` |
| M02 | PASS | Disconnect/reconnect sonrası Files uzak paneli `/home/accept` dizin girdileriyle dolu açıldı. | `M02.log`; `M02-disconnected.png`, `M02-reconnected.png`, `M02-home-listing.png` |
| M03 | PASS | `pwd` `/home/accept`, hostname `test-Virtual-Machine`; sleep Ctrl+C ile kesildi; stty 30 148→29 139; Find'e kopyalanan metin görüldü. | `M03.log`; terminal PNG'leri |
| M04 | PASS | `upload-a.txt` Binary transfer ile upload/download; yerel özgün, remote ve indirilen SHA-256 eşit. 33 B. Hash `B49287F4CE25712D676C2E9C666DA3DD17339243511B01A7ED2060AD3C221D82` (SSH çıktısı küçük harf). | `M04.log`; M04 transfer PNG'leri |
| M05 | PASS | Back/Forward; çoklu upload; Skip ve Overwrite; iki yön drag-drop; divider drag. upload-b SSH stat 33 B, mtime `1797521893`→`1797521926`; transfer count 8→10. | `M05.log`; M05 navigation, conflict, drag ve divider PNG'leri |
| M06 | PASS | job `16`; StdOut ve Outputs Path `/home/accept/acctest-windows/hello-16.out`; 90+ saniye sonra `COMPLETED`; çıktı tick 1–6. | `M06.log`; `M06-job-details.png`, `M06-outputs-tab.png`, `M06-jobs-completed.png`, `M06-completed.png` |
| M07 | PASS | Fluent Tools disable/enable; `sample.jou` lint: 0 error, 1 FLUENT001 warning. | `M07.log`; plugin ve lint PNG'leri |
| M08 | PASS | Remote `edit.txt` düzenlendi, kaydedildi, kapatılıp tekrar açıldı; SSH `cat -A` yeni satırı doğruladı. | `M08.log`; editor PNG'leri |
| M09 | PASS | 400 MB indirme 104 MB iken uygulama kapatıldı; süreç kalmadı, final `big.bin` oluşmadı. `big.bin.part` 208103808 B kaldı; relaunch başarılı. | `M09.log`; transfer/exit/relaunch PNG'leri |
| M10 | PASS | Refresh 15→16 spin ile ayarlandı, Apply/Close; relaunch sonrası 16 kaldı. Reconnect, terminal ve edit.txt reopen başarılı. | `M10.log`; M10 Settings/relaunch PNG'leri |

## Yedi MANUAL_CHECKS

| Kontrol | Sonuç | Dayanak |
|---|---|---|
| launch | PASS | M01 açılış ve resize |
| connection | PASS | M02 reconnect ve `/home/accept` liste görünümü |
| terminal | PASS | M03 komut, kesme, copy ve boyut; M10 reconnect terminali |
| files | PASS | M04 hash; M05 navigasyon, transfers/conflicts/drags/divider; M08 editor/save/reopen |
| jobs | PASS | M06 job 16, beklenen output yolu ve ticks |
| plugins | PASS | M07 disable/enable ve lint |
| shutdown | PASS | M09 transfer ortasında exit, süreç yok ve relaunch; M10 quit/relaunch |

## Notlar

- M04'te Auto, Windows CRLF'yi Linux'ta dönüştürebildiğinden hash eşitliği Binary ile sağlandı.
- M07 FLUENT001 uyarısı beklenen `org.hpcclient.ansyslint` allowlisted executable'ının resmi registry'de bulunmadığı sapmayla raporlandı; detay penceresinde `org.hpcclient.fluent / 0.3.0` gösterildi.
- M09'da tamamlanmış `big.bin` yoktu; bilinen `.part` artığı kaldı.
- Lab accounting kapalı olduğundan `sacct` kullanılmadı; GUI Jobs/Outputs kullanıldı.
- Recorder çalıştırılmadı ve acceptance record oluşturulmadı.

Ayrıntılı gözlemler `M01.log`–`M10.log`, PNG kanıtları `evidence\` altındadır.

