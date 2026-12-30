import sys

if sys.argv[1:2] == ["--selftest"]:  # used by scripts/build_mac.sh to check the packaged converter
    from nrvl_mid.core import convert

    import pywhispercpp.model  # noqa: F401 - speech must load in the packaged app too

    if sys.platform == "win32":  # OCR and audio decoding load these only when first used
        import winrt.windows.graphics.imaging  # noqa: F401
        import winrt.windows.media.mediaproperties  # noqa: F401
        import winrt.windows.media.ocr  # noqa: F401
        import winrt.windows.media.transcoding  # noqa: F401
        import winrt.windows.storage.streams  # noqa: F401

    results = [convert(path, sys.argv[2]) for path in sys.argv[3:]]
    for status, _, _, message in results:
        print(status, message)
    sys.exit(0 if results and all(r[0] == "done" for r in results) else 1)

if sys.argv[1:2] == ["--update"]:  # update without opening the window
    import os
    import tempfile

    from nrvl_mid import update

    info = update.check()
    if not (info and update.can_install()):
        sys.exit(1)
    update.install(update.download(info, tempfile.mkdtemp(prefix="nrvl-mid-")), info["version"])
    sys.exit(0)

from nrvl_mid.app import main

main([a for a in sys.argv[1:] if not a.startswith("-")])  # files sent from Explorer
