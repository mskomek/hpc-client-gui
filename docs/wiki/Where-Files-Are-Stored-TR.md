# Dosyaların Saklandığı Yerler

> English: [[Where-Files-Are-Stored]]

Uygulama kullanıcı verisini Windows ve Linux paketlerinin dışında tutar; bu
nedenle uygulama dosyalarını yenilemek profilleri veya tercihleri silmez.

| Veri | Windows | Linux | macOS |
|---|---|---|---|
| Yapılandırma, profiller, ana makine anahtarları, geçmiş, eklenti verileri | `C:\Users\<siz>\.truba_slurm_gui\` | `~/.truba_slurm_gui/` | `~/Library/Application Support/HPC Client GUI/` |
| Uygulama logları | `C:\Users\<siz>\.truba_slurm_gui\` | `~/.truba_slurm_gui/` | `~/Library/Logs/HPC Client GUI/` |
| Eklentiler ve registry önbelleği | Veri klasöründe `plugins/` ve `plugins/cache/` | aynı | Application Support altında aynı klasörler |
| Profil ve uygulama ayarları | Veri klasöründe `config.json` | aynı | aynı |
| Çökme kaydı ve sonraki açılış bayrağı | Log klasöründe `crash.log`; `crash_flag.json` işlenmemiş çökmeyi işaretler | aynı | aynı |
| Diğer yerel durum | Veri klasöründe `language.json`, `known_hosts`, geçmiş dosyaları ve `transfer_journal.jsonl` | aynı | aynı |
| Windows yardımcı dosyaları | Veri klasöründe `third_party/` | — | X11 sistem bileşenleri uygulama dışında yönetilir |
| İndirilen güncelleme paketleri ve yardımcı durumu | Veri klasöründe `updates/` | aynı | aynı |

Bu klasörü açmak için **Help → Send Logs / Diagnostics** yolunu izleyin ve
Günlükler sekmesinde **Open Folder** seçin. **Copy Path** tam `app.log` yolunu
panoya kopyalar. `.truba_slurm_gui` adı geriye dönük uyumluluk için korunmuştur. macOS'ta ilk
kullanımda bu eski klasördeki tanınan dosyalar Application Support'a
kopyalanabilir; eski klasör silinmez. POSIX sistemlerde uygulama veri klasörü
izinlerini geçerli kullanıcıyla sınırlar.

Kaydedilmiş bağlantı parolaları platforma göre tutulur: macOS Keychain parolayı
saklar, `config.json` dosyasında opak başvurusu bulunur; Windows profilde DPAPI
ile korunan bir değer saklar; Linux profilde uygulama tarafından şifrelenen
değeri tutar ve gerektiğinde ana parola ister. Profile düz metin parola
yazılmaz. Tek bağlantı için yazılan parolalar geçicidir. SSH özel anahtarları
seçtiğiniz yolda dosya olarak kalır; uygulama özel anahtarı profile kopyalamaz.
Ayrıntılar için [[Veri ve Gizlilik|Data-and-Privacy-TR]] ve
[[Güvenlik Modeli|Security-Model-TR]] sayfalarına bakın.

## Taşınabilir ve kaynak kullanımı

Windows ZIP'i uygulama klasörü olarak taşınabilir; ancak kullanıcı verisi
yukarıdaki kullanıcıya özel konumda kalır. Linux AppImage da aynı konumu
kullanır. Kaynak checkout'ı `HPC_GUI_CONFIG_ROOT` farklı bir geçici veri kökü
olarak ayarlanmadıkça aynı konumları kullanır.

## Tüm verileri kaldırma

Uygulamadan çıkın, saklamak istediğiniz verileri yedekleyin, ardından tabloda
işletim sisteminize uyan uygulama verisi ve log klasörlerini silin. Bu işlem
yapılandırmayı, profilleri, güvenilen ana makine anahtarlarını, eklentileri,
önbellekleri ve yerel logları kaldırır.

## Ekran görüntüleriyle adımlar

### Windows

1. Uygulama veri klasöründe günlükler, ayarlar, eklentiler ve X11 verileri var
   ![Uygulama veri klasöründe günlükler, ayarlar, eklentiler ve X11 verileri var](assets/windows/109-user-data-folder.png)

### Ubuntu (Linux)

1. Ayarlar, günlükler ve eklentilerle uygulama veri klasörü
   ![Ayarlar, günlükler ve eklentilerle uygulama veri klasörü](assets/linux/99-app-data-folder.png)

## Ayrıca bakın

[[Yükseltme ve Kaldırma|Upgrading-and-Uninstalling-TR]] · [[Loglar ve Tanılama|Logs-and-Diagnostics-TR]] · [[Eklentiler|Plugins-TR]]
