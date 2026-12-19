# İndirme ve Doğrulama

> English: [[Downloads-and-Verification]]

[v2.0.2 sürüm sayfasında](https://github.com/mskomek/hpc-client-gui/releases/tag/v2.0.2)
Windows, Linux ve macOS dosyalarını ve bunların `.sha256` yan dosyalarını bulabilirsiniz. İşletim sisteminiz ve işlemciniz için uygun dosyayı seçin:

| Platform | Dosya |
|---|---|
| Windows x64 | `hpc-client-gui_windows_onedir.zip` |
| Linux x86_64 | `hpc-client-gui-2.0.2-x86_64.AppImage` |
| macOS Apple Silicon | `hpc-client-gui_macos_arm64.dmg` |
| macOS Intel | `hpc-client-gui_macos_x86_64.dmg` |

Her uygulama dosyasının `.sha256` yan dosyası vardır. Aynı sürüm sayfasından
iki dosyayı da indirin ve açmadan önce doğrulayın:

```powershell
Get-FileHash .\hpc-client-gui_windows_onedir.zip -Algorithm SHA256
```

Yazdırılan hash'i ZIP dosyasının `.sha256` içindeki değerle karşılaştırın.
Linux veya macOS'ta uygun komut:

```bash
sha256sum -c hpc-client-gui-2.0.2-x86_64.AppImage.sha256
```

macOS yan dosyalarını `shasum -a 256 -c <dosya-adı>.sha256` ile doğrulayın.
Yan dosyadaki beklenen ad indirilen dosyayla eşleşmezse digest'i elle
karşılaştırın. Eşleşen digest aktarım veya dosya bütünlüğü hatalarını bulur;
kaynağı ve imza durumunu değerlendirmek için sürüm provenance ve güvenlik
metadata dosyalarını da inceleyin.

Diğer sürüm dosyaları arasında `MANIFEST.json` (dosya listesi ve hash'ler),
`SBOM.cdx.json` (yazılım bileşen listesi), `UPDATE_METADATA.json`,
`RELEASE_SECURITY.json`, sürüm notları, changelog, lisanslar ve smoke raporları
bulunur. macOS imza durumu için sürüm sayfasındaki güvenlik metadata dosyasına bakın. Checksum bir DMG'yi
Apple imzalı yapmaz. Bkz. [[macOS kurulumu|Installation-macOS-TR]].

## Ekran görüntüleriyle adımlar

### Windows

1. En güncel sürüm başlığı ve sürüm notları
   ![En güncel sürüm başlığı ve sürüm notları](assets/windows/03-release-header.png)

2. GitHub sürüm sayfası ve açılmış Varlıklar listesi
   ![GitHub sürüm sayfası ve açılmış Varlıklar listesi](assets/windows/01-release-assets.png)

3. Sürümden Windows paketi indirildi
   ![Sürümden Windows paketi indirildi](assets/windows/04-download-windows.png)

4. SHA-256 dosyası indirildi
   ![SHA-256 dosyası indirildi](assets/windows/05-download-sha256.png)

5. PowerShell SHA-256 denetimi sürüm dosyasıyla eşleşiyor
   ![PowerShell SHA-256 denetimi sürüm dosyasıyla eşleşiyor](assets/windows/06-checksum-evidence.png)

### Ubuntu (Linux)

1. Resmi GitHub en son sürüm sayfası
   ![Resmi GitHub en son sürüm sayfası](assets/linux/100-release-latest-page.png)

2. Ubuntu AppImage için genişletilmiş sürüm varlıkları
   ![Ubuntu AppImage için genişletilmiş sürüm varlıkları](assets/linux/101-release-assets-list.png)

3. chmod ve sağlama toplamı doğrulaması başarılı
   ![chmod ve sağlama toplamı doğrulaması başarılı](assets/linux/123-checksum-verify-cli.png)

## Ayrıca bakın

[[Hızlı Başlangıç|Quick-Start-TR]] · [[Uyumluluk ve Destek Matrisi|Compatibility-and-Support-Matrix-TR]]
