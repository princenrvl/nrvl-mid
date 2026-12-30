#!/bin/sh
# Builds dist/NRVL MID.app for the Mac this runs on. Needs: .venv with requirements-dev.txt.
# PIL.ImageMath is left out: CVE-2026-137940 has no fixed pillow yet, and nothing here uses it.
set -e
cd "$(dirname "$0")/.."
export PYINSTALLER_CONFIG_DIR="$PWD/build/pyinstaller"
PY=.venv/bin/python
VERSION=$($PY -c 'import nrvl_mid; print(nrvl_mid.__version__)')
$PY scripts/notices.py
$PY -m PyInstaller --noconfirm --windowed --name "NRVL MID" --icon "$PWD/assets/icon.png" \
  --osx-bundle-identifier com.nrvl.mid \
  --add-data "$PWD/nrvl_mid/ui:nrvl_mid/ui" --add-data "$PWD/nrvl_mid/THIRD_PARTY_NOTICES.txt:nrvl_mid" \
  --collect-data magika --hidden-import _pywhispercpp --exclude-module PIL.ImageMath --exclude-module PIL._imagingmath --specpath build --distpath dist --workpath build \
  run.py 2>/dev/null || { echo "PyInstaller failed; rerun without 2>/dev/null to see why"; exit 1; }
APP="dist/NRVL MID.app"
plutil -replace CFBundleShortVersionString -string "$VERSION" "$APP/Contents/Info.plist"
plutil -replace CFBundleVersion -string "$VERSION" "$APP/Contents/Info.plist"
# Finder's right-click menu (handled by nrvl_mid/macservice.py).
plutil -replace NSServices -json '[{"NSMenuItem":{"default":"Convert to Markdown"},"NSMessage":"convertFiles","NSPortName":"NRVL MID","NSSendFileTypes":["public.item","public.folder"],"NSRequiredContext":{}}]' "$APP/Contents/Info.plist"
# The menu bar "About" opens the standard macOS panel, which shows this file.
cat > "$APP/Contents/Resources/Credits.html" <<'CREDITS'
<meta charset="utf-8">
<p style="text-align:center;font:11px -apple-system">An NRVL Product<br>NRVL Apps from NRVL<br><br>
Powered by MarkItDown, MIT License, &copy; Microsoft Corporation.<br>Not affiliated with or endorsed by Microsoft.</p>
CREDITS
plutil -replace NSHumanReadableCopyright -string "© 2026 NRVL Apps. Open source under the MIT License." "$APP/Contents/Info.plist"
codesign --force --deep --sign - "$APP"  # the plist edit invalidates PyInstaller's ad-hoc signature
echo "Built $APP"

# Convert one file of each main format with the packaged app: catches data files PyInstaller missed.
TMP=$(mktemp -d "${TMPDIR:-/tmp}/mid.XXXXXX")
$PY -c 'import sys, pathlib; sys.path.insert(0, "tests"); import test_core as t; d = pathlib.Path(sys.argv[1]); t.docx(d/"a.docx"); t.pdf(d/"b.pdf"); t.xlsx(d/"c.xlsx"); t.slides(d/"d.pptx"); (d/"e.html").write_text("<p>hi</p>"); import test_features as f; f.words(d/"f.png")' "$TMP"
"$APP/Contents/MacOS/NRVL MID" --selftest "$TMP" "$TMP"/a.docx "$TMP"/b.pdf "$TMP"/c.xlsx "$TMP"/d.pptx "$TMP"/e.html "$TMP"/f.png
rm -rf "$TMP"
echo "Self-test passed"
