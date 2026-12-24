import base64
import json
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from nrvl_mid import update

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from release import public_text, write_manifest  # noqa: E402

KEY = Ed25519PrivateKey.generate()


def signed(tmp_path, version="2.0.0"):
    setup = tmp_path / "setup.bin"
    setup.write_bytes(b"new app")
    write_manifest(tmp_path, KEY, version, "Fixes", {"macos": setup, "windows": setup})
    return (tmp_path / "latest.json").read_bytes(), (tmp_path / "latest.json.sig").read_bytes()


def parse(data, sig, key=KEY, current="1.1.0"):
    return update.parse_manifest(data, sig, public_text(key), current, "macos")


def test_newer_signed_release(tmp_path):
    info = parse(*signed(tmp_path))
    assert (info["version"], info["notes"], info["name"], info["size"]) == ("2.0.0", "Fixes", "setup.bin", 7)


@pytest.mark.parametrize("version", ["1.1.0", "1.0.9"])
def test_same_or_older_is_ignored(tmp_path, version):
    assert parse(*signed(tmp_path, version)) is None


def test_untrusted_manifests_are_rejected(tmp_path):
    data, sig = signed(tmp_path)
    for bad in [(data.replace(b"Fixes", b"Evil!"), sig), (data, base64.b64encode(b"0" * 64)), (data, b"")]:
        with pytest.raises(Exception):
            parse(*bad)
    with pytest.raises(Exception):
        parse(data, sig, key=Ed25519PrivateKey.generate())
    garbage = b"not json"
    with pytest.raises(ValueError):
        parse(garbage, base64.b64encode(KEY.sign(garbage)))
    evil = json.dumps({"version": "9.0", "notes": "", "assets": {"macos": {"name": "../x", "size": 1, "sha256": ""}}}).encode()
    with pytest.raises(ValueError):
        parse(evil, base64.b64encode(KEY.sign(evil)))


def test_download_checks_the_hash(tmp_path, monkeypatch):
    info = parse(*signed(tmp_path))
    served = [b"new app"]
    monkeypatch.setattr(update, "_open", lambda url: __import__("io").BytesIO(served[0]))
    (tmp_path / "out").mkdir()
    assert update.download(info, tmp_path / "out").read_bytes() == b"new app"
    for served[0] in [b"bad app", b"new app and more", b"new"]:
        with pytest.raises(ValueError):
            update.download(info, tmp_path / "out")
        assert not (tmp_path / "out" / "setup.bin").exists()


def test_plain_http_is_refused():
    with pytest.raises(ValueError):
        update._open("http://example.com/latest.json")


def test_auto_check_setting(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "_settings", lambda: tmp_path / "x" / "settings.json")
    assert update.auto_check() is True
    update.set_auto_check(False)
    assert update.auto_check() is False
