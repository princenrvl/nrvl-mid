"""Opens the real window, converts sample files through the UI, prints what the UI shows."""
import sys
import tempfile
import threading
import time
from pathlib import Path

import webview

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nrvl_mid import app  # noqa: E402

tmp = Path(tempfile.mkdtemp())
(tmp / "people.csv").write_text("name,city\nAsha,Pune\n", encoding="utf-8")
(tmp / "page.html").write_text("<h1>Hi</h1><p>ünïcode <a href='https://example.com'>link</a></p>", encoding="utf-8")
(tmp / "broken.docx").write_bytes(b"\x00\xff\x01junk" * 30)
(tmp / "blank.csv").write_text("")
failures = []


def broken_download(info, folder, progress):
    progress(50)
    raise ValueError("test failure")


# A pretend release, so the update screens are exercised without the network.
app.update.check = lambda: {"version": "9.9.9", "notes": "## New\n\n- Shiny <script>bad()</script>"}
app.update.auto_check = lambda: True
app.update.can_install = lambda: True
app.update.download = broken_download
opened = []
app.webbrowser.open = opened.append


def check(window):
    def js(code):
        return window.evaluate_js(code)

    def expect(label, value):
        print(("ok   " if value else "FAIL ") + label)
        if not value:
            failures.append(label)

    try:
        for _ in range(150):  # a cold WebView2 can take several seconds to load the page
            if js("!!(window.pywebview && document.getElementById('update').open)"):
                break
            time.sleep(0.2)
        expect("update dialog opens", js("document.getElementById('update').open"))
        expect("notes rendered, not run", js("!!document.querySelector('#notes li') && !document.querySelector('#notes script')"))
        js("document.getElementById('install').click()")
        time.sleep(1)
        expect("failed update is explained", "unchanged" in js("document.getElementById('updateStatus').textContent"))
        js("document.getElementById('later').click()")
        expect("update button stays", js("document.getElementById('updateBtn').textContent") == "Update to 9.9.9")
        api._add([str(tmp)])
        for _ in range(100):
            if js("items.size === 4 && !busy"):
                break
            time.sleep(0.2)
        counts = js("document.getElementById('counts').textContent")
        print(counts)
        print(js("JSON.stringify([...items.values()].map(i => i.message))"))
        expect("two done, one empty, one failed", all(x in counts for x in ("2 done", "1 empty", "1 failed")))
        expect("outputs saved", (tmp / "people.md").exists() and (tmp / "page.md").exists())
        js("[...items].find(([,i]) => i.button.title === 'people.csv')[1].button.click()")
        time.sleep(0.5)
        expect("preview shows table", js("!!document.querySelector('#rendered table')"))
        js("document.getElementById('aboutBtn').click()")
        js("document.getElementById('repo').click(); document.getElementById('licensesBtn').click()")
        time.sleep(0.5)
        expect("about shows version", js("document.getElementById('version').textContent") == app.__version__)
        expect("GitHub button opens the repo", opened == [app.update.REPO])
        expect("licenses load", js("document.getElementById('licenses').textContent").startswith("Third-party"))
        js("document.getElementById('about').close(); document.getElementById('clear').click()")
        time.sleep(0.5)
        expect("clear returns to drop screen", js("document.body.classList.contains('empty') && items.size === 0"))
    except Exception as e:
        failures.append(repr(e))
        print("FAIL", repr(e))
    finally:
        window.destroy()


api = app.Api()
api._window = webview.create_window("NRVL MID smoke test", str(app.HERE / "ui" / "index.html"), js_api=api,
                                    width=1100, height=700)
app._bind(api._window, api)
watchdog = threading.Timer(90, lambda: api._window.destroy())
watchdog.daemon = True  # must not keep a finished test alive
watchdog.start()
webview.start(check, api._window)
sys.exit(1 if failures else 0)
