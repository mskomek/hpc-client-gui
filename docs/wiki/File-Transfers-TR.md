# Dosya Aktarımları

> English: [[File-Transfers]]

Yüklemeler ve indirmeler kendi görünümü olan bir kuyruk üzerinden ilerler;
böylece uzun bir aktarım arayüzün geri kalanını asla bloke etmez.

## Aktarımı başlatma

**Upload selected** ve **Download selected** geçerli seçim üzerinde çalışır;
sürükle bırak ve panonun yapıştırma eylemleri de aynı işi yapar. Hiçbir şey
seçili değilse uygulama sessiz kalmak yerine bunu söyler.

## Aktarım türü

**Transfer type**; **Auto**, **Binary** veya **ASCII** olabilir ve panel
kullanılan etkin kipi gösterir. Öntanım Ayarlar'dan belirlenir — bkz.
[[Ayarlar Referansı|Settings-Reference-TR]].

**Varsayılan Auto'dur.** Tanınan metin uzantılı dosyalar (`.txt`, `.csv`,
`.json`, `.py`, `.sh`, `.sbatch`, `.md`, `.xml`, `.yaml`, `.toml` gibi) UTF-8
metin sayılır: yüklemede uzak tarafta satır sonları LF'ye çevrilir, indirmede
yerel işletim sisteminin satır sonuna dönüştürülür. Diğer dosyalarda Binary
modu kullanılır. ASCII bu metin dönüşümünü açıkça ister ve ikili içerik olarak
algılanan dosyaları reddeder. Binary aktarım baytları korur. Baytların birebir
aynı olması veya hash karşılaştırması gerekiyorsa Binary seçin; Auto/ASCII satır
sonlarını dönüştürebileceği için yerel ve uzak SHA-256 değerleri farklı olabilir.

## Aktarım görünümü

Dört sekme: **Queue**, **Transfers** (etkin), **Failed** ve **Completed**.

Denetimler:

| Denetim | Etkisi |
|---|---|
| **Process Queue** | Kuyruğu işlemeye başlar |
| **Stop** | Geçerli aktarım bittikten sonra durur |
| **Cancel** / **Cancel all** | Geçerli aktarımı veya hepsini iptal eder |
| **Stop and remove all** | Durdurur ve kuyruğu temizler |
| **Retry failed** / **Retry selected** | Başarısızları yeniden kuyruğa alır |
| **Remove selected** | Girdileri kuyruktan çıkarır |
| **Clear queued** / **Clear failed** / **Clear completed** | Listeleri toparlar |
| **Set Priority** | Highest, High, Normal, Low veya Lowest |

İlerleme; çalışan öğeyi, aktarılan ve toplam bayt sayısını, anlık hızı ve
tahmini kalan süreyi gösterir. Geçerli aktarımdan sonra durma ile iptal
etmenin ikisi de ayrı ayrı bildirilir; böylece hangisinin gerçekleştiğini
bilirsiniz.

## Paralellik

Yapılandırılan paralel aktarım sınırı görünümde gösterilir. Paralel yüklemeler
ve indirmeler yalıtılmış kanallar kullanır; diğer dosya işlemleri sıralı
kalır. Bir profil genel sınırı geçersiz kılabilir — bkz.
[[Bağlantı ve Profiller|Connecting-and-Profiles-TR]].

## Yükleme planı onayı

Etkinleştirildiğinde bir yükleme önce planını gösterir: her girdi için
**Operation** (**Upload**, **Create folder**, **Delete existing**), **Source**
ve **Destination**. **Start transfer** devam ettirir; **Don't ask again**
onayı kapatır.

Bir aktarımın bir şeyi sileceğini yapmadan önce görebileceğiniz son nokta
budur.

## Çakışmalar

Hedef dosya zaten varsa çakışma iletişim kutusu her iki dosyayı boyut ve
değişiklik zamanıyla gösterir ve şunları sunar:

| Eylem | Etkisi |
|---|---|
| **Overwrite** | Koşulsuz değiştirir |
| **Overwrite if source newer** | Yalnızca kaynak daha yeniyse değiştirir |
| **Overwrite if different size** | Yalnızca boyutlar farklıysa değiştirir |
| **Overwrite if different size or source newer** | Yukarıdakilerden biri |
| **Resume** | Kesilen aktarımı sürdürür |
| **Rename** | İkisini de saklar |
| **Skip** | Hedefe dokunmaz |

Seçim **Always use this action** ile anımsanabilir; **Apply to current queue
only** veya **Apply only to downloads** ile kapsamı daraltılabilir.

## Sürdürme

**Resume**, kesilen bir aktarımı baştan başlatmak yerine sürdürür; güvenilmez
bağlantılardaki büyük dosyalarda bu önemlidir. Aktarım durumu yerelde günlüğe
yazıldığı için sürdürme, uygulamanın yeniden başlatılmasından sonra da
geçerlidir.

## Bütünlüğü doğrulama

**Verify transfers with SHA-256 after completion** etkinken bir aktarım
başarılı sayılmadan önce kaynak ve hedef sağlama toplamları karşılaştırılır.
Komut satırındaki karşılığı `--verify` seçeneğidir:

```bash
hpc-client-gui --profile mycluster files download /scratch/$USER/out.csv ./out.csv --verify
hpc-client-gui --profile mycluster files upload ./inputs /scratch/$USER/inputs --recursive --if-exists resume
```

`--if-exists`; `overwrite`, `skip`, `rename` veya `resume` alır. Bkz.
[[CLI Kılavuzu|CLI-Guide-TR]].

## Hızı ölçme

**Run remote transfer speed test**, uzak arka uçta yapılandırılan boyutta
geçici bir dosyayı yükler ve indirir, doğrular, siler ve yükleme ile indirme
hızlarını bildirir. Bu bir tahmin değil, kümenize karşı gerçek bir
gidiş-dönüştür.

## Kuyruk bittiğinde

Kuyruk boşaldığında bir eylem çalışabilir: hiçbiri, bildirim balonu, dikkat
isteme, ses, bir komut, uygulamayı kapatma (bir kerelik veya kalıcı) ya da bir
kerelik sistem yeniden başlatma, kapatma veya askıya alma.

Bir kerelik seçenekler yalnızca bir sonraki tamamlanmaya uygulanır — gece
boyunca sürecek bir aktarım için, sonrasında ne olacağını kalıcı olarak
değiştirmeden kullanışlıdır.

## Ekran görüntüleriyle adımlar

### Windows

1. Yerel Belgeler klasöründe örnek yükleme klasörü var
   ![Yerel Belgeler klasöründe örnek yükleme klasörü var](assets/windows/26-local-upload-source.png)

2. Yerel örnek metin dosyası yükleme için seçildi
   ![Yerel örnek metin dosyası yükleme için seçildi](assets/windows/27-local-upload-file.png)

3. Yükleme planı proje dizinini hedefliyor
   ![Yükleme planı proje dizinini hedefliyor](assets/windows/28-upload-file-completed.png)

4. Aktarım listesi yüklemenin tamamlandığını gösteriyor
   ![Aktarım listesi yüklemenin tamamlandığını gösteriyor](assets/windows/29-upload-file-completed.png)

5. Yerel yükleme klasörü seçildi
   ![Yerel yükleme klasörü seçildi](assets/windows/30-upload-folder-source.png)

6. Klasör yükleme dizin oluşturma ve dosya aktarımını planlıyor
   ![Klasör yükleme dizin oluşturma ve dosya aktarımını planlıyor](assets/windows/31-upload-folder-plan.png)

7. Klasör yüklemesi tamamlandı
   ![Klasör yüklemesi tamamlandı](assets/windows/32-upload-folder-completed.png)

8. Auto, Binary ve ASCII aktarım türleri
   ![Auto, Binary ve ASCII aktarım türleri](assets/windows/33-transfer-type-menu.png)

9. İndirilen dosya yerel Belgeler klasöründe görünüyor
   ![İndirilen dosya yerel Belgeler klasöründe görünüyor](assets/windows/34-download-plan.png)

### Ubuntu (Linux)

1. Yerel yükleme dosyası ve klasörü hazır
   ![Yerel yükleme dosyası ve klasörü hazır](assets/linux/47-transfer-local-files.png)

2. Yükleme planını onayla
   ![Yükleme planını onayla](assets/linux/48-upload-plan.png)

3. Dosya yüklemesi tamamlandı
   ![Dosya yüklemesi tamamlandı](assets/linux/49-transfer-completed.png)

4. Klasör yükleme planında klasör oluşturma adımı
   ![Klasör yükleme planında klasör oluşturma adımı](assets/linux/50-upload-folder-plan.png)

5. Auto, Binary ve ASCII aktarım türleri
   ![Auto, Binary ve ASCII aktarım türleri](assets/linux/51-transfer-type-menu.png)

6. Uzak dosya Tamamlandı durumuyla indirildi
   ![Uzak dosya Tamamlandı durumuyla indirildi](assets/linux/118-download-completed-tranfer.png)

## Ayrıca bkz.

[[Uzak Dosya Yöneticisi|Remote-File-Manager-TR]] · [[Ayarlar Referansı|Settings-Reference-TR]] · [[Sorun Giderme|Troubleshooting-TR]]
