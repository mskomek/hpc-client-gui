# Betik Düzenleyici

> English: [[Script-Editor]]

Uzak betikleri yerinde düzenleyin: açın, düzenleyin, geri kaydedin ve
gönderin — elle indirip yükleme döngüsü olmadan.

## Açma ve kaydetme

**Open**, **Remote:** yolundaki dosyayı yükler; dosya yöneticisinin **Edit** ve
**Edit in new window** eylemleri de aynı işi yapar. Aynı anda birkaç belge
sekmelerde açık olabilir. **Save** dosyayı geri yazar ve yazma başarısız olursa
hatayı bildirir.

## Gönderme

| Eylem | Etkisi |
|---|---|
| **Submit (sbatch)** | Geçerli dosyayı gönderir |
| **Save + Submit** | Önce kaydeder, sonra gönderir |
| **Save + Run** | Kaydeder, sonra betiği terminalde çalıştırır |

Düz bir kaydetmenin ardından düzenleyici hemen göndermeyi önerebilir. Başarılı
bir gönderim **iş kimliğini** bildirir; başarısızlık hesabı, bölümü, süreyi,
belleği ve betiğin yönergelerini denetlemeyi önerir ve hesabınız için geçersiz
bir QOS'u ayrıca belirtir.

## Kaydetmeden önce doğrulama

Bir Slurm betiğini kaydetmek önce onu denetler ve şunlar için uyarır:

- eksik shebang (örneğin `#!/bin/bash`)
- hiç `#SBATCH` yönergesi olmaması
- artakalan şablon yer tutucuları (`USERNAME`, `<partition>`)
- süre sınırı olmaması (`#SBATCH --time` veya `-t`)
- çıktı dosyası ayarlanmamış olması (`#SBATCH --output` veya `-o`)

Bunlar ret değil uyarıdır — yine de kaydetmek isteyip istemediğiniz sorulur.
Aksi hâlde dakikalar sonra başarısız olan bir iş ya da süre sınırı
belirtilmediği için bölümün azami süresine kadar çalışan bir iş olarak yüzeye
çıkacak hataları yakalarlar.

**Lint**, aynı denetimi istediğinizde çalıştırır ve ya belirgin bir sorun
bulunmadığını ya da bulduklarını bildirir. Önce bir hedef yol gerektirir.

## Bul ve değiştir

**Find** ile **Find next**, **Replace** ile **Replace** ve **Replace all**.

## Klavye kısayolları

Kısayollar etkin belge sekmesinde geçerlidir.

| Kısayol | Eylem |
|---|---|
| `Ctrl+S` | Etkin dosyayı kaydet |
| `Ctrl+Shift+S` | Etkin Slurm dosyasını kaydet ve gönder |
| `Ctrl+Z` | Geri al |
| `Ctrl+Y` | Yinele |
| `Ctrl+X` | Kes |
| `Ctrl+C` | Kopyala |
| `Ctrl+V` | Yapıştır |
| `Ctrl+A` | Tüm metni seç |
| `Ctrl+F` | Etkin dosyada metin ara |
| `F3` | Sonraki eşleşmeyi bul |
| `Ctrl+O` | Uzak yol alanına odaklan; açmak için Enter'a bas |
| `Ctrl+W` | Etkin belge sekmesini kapat |
| `Ctrl+Tab` | Sonraki belge sekmesine geç |
| `Ctrl+Shift+Tab` | Önceki belge sekmesine geç |
| `Page Up` / `Page Down` | Bir ekran yukarı/aşağı git |
| `End` | Dosyanın sonuna git |

## Şablondan başlama

Dosya yöneticisi **Core**, **CPU**, **GPU** veya **MPI** şablonundan yeni bir
Slurm betiği oluşturup burada açabilir. Bkz.
[[İş Betiği Şablonları|Job-Script-Templates-TR]].

## Komut satırından düzenleme

```bash
hpc-client-gui --profile mycluster edit /scratch/$USER/job.sh
```

Bu, dosyayı indirir, yerel düzenleyicinizde açar (`--editor`, öntanımlı olarak
`TRUBA_EDITOR` ve sonra `EDITOR`) ve işiniz bitince geri yükler. `--verify`,
yüklemeden sonra SHA-256 değerini denetler.

## Ekran görüntüleriyle adımlar

### Windows

1. פעולות bağlamı uzak analysis.py
   ![פעולות bağlamı uzak analysis.py](assets/windows/42-editor-context.png)

2. Betik Düzenleyici uzak analysis.py dosyasını açıyor
   ![Betik Düzenleyici uzak analysis.py dosyasını açıyor](assets/windows/43-editor-analysis.png)

3. Düzenleyicide rehber yorumu ekleyin
   ![Düzenleyicide rehber yorumu ekleyin](assets/windows/44-editor-edited.png)

4. Uzak analysis.py kaydedildi
   ![Uzak analysis.py kaydedildi](assets/windows/45-editor-saved.png)

5. Şablondan Yeni Fluent Slurm Batch şablonunu gösteriyor
   ![Şablondan Yeni Fluent Slurm Batch şablonunu gösteriyor](assets/windows/46-template-menu.png)

6. Lint denetimi belirgin sorun bulmuyor
   ![Lint denetimi belirgin sorun bulmuyor](assets/windows/47-editor-lint.png)

### Ubuntu (Linux)

1. Betik Düzenleyici kontrolleri ve boş başlangıç sekmesi
   ![Betik Düzenleyici kontrolleri ve boş başlangıç sekmesi](assets/linux/24-script-editor.png)

2. Script Editor'de yüklenmiş analysis.py
   ![Script Editor'de yüklenmiş analysis.py](assets/linux/28-analysis-loaded.png)

3. Script Editor'de analysis.py düzenleme
   ![Script Editor'de analysis.py düzenleme](assets/linux/29-analysis-edited.png)

4. Düzenlenen uzak betiği kaydetme
   ![Düzenlenen uzak betiği kaydetme](assets/linux/30-analysis-saved.png)

5. Şablondan Yeni iletişim kutusu
   ![Şablondan Yeni iletişim kutusu](assets/linux/31-new-template-options.png)

6. Lint belirgin sorun olmadan geçti
   ![Lint belirgin sorun olmadan geçti](assets/linux/32-lint-results.png)

## Ayrıca bkz.

[[Slurm İşleri|Slurm-Jobs-TR]] · [[Uzak Dosya Yöneticisi|Remote-File-Manager-TR]] · [[İş Betiği Şablonları|Job-Script-Templates-TR]]
