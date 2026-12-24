import subprocess
import sys

import pytest

from nrvl_mid.app import copy_text


@pytest.mark.skipif(sys.platform != "win32", reason="checks clip.exe")
def test_copy_keeps_unicode_on_windows():
    text = "ünïcode 中文 ✓"
    copy_text(text)
    pasted = subprocess.run(["powershell", "-NoProfile", "-Command",
                             "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
                            capture_output=True, check=True).stdout.decode("utf-8-sig")
    assert pasted.rstrip("\r\n") == text
