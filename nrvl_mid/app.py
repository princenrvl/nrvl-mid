"""Window and the small API the UI calls. The UI refers to files by id; only Python holds paths."""
import json
import os
import subprocess
from pathlib import Path

import webview
from webview.dom import DOMEventHandler

from nrvl_mid import __version__, core

HERE = Path(__file__).resolve().parent
PREVIEW_LIMIT = 300_000  # Very long documents are cut in the preview only; the saved file is complete.


class Api:
    # Underscore names are not exposed to JavaScript by pywebview.
    def __init__(self):
        self._window = None
        self._items = {}  # id -> {"src", "md", "out"}
        self._next = 0
        self._out_dir = None

    def _add(self, paths):
        known = {item["src"] for item in self._items.values()}
        added = []
        for src in core.collect(paths):
            if src in known:
                continue
            self._next += 1
            self._items[self._next] = {"src": src, "md": "", "out": None}
            added.append({"id": self._next, "name": src.name, "ext": src.suffix[1:].upper()})
        self._window.run_js(f"addItems({json.dumps(added)})")

    def _dialog(self, kind, **options):
        picked = self._window.create_file_dialog(kind, **options)
        return [picked] if isinstance(picked, str) else list(picked or [])

    def version(self):
        return __version__

    def licenses(self):
        return (HERE / "THIRD_PARTY_NOTICES.txt").read_text(encoding="utf-8")

    def choose_files(self):
        self._add(self._dialog(webview.FileDialog.OPEN, allow_multiple=True))

    def choose_folder(self):
        self._add(self._dialog(webview.FileDialog.FOLDER))

    def choose_out_dir(self):
        picked = self._dialog(webview.FileDialog.FOLDER)
        if picked:
            self._out_dir = Path(picked[0])
        return self._out_dir.name if self._out_dir else None

    def use_source_dir(self):
        self._out_dir = None

    def convert(self, item_id):
        item = self._items[item_id]
        status, md, out, message = core.convert(item["src"], self._out_dir)
        item.update(md=md, out=out)
        return {"status": status, "message": message}

    def preview(self, item_id):
        md = self._items[item_id]["md"]
        if len(md) > PREVIEW_LIMIT:
            md = md[:PREVIEW_LIMIT] + "\n\n*Preview shortened. The saved file is complete.*"
        return {"markdown": md, "html": core.render(md)}

    def copy(self, item_id):
        subprocess.run(["pbcopy"], input=self._items[item_id]["md"].encode(),
                       env={**os.environ, "LC_CTYPE": "UTF-8"}, check=True)

    def reveal(self, item_id):
        out = self._items[item_id]["out"]
        return bool(out and out.exists() and subprocess.run(["open", "-R", out]).returncode == 0)

    def open_output(self, item_id):
        item = self._items.get(item_id)
        out = item and item["out"]
        target = out if out and out.exists() else self._out_dir
        # -R only shows the item in Finder; plain `open` would launch a folder that is an .app bundle.
        return bool(target and subprocess.run(["open", "-R", target]).returncode == 0)

    def save_as(self, item_id):
        item = self._items[item_id]
        picked = self._dialog(webview.FileDialog.SAVE, save_filename=f"{item['src'].stem}.md")
        if not picked:
            return None
        try:  # the macOS save panel has already asked before replacing a file
            Path(picked[0]).write_text(item["md"], encoding="utf-8")
        except OSError:
            return "Could not save there"
        return f"Saved {Path(picked[0]).name}"

    def clear(self):
        self._items.clear()


def _bind(window, api):
    def on_drop(event):
        files = event["dataTransfer"]["files"]
        api._add([f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")])

    def ready():
        window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True, debounce=500)
        window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)

    window.events.loaded += ready


def main():
    api = Api()
    api._window = webview.create_window("NRVL MID", str(HERE / "ui" / "index.html"), js_api=api,
                                        width=1100, height=700, min_size=(760, 520))
    _bind(api._window, api)
    webview.start()


if __name__ == "__main__":
    main()
