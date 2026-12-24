import sys

if sys.argv[1:2] == ["--selftest"]:  # used by scripts/build_mac.sh to check the packaged converter
    from nrvl_mid.core import convert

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

main()
