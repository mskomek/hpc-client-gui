# Kaynaktan Kurulum

> English: [[Installation-From-Source]]

Kaynaktan çalıştırma Windows ve Linux'ta işler ve size paketli derlemelerle
aynı uygulamayı ve aynı komut satırı arayüzünü verir.

## Gereksinimler

- Python 3.14.x (`requires-python = "==3.14.*"`).
- Proje bağımlılıklarıyla kurulan wxPython 4.3.1 veya üzeri.
- X11 isteğe bağlıdır: Linux'ta yerel X sunucusu ve `xauth`; macOS'ta XQuartz
  gerekir. Windows paketinin X11 yardımcı kurulum akışını kullanır. Bkz.
  [[X11 Yönlendirme|X11-Forwarding-TR]].

## Windows

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[test]
python -m hpc_gui
```

## Linux

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e .[test]
python -m hpc_gui
```

## Kurulum seçenekleri

- `pip install -e .` yalnızca uygulamayı kurar.
- `pip install -e .[test]` ek olarak test bağımlılıklarını kurar; çevrimdışı
  test paketini çalıştırmak için bunlara ihtiyacınız vardır. Bkz.
  [[Test ve CI|Testing-and-CI-TR]].

## Komut satırı arayüzü

Aynı giriş noktası komut satırına da hizmet eder:

```bash
python -m hpc_gui --help
```

Yardım çıktısında görünen program adı `hpc-client-gui` şeklindedir. Bkz.
[[CLI Kılavuzu|CLI-Guide-TR]].

## Masaüstü uygulamasını başsız çalıştırma

Pencere açmadan CLI kullanmak için bir CLI alt komutu çalıştırın:

```bash
python -m hpc_gui --help
```

## Sonraki adımlar

[[Kaynaktan Derleme|Building-from-Source-TR]] · [[Mimari|Architecture-TR]] · [[Katkıda Bulunma|Contributing-TR]]
