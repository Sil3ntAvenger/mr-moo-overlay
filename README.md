# Mr Moo Overlay

A customizable Windows desktop avatar overlay. This repository contains the launcher source code and does not include artwork.

## Run from source

Install Python 3, then run these commands in this folder:

```powershell
py -m pip install -r requirements.txt
py core.py
```

The launcher can start without artwork. Users can add their own PNG assets to the appropriate folders under `assets`.

## Build on Windows

```powershell
py -m PyInstaller --noconfirm --clean --onedir --windowed --name mr-moo-overlay core.py
```
