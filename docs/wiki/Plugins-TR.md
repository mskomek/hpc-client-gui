# Eklentiler

> English: [[Plugins]]

Eklenti Yöneticisi, resmi
[`mskomek/hpc-client-gui-plugins`](https://github.com/mskomek/hpc-client-gui-plugins)
kayıt defterindeki paketleri kurar. Yöneticiyi **Plugins** menüsünden açın.

## Göz atma ve kurma

1. Discover sekmesini açmak için **Browse & Install...** seçin.
2. Uyumlu bir eklenti kartını seçin ve **Details** bölümünden yayıncıyı,
   sürümü, yetenekleri, lisansı ve gereken uygulama sürümünü inceleyin.
3. Kurulum eylemini seçip onaylayın. Uygulama yalnızca bildirilen paket
   dosyalarını indirir, SHA-256 değerlerini denetler ve paketi etkinleştirir.

Kayıt defteri durumu **Online**, **Cached** veya **Offline** olur. Cached,
bilinen son geçerli kataloğun kullanıldığını gösterir; önbellek yoksa yönetici
Offline görünür. Eklenti güncellemeleri kendiliğinden kurulmaz.

## Etkinleştirme, devre dışı bırakma, güncelleme ve kaldırma

Installed sekmesini açmak için **Manage Installed...** seçin. Buradan eklentiyi
etkinleştirebilir/devre dışı bırakabilir, kurulu sürümler arasından seçim
yapabilir, eski sürüme dönebilir veya kaldırabilirsiniz. Devre dışı bırakma
dosyaları kurulu bırakır; ancak profiller, şablonlar, lint kuralları ve araçlar
yüklenmez. Güncelleme **Check for Plugin Updates...** altında açıkça seçilir.
Geri alma kurulu sürümleri silmez; doğrulama başarısız olursa önceki etkin
sürüm korunur.

Eklentiler kayıtlı bağlantı profillerini sessizce değiştirmez. Profil
oluşturulurken veya güncellenirken kopyalanan ayar anlık görüntüsünü korur.

## Eklentilerin sağladıkları

- Küme profili eklentileri, bağlantı şablonlarına site yollarını ve zamanlayıcı
  ayarlarını ekler.
- İş şablonu eklentileri, düzenleyicideki **New from Template...** menüsüne
  seçenek ekler.
- Lint kuralı eklentileri, düzenleyicinin **Lint** eylemine bildirimsel
  denetimler ekler.

Normal sağlayıcı ve şablon paketleri bildirimsel veridir; Python, betik veya
indirilen ikili dosya çalıştırmaz. Manifest ve dosyalar kurulumda ve yüklenirken
SHA-256 ile doğrulanır. Başarısız bir eklenti, sağlıklı diğer eklentileri
kaldırmadan atlanır.

## ANSYS Fluent günlükleri ve lint

Uygulama, **ANSYS Script & Journal Linter** (`org.hpcclient.ansyslint`) için
onaylı bir güvenilir araç tümleştirmesi içerir. Uyumlu registry paketini
kurduktan sonra Installed kartındaki **Open tool** eylemiyle açın. Fluent
TUI/Scheme günlüklerini ve desteklenen diğer Ansys betik
biçimlerini çevrimdışı denetler. Script Editor'daki **Lint**, açık betiğe kurulu
bildirimsel lint kurallarını uygular. Güvenilir araç kurulum sırasında
çalıştırılmaz; uygulama yüklemeden önce bildirilen dosyaları doğrular. Bulgular
sezgisel önerilerdir; kullandığınız Ansys sürümüne göre inceleyin. Araç resmî
değildir ve ANSYS tarafından onaylanmamıştır.

## Eklenti isteği

Küme profili, çözücü şablonu veya lint paketi istemek için Eklenti Yöneticisi'nde
**Request a plugin** seçin. Uygulama hatalarını
[uygulama sorun izleyicisine](https://github.com/mskomek/hpc-client-gui/issues/new/choose),
eklenti isteği veya içerik düzeltmelerini
[eklenti deposuna](https://github.com/mskomek/hpc-client-gui-plugins/issues/new/choose)
bildirin.

## Ekran görüntüleriyle adımlar

### Windows

1. Türkçe Eklentiler menüsü
   ![Türkçe Eklentiler menüsü](assets/windows/104-plugin-menu-tr.png)

2. Türkçe Eklenti Yöneticisi
   ![Türkçe Eklenti Yöneticisi](assets/windows/105-plugin-manager-tr.png)

3. Fluent eklenti ayrıntıları resmi kayıt kaynağını ve özellikleri doğruluyor
   ![Fluent eklenti ayrıntıları resmi kayıt kaynağını ve özellikleri doğruluyor](assets/windows/52-plugin-details.png)

4. Fluent devre dışı bırakıldıktan sonra Eklenti Yöneticisi Etkinleştir sunuyor
   ![Fluent devre dışı bırakıldıktan sonra Eklenti Yöneticisi Etkinleştir sunuyor](assets/windows/53-plugin-disabled.png)

5. Fluent eklentisi yeniden etkinleştirildi
   ![Fluent eklentisi yeniden etkinleştirildi](assets/windows/54-plugin-enabled.png)

### Ubuntu (Linux)

1. Eklentiler menüsü seçenekleri
   ![Eklentiler menüsü seçenekleri](assets/linux/34-plugins-menu.png)

2. Türkçe Eklenti Yöneticisi
   ![Türkçe Eklenti Yöneticisi](assets/linux/114-plugin-manager-tr.png)

3. ANSYS Fluent Tools kurulu ve etkin
   ![ANSYS Fluent Tools kurulu ve etkin](assets/linux/36-plugin-selected.png)

4. Eklenti Yöneticisi Keşfet filtresi
   ![Eklenti Yöneticisi Keşfet filtresi](assets/linux/37-plugin-discover-menu.png)

5. ANSYS Fluent Tools eklentisini devre dışı bırakma
   ![ANSYS Fluent Tools eklentisini devre dışı bırakma](assets/linux/38-plugin-disabled.png)

6. ANSYS Fluent Tools eklentisini etkinleştirme
   ![ANSYS Fluent Tools eklentisini etkinleştirme](assets/linux/39-plugin-enabled.png)

7. Fluent eklentisi journal lint ve yeni iş araçları ekler
   ![Fluent eklentisi journal lint ve yeni iş araçları ekler](assets/linux/40-plugin-tools-menu.png)

## Ayrıca bakın

[[Betik Düzenleyici|Script-Editor-TR]] · [[Ayarlar Referansı|Settings-Reference-TR]]
