"""Sign and publish a release.

  python scripts/release.py keygen                 once; keep a backup of the key
  python scripts/release.py publish NOTES.md --windows SETUP.exe [--dry-run]

publish needs dist/NRVL MID.app (scripts/build_mac.sh) and the Windows setup file from GitHub Actions.
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nrvl_mid import __version__  # noqa: E402

KEY = Path.home() / ".config" / "nrvl-mid" / "update-signing.pem"


def public_text(key):
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode()


def keygen():
    KEY.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = Ed25519PrivateKey.generate()
    data = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    with os.fdopen(os.open(KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:  # never replaces a key
        f.write(data)
    print("Put this in PUBLIC_KEY in nrvl_mid/update.py:", public_text(key))


def write_manifest(folder, key, version, notes, assets):
    """assets: {"macos": path, "windows": path}. Writes latest.json and latest.json.sig."""
    manifest = {"version": version, "notes": notes, "assets": {
        platform: {"name": path.name, "size": path.stat().st_size,
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for platform, path in assets.items()}}
    data = json.dumps(manifest, indent=1).encode()
    (folder / "latest.json").write_bytes(data)
    (folder / "latest.json.sig").write_bytes(base64.b64encode(key.sign(data)))
    return [folder / "latest.json", folder / "latest.json.sig"]


def publish(notes_file, windows, dry_run):
    from nrvl_mid.update import PUBLIC_KEY
    key = serialization.load_pem_private_key(KEY.read_bytes(), password=None)
    if public_text(key) != PUBLIC_KEY:
        sys.exit("The key on this Mac does not match PUBLIC_KEY: installed apps would reject this release.")
    out = ROOT / "dist" / "release"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    mac = out / f"NRVL-MID-{__version__}-macOS-arm64.zip"
    subprocess.run(["ditto", "-c", "-k", "--norsrc", "--noextattr", "--noqtn", "--noacl", "--keepParent",
                    ROOT / "dist" / "NRVL MID.app", mac], env={**os.environ, "TZ": "UTC"}, check=True)
    setup = out / f"NRVL-MID-{__version__}-windows-x64-setup.exe"
    if windows.name != setup.name:
        sys.exit(f"Expected {setup.name}: the setup file must be built from this version.")
    shutil.copy(windows, setup)
    notes = notes_file.read_text(encoding="utf-8")
    files = [mac, setup, *write_manifest(out, key, __version__, notes, {"macos": mac, "windows": setup})]
    if not dry_run:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
        subprocess.run(["gh", "release", "create", f"v{__version__}", *files, "--target", head.stdout.strip(),
                        "--title", f"NRVL MID {__version__}", "--notes-file", notes_file], cwd=ROOT, check=True)
    print("\n".join(str(f) for f in files))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("keygen")
    p = commands.add_parser("publish")
    p.add_argument("notes", type=Path)
    p.add_argument("--windows", type=Path, required=True)
    p.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    keygen() if args.command == "keygen" else publish(args.notes, args.windows, args.dry_run)
