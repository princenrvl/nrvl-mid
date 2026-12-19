# NRVL MID

Drop files or a folder, get Markdown files. A macOS app from NRVL Apps.

![Design](docs/mockup/mockup.png)

- PDF, Word, PowerPoint, Excel, Outlook, HTML, CSV, JSON, XML, ZIP, EPub
- `.md` is saved next to the original, or in a folder you choose. Existing files are never overwritten.
- Works offline. The app turns off the bundled ONNX Runtime's telemetry with `ORT_DISABLE_TELEMETRY`.
- Built for the Mac you build on (tested on Apple silicon only).
- Not supported: scanned documents (no OCR), images, audio, YouTube.

## Run from source

    python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python run.py

## Test and build

    .venv/bin/python -m pytest
    .venv/bin/python scripts/smoke.py   # opens the real window briefly
    sh scripts/build_mac.sh             # creates dist/NRVL MID.app

The app is not signed or notarized. After downloading it, macOS blocks the first launch:
open System Settings > Privacy & Security and choose "Open Anyway".

## About

An NRVL Product. NRVL Apps from NRVL.

Powered by [MarkItDown](https://github.com/microsoft/markitdown) (MIT License, © Microsoft Corporation).
This project is not affiliated with or endorsed by Microsoft.
Third-party licenses: [THIRD_PARTY_NOTICES.txt](nrvl_mid/THIRD_PARTY_NOTICES.txt).

MIT License. See [LICENSE](LICENSE).

## Security

Convert only files you trust enough to open. Files are read locally; symlinks inside dropped folders are skipped.
A very large or hostile archive can use a lot of memory.
