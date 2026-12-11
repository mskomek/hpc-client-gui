# X11 Yönlendirme

> English: [[X11-Forwarding]]

X11 yönlendirme, uzak sunucudaki **grafik** bir programı (örneğin MATLAB ya da
ParaView) kendi ekranınızda gösterir. Toplu işler, terminal çalışması, dosya
aktarımı ve iş yönetimi için **gerekmez**. Kapalı tutmanın bir bedeli yoktur.

X11, MobaXterm'de olduğu gibi normal terminal oturumunun içinde çalışır. Ayrı
bir X11 sekmesi yoktur: bağlantı profilinde X11'i işaretler, bağlanır ve grafik
programın komutunu terminale yazarsınız.

## Adım adım

1. Bağlantı profilini açın ve **X11 yönlendirme (grafik arayüzlü uygulamalar
   için)** kutusunu işaretleyin.
2. Bağlanın. Terminalde bir durum satırı görünür, örneğin
   `[X11] Hazır (kısıtlı)`.
3. Terminale grafik bir program yazın, örneğin `xclock`. Programın penceresi
   masaüstünüzde açılır.

## Çalıştığını sınama

Önce bağlantıyı kontrol edin:

```bash
echo $DISPLAY
```

Bu komut `localhost:10.0` gibi bir değer yazmalıdır. Boş çıkarsa yönlendirme
kurulmamıştır; nedeni terminaldeki `[X11]` satırında yazar.

Sonra bir deneme penceresi açın. Klasik deneme şudur:

```bash
xclock
```

Birçok kümede `xclock` ya da `xeyes` gibi küçük X araçları kurulu değildir; o
zaman terminal `xclock: command not found` yazar. Bu, X11'in bozuk olduğu
anlamına **gelmez**. Bunun yerine neredeyse her zaman kurulu olan Python'u
kullanın:

```bash
python3 -c "import tkinter as t; r=t.Tk(); r.title('X11 testi'); t.Label(r,text='X11 calisiyor',padx=40,pady=30).pack(); r.after(8000,r.destroy); r.mainloop()"
```

8 saniyeliğine küçük bir "X11 testi" penceresi açılır. Python
`No module named tkinter` derse kümenin modüllerinden bir program deneyin
(`module avail`, ardından `module load ...`).

## Windows: yerleşik X sunucusu

Windows sürümü kendi X sunucusunu (VcXsrv 21.1.16.1) içerir. Hiçbir şey kurmanız
ya da başlatmanız gerekmez. Uygulama, bir X11 oturumu gerektiğinde sunucuyu
başlatır ve uygulama kapanınca kapatır.

- Uygulama sunucuya `127.0.0.1` üzerinden bağlanır ve sunucu yalnızca
  uygulamanın gizli çerezine sahip programları kabul eder. Erişim denetimi
  kapalı (`-ac`) olarak asla başlatılmaz. Windows bir kez VcXsrv'nin ağı
  kullanıp kullanamayacağını sorabilir; yalnızca özel ağlara izin vermek
  yeterlidir.
- Bir programın penceresi açılması gerekirken görünmüyorsa bağlantı
  penceresindeki **X11 kurulum kılavuzu…** düğmesini kullanın. Sunucunun durumunu ve
  sonraki adımı gösterir.

## Linux ve macOS: kendi X sunucunuz

Linux'ta uygulama masaüstü oturumunuzun X sunucusunu (`DISPLAY` ayarlı olmalıdır)
ve `xauth` aracını kullanır. macOS'ta XQuartz'ı kurun, oturumu kapatıp yeniden
açın, sonra bağlanın. Hiçbir şey kendiliğinden indirilmez.

## Kısıtlı mı, güvenilir mi?

- **Kısıtlı** (varsayılan, `ssh -X` gibi): uzak programlar diğer pencerelerin
  ekran görüntüsünü alamaz ve diğer programların tuş vuruşlarını okuyamaz.
  Programların çoğu bu modda çalışır.
- **Güvenilir** (`ssh -Y` gibi): profilde **Güvenilir X11 (ssh -Y gibi)** kutusunu
  işaretleyin. Yalnızca bir program kısıtlı modda çalışmadığında kullanın;
  güvenilir programlar diğer pencereleri ve tuş vuruşlarını okuyabilir.

Kısıtlı mod kurulamazsa o oturumda X11 kapalı kalır. Kendiliğinden güvenilir
moda asla geçilmez.

## Pano

Windows'ta panoyu X programlarıyla paylaşmak **varsayılan olarak kapalıdır**:
açıkken uzak programlar, kısıtlı modda bile Windows panosunu okuyabilir.
Windows ile X programları arasında kopyala-yapıştır gerekiyorsa Ayarlar'da
Bağlantı bölümünden açın. Değişiklik, açık X11 oturumu kalmadığında bir sonraki
bağlantıda uygulanır.

## Başarım

X11'in hızı ağa bağlıdır. Ağır 3B programlar yavaş olabilir ve hiçbir istemci
ayarı yavaş bir bağlantıyı telafi edemez. Uzun etkileşimli çalışmalar için
merkezinizin uzak masaüstü ya da web tabanlı bir seçenek sunup sunmadığını
sorun.

## Ayrıca bkz.

[[Terminal ve Uzak Komutlar|Terminal-and-Remote-Commands-TR]] · [[Ayarlar Referansı|Settings-Reference-TR]] · [[Sorun Giderme|Troubleshooting-TR]]
