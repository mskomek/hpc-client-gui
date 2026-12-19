# Arayüz Dili ve i18n

> English: [[Interface-Language-and-i18n]]

Uygulama **Türkçe** ve **İngilizce** olarak gelir. İkisi de eksiksizdir:
kullanıcıya görünen her metin her iki dilde bulunur ve bu bozulursa CI
başarısız olur.

## Dil seçme

Ana menüden **Language → English** veya **Language → Türkçe** seçin. Seçim
hemen etkili olur; açık pencereler yeniden başlatma gerektirmeden çevrilir.

Seçiminiz `~/.truba_slurm_gui/language.json` dosyasında saklanır ve bir sonraki
açılışta yeniden kullanılır. Henüz bir şey saklanmamışken, ilk çalıştırmada
uygulama işletim sisteminizin yerel ayarını izler: Türkçe bir yerel ayar
Türkçe, diğerleri İngilizce verir.

Dil dosyası yazılamazsa uygulama başarısız olmak yerine bu oturumda seçilen
dille çalışmayı sürdürür — yalnızca seçim anımsanmaz.

## Metinler nerede

Çeviriler `src/hpc_gui/i18n/tr.json` ve `src/hpc_gui/i18n/en.json`
dosyalarındaki JSON kataloglarıdır ve noktalı adlarla anahtarlanır
(`settings.dialog_title`, `transfer.conflict_overwrite`). Kod metin gömmek
yerine anahtar arar; dili çalışma zamanında değiştirebilmeyi mümkün kılan
budur.

## Neler çevrilmez

Komutlar, bayraklar, dosya yolları, çıkış kodları ve tanımlayıcılar her iki
dilde de olduğu gibi kalır — `sbatch` her yerde `sbatch`'tir. Kümeden gelen
çıktı (Slurm iletileri, kabuk çıktısı, uzak hatalar) kümenin ürettiği dilde
gelir ve değiştirilmeden gösterilir.

Buna komut satırı arayüzü de dâhildir: yardım metni, seçenek adları ve hata
iletileri İngilizcedir ve otomasyonun dayanması gereken sözleşme çıkış
kodlarıdır. Bkz. [[CLI Kılavuzu|CLI-Guide-TR]].

## Katkı verenler için

Türkçe ve İngilizce kaynaklar **birlikte** güncellenir.
`scripts/check_i18n.py` engelleyici bir CI kapısıdır ve şunlarda başarısız
olur:

- bir katalogda olup diğerinde bulunmayan bir anahtar,
- katalog anahtarı yerine arayüz kodunda sabit kodlanmış kullanıcı metni,
- her iki katalogda da bulunmayan bir çeviri anahtarına yapılan referans.

Yalnızca İngilizce bir metin eklemek CI'ı kırar. Bkz.
[[Katkıda Bulunma|Contributing-TR]] ve [[Test ve CI|Testing-and-CI-TR]].

Aynı kural bu wiki için de geçerlidir: her İngilizce sayfanın bir Türkçe
karşılığı vardır ve bunu `scripts/check_wiki.py` denetler.

## Ek diller

Bugün yalnızca Türkçe ve İngilizce desteklenir. Başka bir dil eklemek, tam
anahtar kapsamına sahip yeni bir katalog ve çevrilmiş bir wiki aynası
gerektirir — bir yapılandırma değişikliği değil, önemli bir katkıdır.

## Ekran görüntüleriyle adımlar

### Windows

1. Dil menüsü English ve Türkçe seçenekleri sunuyor
   ![Dil menüsü English ve Türkçe seçenekleri sunuyor](assets/windows/95-language-menu.png)

2. Türkçe ana pencere
   ![Türkçe ana pencere](assets/windows/96-main-tr.png)

3. Türkçe Dosyalar sekmesi
   ![Türkçe Dosyalar sekmesi](assets/windows/97-files-tr.png)

4. Türkçe İşler sekmesi
   ![Türkçe İşler sekmesi](assets/windows/98-jobs-tr.png)

5. Türkçe Terminal sekmesi
   ![Türkçe Terminal sekmesi](assets/windows/99-terminal-tr.png)

6. Türkçe bağlantı profili düzenleyicisi
   ![Türkçe bağlantı profili düzenleyicisi](assets/windows/100-profile-tr.png)

7. Türkçe Ayarlar iletişim kutusu
   ![Türkçe Ayarlar iletişim kutusu](assets/windows/103-settings-tr.png)

8. Türkçe Eklenti Yöneticisi
   ![Türkçe Eklenti Yöneticisi](assets/windows/105-plugin-manager-tr.png)

### Ubuntu (Linux)

1. Türkçe ana pencere
   ![Türkçe ana pencere](assets/linux/108-main-window-tr.png)

2. Türkçe bağlantı profili iletişim kutusu
   ![Türkçe bağlantı profili iletişim kutusu](assets/linux/109-connection-profile-dialog-tr.png)

3. Türkçe Dosyalar sekmesi
   ![Türkçe Dosyalar sekmesi](assets/linux/110-files-tr.png)

4. Türkçe İşler görünümü
   ![Türkçe İşler görünümü](assets/linux/111-jobs-tr.png)

5. Türkçe Terminal kontrolleri
   ![Türkçe Terminal kontrolleri](assets/linux/112-terminal-tr.png)

6. Türkçe Ayarlar ilk ekranı
   ![Türkçe Ayarlar ilk ekranı](assets/linux/113-settings-tr.png)

7. Türkçe Eklenti Yöneticisi
   ![Türkçe Eklenti Yöneticisi](assets/linux/114-plugin-manager-tr.png)

8. Türkçe X11 kurulum kılavuzu
   ![Türkçe X11 kurulum kılavuzu](assets/linux/115-x11-setup-dialog-tr.png)

## Ayrıca bkz.

[[Ayarlar Referansı|Settings-Reference-TR]] · [[Katkıda Bulunma|Contributing-TR]] · [[Sözlük|Glossary-TR]]
