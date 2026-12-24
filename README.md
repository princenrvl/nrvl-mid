# NRVL MID

Drop files or a folder, get Markdown files. A macOS and Windows app from NRVL Apps.

![Design](docs/mockup/mockup.png)

- PDF, Word, PowerPoint, Excel, Outlook, HTML, CSV, JSON, XML, ZIP, EPub, plain text, Jupyter notebooks, RSS
- A `.md` file is converted only when you pick it directly, not as part of a folder.
- `.md` is saved next to the original, or in a folder you choose. Existing files are never overwritten.
- Converts offline. Your files stay on your computer. The app turns off the bundled ONNX Runtime's telemetry with `ORT_DISABLE_TELEMETRY` and its telemetry API.
- macOS builds are for the Mac you build on (tested on Apple silicon only). Windows builds are x64.
- Not supported: scanned documents (no OCR), images, audio, YouTube.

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
