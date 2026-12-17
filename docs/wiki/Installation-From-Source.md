# Installation from Source

> Türkçe: [[Installation-From-Source-TR]]

Running from source works on Windows and Linux and gives you the same
application and the same command-line interface as the packaged builds.

## Requirements

- Python 3.14.x (`requires-python = "==3.14.*"`).
- wxPython 4.3.1 or newer, installed through the project dependencies.
- Optional for X11: a local X server and `xauth` on Linux; XQuartz on macOS.
  Windows uses the package's X11 helper setup. See
  [[X11 Forwarding|X11-Forwarding]].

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

## Install variants

- `pip install -e .` installs the application only.
- `pip install -e .[test]` additionally installs the test dependencies, which
  you need to run the offline suite. See [[Testing and CI|Testing-and-CI]].

## Command-line interface

The same entry point serves the command line:

```bash
python -m hpc_gui --help
```

`hpc-client-gui` is the program name shown in help output. See
[[CLI Guide|CLI-Guide]].

## Running the desktop application headlessly

To run the CLI without opening a window, use a CLI subcommand:

```bash
python -m hpc_gui --help
```

## Next steps

[[Building from Source|Building-from-Source]] · [[Architecture|Architecture]] · [[Contributing|Contributing]]
