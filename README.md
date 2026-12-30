<p align="center"><img src="assets/icon.png" width="128" alt="NRVL MID icon"></p>

<h1 align="center">NRVL MID</h1>

<p align="center"><b>Turn documents, pictures, audio and video into Markdown.</b><br>
Drop files or a folder. The work happens on your computer.<br>A macOS and Windows app from NRVL Apps.</p>

<p align="center">
<a href="https://github.com/princenrvl/nrvl-mid/releases/latest"><img src="https://img.shields.io/github/v/release/princenrvl/nrvl-mid?label=download&color=0d8a81" alt="Download"></a>
<img src="https://img.shields.io/badge/macOS-14%2B-111111" alt="macOS 14 or later">
<img src="https://img.shields.io/badge/Windows-10%2B-111111" alt="Windows 10 or later">
<img src="https://img.shields.io/badge/chip-Apple%20silicon%20%7C%20x64-111111" alt="Apple silicon or x64">
<a href="https://github.com/princenrvl/nrvl-mid/actions/workflows/build-windows.yml"><img src="https://img.shields.io/github/actions/workflow/status/princenrvl/nrvl-mid/build-windows.yml?branch=windows&label=build&color=111111" alt="Build status"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0d8a81" alt="MIT license"></a>
<img src="https://img.shields.io/badge/your%20files-never%20uploaded-111111" alt="Files are never uploaded">
</p>

<p align="center"><img src="docs/screenshot.jpg" width="800" alt="NRVL MID with four converted files and a preview"></p>

## What it does

- **Formats:** PDF, Word, PowerPoint, Excel, Outlook, HTML, CSV, JSON, XML, ZIP, EPub, plain text, Jupyter notebooks, RSS, pictures, audio and video.
- **OCR:** reads pictures and scanned PDFs with the OCR built into macOS or Windows. Windows reads the languages you have installed. A PDF that mixes text and scanned pages keeps only the text.
- **Speech:** turns MP3, M4A, WAV, AAC, FLAC, MP4, MOV and M4V into timed text with [whisper.cpp](https://github.com/ggml-org/whisper.cpp). The first time, it asks to download a model of about 150 MB.
- **Pictures** inside Word, PowerPoint and PDF files are saved in a `..._md_images` folder next to the `.md`.
- **Batches:** merge into one `.md`, keep the folder layout in a chosen output folder, watch a folder, stop at any time.
- **Right-click:** Services > Convert to Markdown in Finder, or Send to > Convert to Markdown in Explorer.
- Word and token counts (a rough figure), and dark mode that follows your system.
- `.md` is saved next to the original, or in a folder you choose. Existing files are never overwritten.
- A `.md` file is converted only when you pick it directly, not as part of a folder.
- The app turns off the bundled ONNX Runtime's telemetry. See [PRIVACY.md](PRIVACY.md).
- macOS builds are tested on Apple silicon only. Windows builds are x64.
- Not supported: YouTube and web addresses.

## Updates

When a newer release is published, the app shows what is new. "Update now" downloads it, installs it and restarts.

- The app contacts GitHub at launch to look for a release. No files or personal data are sent. Turn this off in About.
- It installs only releases signed with the project's key.
- On macOS, move the app out of Downloads first (for example to Applications), or it cannot replace itself.
- Version 1.0.0 has no updater: download 1.1.0 by hand once.

## Windows

Run the `...-windows-x64-setup.exe` file. It installs for your user only, with no admin prompt.
The setup file is not signed: if Windows SmartScreen stops it, choose "More info", then "Run anyway".
The app needs the Microsoft Edge WebView2 Runtime, which Windows 11 and updated Windows 10 already have.

## Code signing policy

Windows builds are not signed yet; an application to the SignPath Foundation is planned.

- Committers, reviewers and approver: [princenrvl](https://github.com/princenrvl)
- Privacy: [PRIVACY.md](PRIVACY.md)

## Run from source

    python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python run.py

## Test and build

    .venv/bin/python -m pytest
    .venv/bin/python scripts/smoke.py   # opens the real window briefly
    sh scripts/build_mac.sh             # creates dist/NRVL MID.app

On Windows, install [Inno Setup 6](https://jrsoftware.org/isinfo.php), use `.venv\Scripts\python`, then:

    powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1   # creates the setup file in dist\

GitHub Actions builds the same file: push a `windows` branch or a `v*` tag, or run "Windows setup" by hand.

The macOS app is not signed or notarized. After downloading it, macOS blocks the first launch:
open System Settings > Privacy & Security and choose "Open Anyway".

## Release

1. Raise `__version__` in `nrvl_mid/__init__.py`, then run the tests.
2. Build the Mac app with `sh scripts/build_mac.sh`, from a folder outside your home so no local paths are embedded.
3. Download the setup file from the "Windows setup" run on GitHub Actions.
4. `.venv/bin/python scripts/release.py publish notes.md --windows NRVL-MID-<version>-windows-x64-setup.exe`

The signing key is in `~/.config/nrvl-mid/`. It is not in this repo. Back it up: without it, installed apps cannot be updated.

## About

An NRVL Product. NRVL Apps from NRVL.

Powered by [MarkItDown](https://github.com/microsoft/markitdown) (MIT License, © Microsoft Corporation).
This project is not affiliated with or endorsed by Microsoft.
Third-party licenses: [THIRD_PARTY_NOTICES.txt](nrvl_mid/THIRD_PARTY_NOTICES.txt).

MIT License. See [LICENSE](LICENSE).

## Security

Convert only files you trust enough to open. Files are read locally; symlinks inside dropped folders are skipped.
A very large or hostile archive can use a lot of memory.
