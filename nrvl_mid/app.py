"""Window and the small API the UI calls. The UI refers to files by id; only Python holds paths."""
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path

import webview
from webview.dom import DOMEventHandler

from nrvl_mid import __version__, core, pictures, speech, update
from nrvl_mid.jobs import Stopped

HERE = Path(__file__).resolve().parent
PREVIEW_LIMIT = 300_000  # Very long documents are cut in the preview only; the saved file is complete.


WINDOWS = sys.platform == "win32"


def copy_text(text):
    if WINDOWS:  # clip.exe reads UTF-16 by its byte-order mark; CREATE_NO_WINDOW stops a console flash
        subprocess.run(["clip"], input=text.encode("utf-16"), creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    else:
        subprocess.run(["pbcopy"], input=text.encode(), env={**os.environ, "LC_CTYPE": "UTF-8"}, check=True)


def show_in_file_manager(path):
    """Select path in Finder or Explorer. Never launches it."""
    if WINDOWS:  # one string, so only the path is quoted; explorer returns 1 even on success
        subprocess.Popen(f'explorer /select,"{path}"')
        return True
    return subprocess.run(["open", "-R", path]).returncode == 0


class Api:
    # Underscore names are not exposed to JavaScript by pywebview.
    def __init__(self):
        self._window = None
        self._items = {}  # id -> {"src", "md", "out"}
        self._next = 0
        self._out_dir = None
        self._update = None
        self._lock = threading.Lock()  # drops, the watched folder and Finder all add files
        self._cancel = threading.Event()
        self._model_cancel = threading.Event()  # its own: the next convert() must not revive a declined download
        self._watching = threading.Event()
        self._ready = False
        self._pending = []  # opened before the page was ready

    def _add(self, paths, base=None):
        with self._lock:
            if not self._ready:
                self._pending += paths
                return
            known = {item["src"] for item in self._items.values()}
            added = []
            for raw in paths:
                root = Path(raw).resolve()
                # A dropped folder keeps its own name and layout inside a chosen output folder.
                top = base or (root.parent if root.is_dir() else None)
                for src in core.collect([root]):
                    if src in known:
                        continue
                    known.add(src)
                    self._next += 1
                    rel = src.parent.relative_to(top) if top else Path()
                    self._items[self._next] = {"src": src, "rel": rel, "md": "", "template": "",
                                               "images": {}, "out": None}
                    added.append({"id": self._next, "name": src.name, "ext": src.suffix[1:].upper()})
            if added or base is None:
                self._window.run_js(f"addItems({json.dumps(added)})")

    def _loaded(self):
        self._ready = True
        paths, self._pending = self._pending, []
        if paths:
            self._add(paths)

    def _quit(self):
        self.stop()
        self._watching.set()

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
        if item["src"].suffix.lower() in core.AUDIO and not speech.have_model():
            return {"status": "need_model", "message": "Needs the speech model"}
        self._cancel.clear()
        out_dir = self._out_dir
        if out_dir and out_dir.is_dir():
            out_dir = out_dir / item["rel"]
            try:
                out_dir.mkdir(parents=True, exist_ok=True)
            except OSError:
                return {"status": "failed", "message": "No permission to read or write here"}

        def progress(text):
            self._window.run_js(f"progressItem({item_id}, {json.dumps(text)})")

        r = core.convert_full(item["src"], out_dir, self._cancel, progress)
        item.update(md=r["markdown"], template=r["template"], images=r["images"], out=r["out"])
        words = len(r["markdown"].split())
        tokens = len(r["markdown"].encode()) // 4  # a rough figure: models count differently
        return {"status": r["status"], "message": r["message"],
                "info": f"{words:,} words · about {tokens:,} tokens"}

    def stop(self):
        self._cancel.set()
        self._model_cancel.set()

    def download_model(self):
        """Fetch the speech model. Returns an error message, or None."""
        def progress(percent):
            self._window.run_js(f"modelProgress({int(percent)})")

        self._model_cancel.clear()
        try:
            speech.download_model(self._model_cancel, progress)
        except Stopped:
            return "Stopped"
        except Exception:
            logging.getLogger(__name__).warning("model download failed", exc_info=True)
            return "The download failed. Check your internet connection."
        return None

    def preview(self, item_id):
        item = self._items[item_id]
        md, template = item["md"], item["template"]
        if len(md) > PREVIEW_LIMIT:
            note = "\n\n*Preview shortened. The saved file is complete.*"
            md, template = md[:PREVIEW_LIMIT] + note, template[:PREVIEW_LIMIT] + note
        return {"markdown": md, "html": core.render(pictures.inline(template, item["images"]))}

    def copy(self, item_id):
        copy_text(self._items[item_id]["md"])

    def reveal(self, item_id):
        out = self._items[item_id]["out"]
        return bool(out and out.exists() and show_in_file_manager(out))

    def open_output(self, item_id):
        item = self._items.get(item_id)
        out = item and item["out"]
        target = out if out and out.exists() else self._out_dir
        # Select, do not open: opening a folder that is an .app bundle would launch it.
        return bool(target and show_in_file_manager(target))

    def _save_to(self, name, template, images):
        picked = self._dialog(webview.FileDialog.SAVE, save_filename=name)
        if not picked:
            return None
        target = Path(picked[0])
        try:  # the system save dialog has already asked before replacing a file
            target.write_text(pictures.place(template, images, target), encoding="utf-8", newline="")
        except OSError:
            return "Could not save there"
        return f"Saved {target.name}"

    def save_as(self, item_id):
        item = self._items[item_id]
        return self._save_to(f"{item['src'].stem}.md", item["template"], item["images"])

    def merge(self, item_ids):
        """All converted files, in list order, as one .md."""
        parts, images = [], {}
        for number, item_id in enumerate(item_ids, 1):
            item = self._items[item_id]
            body = item["template"].replace(pictures.MARK, f"{pictures.MARK}{number}-")
            images.update({f"{number}-{name}": data for name, data in item["images"].items()})
            parts.append(f"# {item['src'].name}\n\n{body.strip()}")
        return self._save_to("merged.md", "\n\n---\n\n".join(parts) + "\n", images)

    def watch(self):
        """Pick a folder and convert what appears in it from now on. Returns its name."""
        picked = self._dialog(webview.FileDialog.FOLDER)
        if not picked:
            return None
        self.unwatch()
        folder = Path(picked[0]).resolve()
        self._watching = threading.Event()
        threading.Thread(target=self._watch_folder, args=(folder, self._watching), daemon=True).start()
        return folder.name

    def unwatch(self):
        self._watching.set()

    def _watch_folder(self, folder, stop, every=2):
        seen, last = set(core.collect([folder])), {}
        while not stop.wait(every):
            try:
                for src in core.collect([folder]):
                    if src in seen:
                        continue
                    state = src.stat()
                    mark = (state.st_size, state.st_mtime_ns)
                    if state.st_size and last.get(src) == mark:  # finished copying
                        seen.add(src)
                        self._add([src], base=folder)
                    else:
                        last[src] = mark
            except OSError:  # a file vanished, or the folder is unreachable for now
                logging.getLogger(__name__).warning("watch failed", exc_info=True)

    def auto_check(self):
        return update.auto_check()

    def set_auto_check(self, on):
        update.set_auto_check(on)

    def check_update(self):
        try:
            self._update = update.check()
        except Exception:
            logging.getLogger(__name__).warning("update check failed", exc_info=True)
            return {"status": "error"}
        if not self._update:
            return {"status": "current"}
        return {"status": "available", "version": self._update["version"],
                "html": core.render(self._update["notes"]), "installable": update.can_install()}

    def install_update(self):
        """Download, verify and install. Returns an error message, or quits the app."""
        def progress(percent, text="Downloading"):
            self._window.run_js(f"updateProgress({int(percent)}, {json.dumps(text)})")

        if not self._update or not update.can_install():
            return "This copy cannot update itself. Use the download page."
        try:
            folder = tempfile.mkdtemp(prefix="nrvl-mid-")
            file = update.download(self._update, folder, progress)
            progress(100, "Verified. Installing, the app will restart")
            update.install(file, self._update["version"])
        except Exception:
            logging.getLogger(__name__).warning("update failed", exc_info=True)
            return "The update failed. Your current version is unchanged."
        threading.Timer(1.5, self._window.destroy).start()
        return None

    def open_download_page(self):
        webbrowser.open(f"{update.RELEASES}/latest")

    def open_repo(self):
        webbrowser.open(update.REPO)

    def clear(self):
        self._items.clear()


def _bind(window, api):
    def on_drop(event):
        files = event["dataTransfer"]["files"]
        api._add([f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")])

    def ready():
        window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True, debounce=500)
        window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)
        api._loaded()

    window.events.loaded += ready
    window.events.closing += api._quit


def main(paths=()):
    api = Api()
    api._pending = list(paths)
    api._window = webview.create_window(f"NRVL MID {__version__}", str(HERE / "ui" / "index.html"), js_api=api,
                                        width=1100, height=700, min_size=(760, 520))
    _bind(api._window, api)
    if not WINDOWS:
        from nrvl_mid import macservice

        api._service = macservice.register(api._add)
    webview.start()


if __name__ == "__main__":
    main()
