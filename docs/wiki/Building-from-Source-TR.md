# Kaynaktan Derleme

> English: [[Building-from-Source]]

Bu sayfa dağıtılabilir çıktı üretmeyi anlatır. Yalnızca kaynaktan *çalıştırmak*
için bkz. [[Kaynaktan kurulum|Installation-From-Source-TR]].

## Ön koşullar

- Geliştirme kurulumu yapılmış çalışan bir kaynak kopyası
  (`pip install -e .[test]`).
- Windows paketi için Windows.
- Linux çıktıları için Docker; bunlar bir kapsayıcı görüntüsünde derlenir
  (öntanımlı olarak `hpc-client-gui-linux-build:24.04`).

## Windows'tan her iki platformu derleme

```powershell
.\scripts\build_release.ps1 -Version 2.0.1
```

Yalnızca önbellekte olanı kullanmak ve hiçbir şey indirmemek için:

```powershell
.\scripts\build_release.ps1 -Version 2.0.1 -Offline
```

`-Offline`, eksik girdileri indirme yerine hata sayar. Linux derleme görüntüsü,
AppImage aracı veya derleme sanal ortamı önbellekte yoksa betik onları
getirmek yerine başarısız olur.

## Derleme girdileri ve çıktıları nerede durur

- Önbelleğe alınan derleme girdileri: `.cache/release`.
- Sürüm çıktıları: tek bir birleşik `dist/releases/v<version>` dizini.

Önbellekteki girdiler eksik olmadıkça yeniden indirilmez.

## Windows paketleme

`scripts/package_release.ps1`, Windows onedir derlemesini sürüm dizini içinde
`hpc-client-gui_windows_onedir.zip` dosyasında toplar ve yanına eşleşen bir
`.sha256` dosyası yazar.

```powershell
.\scripts\package_release.ps1 -Version 2.0.1
```

### VcXsrv build girdisi (Windows)

Windows build iş akışı GUI'yi derlemeden önce VcXsrv'i indirir; yükleyiciyi
tek başına indirmek için:

```powershell
.\scripts\fetch_vcxsrv.ps1
```

Betik, sabitlenmiş yukarı akış kurulum dosyasını indirir
(`vcxsrv-64.21.1.16.1.installer.exe`, 42993397 bayt), çıkarmadan önce
boyutunu ve SHA-256 değerini (`Get-FileHash`) doğrular, 7-Zip ile çıkarır,
gömülü sunucunun gereksiz dosyalarını temizler ve sonucu
`third_party/vcxsrv/VCXSRV_VERSION.txt` dosyasına yazar. Başarısız ya da
bozulmuş bir indirme, geçici dosyayı silip derlemeyi durdurur; yarım bir
paket yayımlanmaz. İkili dosyalar `third_party/vcxsrv/` altında durur ve
asla kaydedilmez (git tarafından yok sayılır). Bu build iş akışı, yayımlanan
2.0.1 Windows ZIP hakkındaki gözlemi değiştirmez: ZIP, yürütülebilir dosyalar
yerine VcXsrv ve PuTTY lisans metinlerini içerir. 7-Zip gereklidir
(`winget install --id 7zip.7zip`).

Her çalıştırma kurulum dosyasını yeniden doğrular ve yeni bir kopya çıkarır.
Doğrulanmış kurulum dosyası
`.cache/vcxsrv/vcxsrv-64.21.1.16.1.installer.exe` yolunda önbelleğe alınır;
sonraki çalıştırma önbellek geçerliyken yeniden indirmez, böylece 43 MB
indirme yalnızca bir kez yapılır. Yararlı seçenekler: `-InstallerPath`
(indirmeden eldeki dosyayı doğrula ve çıkar), `-CacheDir`, `-Destination`,
`-SevenZip` ve `-Offline` (asla indirmez: eksik ya da bozuk önbellek,
beklenen önbellek yolunu söyleyen bir hatadır).
`build_release.ps1 -Offline` bu bayrağı aynen aktarır. Yeniden derlemeden
önce çalışan VcXsrv'yi (ve paketlenmiş uygulamayı) kapatın: kilitli hedef,
uygulamayı ya da VcXsrv'yi kapatıp yeniden denemenizi söyleyen bir hatayla
durur. PowerShell betiği engellerse önce yerel betiklere izin verin
(`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`).

## Linux paketleme

`scripts/release_linux.py`, Linux sürüm girdilerini doğrular ve Linux AppImage
çıktısını üretir:

- `hpc-client-gui-<version>-x86_64.AppImage`

Paketlemeden önce doğrular: AppImage `.desktop` girdisinde `Exec=` ve `Name=`
satırlarını taşıyan bir `[Desktop Entry]` bölümü bulunmalı, `AppRun`
başlatıcısı var olmalı ve bir shebang ile başlamalıdır. Hatalı bir girdi,
bozuk üst veriyi yayımlamak yerine derlemeyi başarısız kılar.

## Sağlama toplamları

Yayımlanan her çıktının eşleşen bir `.sha256` dosyası olur. Kurmadan önce
doğrulayın:

```bash
sha256sum -c hpc-client-gui-2.0.1-x86_64.AppImage.sha256
```

## Ayrıca bkz.

[[Sürüm Süreci|Release-Process-TR]] · [[Test ve CI|Testing-and-CI-TR]] · [[Mimari|Architecture-TR]]
