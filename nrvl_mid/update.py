"""Signed self-update from GitHub releases. Nothing is installed unless the signature matches PUBLIC_KEY."""
import base64
import hashlib
import json
import os
import plistlib
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import certifi
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from nrvl_mid import __version__

REPO = "https://github.com/princenrvl/nrvl-mid"
RELEASES = f"{REPO}/releases"
PUBLIC_KEY = "+EhA+hPsE5pjhRQY797yUyqf9af2WwiLWxCKgNQ9Ekk="
PLATFORM = "windows" if sys.platform == "win32" else "macos"
# For testing updates against a local server. The signature is still required.
TEST_FEED = os.environ.get("NRVL_MID_FEED", "")
MAX_BYTES = 500_000_000

SWAP = """
while kill -0 "$1" 2>/dev/null; do sleep 0.2; done
if mv "$2" "$4/old.app"; then mv "$3" "$2" || mv "$4/old.app" "$2"; fi
if [ -n "$5" ]; then open "$2"; fi
[ -d "$2" ] && rm -rf "$4"
"""


def _open(url):
    if not (url.startswith("https://") or url.startswith("http://127.0.0.1:")):
        raise ValueError("updates must use HTTPS")
    request = urllib.request.Request(url, headers={"User-Agent": f"NRVL-MID/{__version__}"})
    # A packaged app has no system certificate store, so use certifi's.
    return urllib.request.urlopen(request, timeout=10, context=ssl.create_default_context(cafile=certifi.where()))


def _numbers(version):
    if not re.fullmatch(r"\d+(\.\d+){1,3}", version):
        raise ValueError("bad version number")
    return tuple(int(part) for part in version.split("."))


def parse_manifest(data, signature, public_key=PUBLIC_KEY, current=__version__, platform=PLATFORM):
    """Return the update for this platform, or None if there is nothing newer. Raises if it cannot be trusted."""
    Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key)).verify(base64.b64decode(signature), data)
    manifest = json.loads(data)
    if _numbers(manifest["version"]) <= _numbers(current) or platform not in manifest["assets"]:
        return None
    asset = manifest["assets"][platform]
    if not re.fullmatch(r"[A-Za-z0-9._-]+", asset["name"]) or not 0 < asset["size"] <= MAX_BYTES:
        raise ValueError("bad asset entry")
    return {"version": manifest["version"], "notes": str(manifest["notes"]), "name": asset["name"],
            "size": asset["size"], "sha256": asset["sha256"]}


def check():
    base = TEST_FEED or f"{RELEASES}/latest/download"
    with _open(f"{base}/latest.json") as manifest, _open(f"{base}/latest.json.sig") as signature:
        return parse_manifest(manifest.read(1_000_000), signature.read(1_000))


def download(info, folder, progress=lambda percent: None):
    base = TEST_FEED or f"{RELEASES}/download/v{info['version']}"
    target, digest, done, shown = Path(folder) / info["name"], hashlib.sha256(), 0, -1
    with _open(f"{base}/{info['name']}") as response, open(target, "wb") as f:
        while chunk := response.read(256 * 1024):
            done += len(chunk)
            if done > info["size"]:
                break
            digest.update(chunk)
            f.write(chunk)
            if (percent := done * 100 // info["size"]) != shown:
                progress(shown := percent)
    if done != info["size"] or digest.hexdigest() != info["sha256"]:
        target.unlink()
        raise ValueError("the download does not match the signed release")
    return target


def mac_bundle():
    """The running .app, or None if it cannot replace itself."""
    if not getattr(sys, "frozen", False):
        return None
    bundle = Path(sys.executable).parents[2]
    # macOS runs an unmoved download from a read-only "translocated" copy.
    ok = bundle.suffix == ".app" and "/AppTranslocation/" not in str(bundle) and os.access(bundle.parent, os.W_OK)
    return bundle if ok else None


def can_install():
    if PLATFORM == "windows":
        return getattr(sys, "frozen", False) and (Path(sys.executable).parent / "unins000.exe").exists()
    return mac_bundle() is not None


def install_mac(archive, bundle, version, pid, relaunch=True):
    """Check the new app, then start a helper that swaps it in once this process has exited."""
    stage = Path(tempfile.mkdtemp(prefix=".nrvl-update-", dir=bundle.parent))
    try:
        # ditto, not zipfile: the bundle contains symlinks.
        subprocess.run(["ditto", "-x", "-k", archive, stage], check=True)
        new = stage / "NRVL MID.app"
        subprocess.run(["codesign", "--verify", "--deep", "--strict", new], check=True)
        info = plistlib.loads((new / "Contents" / "Info.plist").read_bytes())
        if info["CFBundleIdentifier"] != "com.nrvl.mid" or info["CFBundleShortVersionString"] != version:
            raise ValueError("the downloaded app is not the expected version")
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    return subprocess.Popen(["/bin/sh", "-c", SWAP, "sh", str(pid), bundle, new, stage, "1" if relaunch else ""],
                            start_new_session=True)


def install(file, version):
    """Start the installation. The caller must quit the app right after."""
    if PLATFORM == "windows":
        # /SILENT still shows Inno Setup's progress window.
        subprocess.Popen([str(file), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS",
                          "/NORESTARTAPPLICATIONS"], creationflags=subprocess.DETACHED_PROCESS,
                         env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    else:
        install_mac(file, mac_bundle(), version, os.getpid())


def _settings():
    home = Path(os.environ.get("APPDATA", "")) if PLATFORM == "windows" else Path.home() / "Library/Application Support"
    return home / "NRVL MID" / "settings.json"


def auto_check():
    try:
        return json.loads(_settings().read_text(encoding="utf-8"))["auto_check"] is not False
    except (OSError, ValueError, KeyError, TypeError):
        return True


def set_auto_check(on):
    _settings().parent.mkdir(parents=True, exist_ok=True)
    _settings().write_text(json.dumps({"auto_check": bool(on)}), encoding="utf-8")
