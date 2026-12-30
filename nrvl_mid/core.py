"""Conversion logic. No GUI code here."""
import logging
import os
from pathlib import Path

# onnxruntime (used by MarkItDown to detect file types) sends Microsoft telemetry unless this is set before import.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

from markdown_it import MarkdownIt
from markitdown import MarkItDown
from onnxruntime import disable_telemetry_events

from nrvl_mid import ocr, pictures, speech
from nrvl_mid.jobs import Stopped

EXTENSIONS = {".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".msg", ".html", ".htm",
              ".csv", ".json", ".xml", ".zip", ".epub",
              ".txt", ".text", ".jsonl", ".ipynb", ".rss", ".md", ".markdown"}
IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
AUDIO = {".mp3", ".m4a", ".wav", ".aac", ".flac", ".mp4", ".mov", ".m4v"}
EXTENSIONS |= IMAGES | AUDIO
# Taken only when picked directly, so re-adding a folder does not copy the .md files made earlier.
PICKED_ONLY = {".md", ".markdown"}

disable_telemetry_events()  # Windows builds of onnxruntime may ignore the variable above

_converter = None
# html=False: markup inside a converted document is shown as text, never run.
_renderer = MarkdownIt("commonmark", {"html": False}).enable("table")


def collect(paths):
    """Expand files and folders into supported files, without hidden or duplicate entries."""
    found = []
    for raw in paths:
        root = Path(raw).resolve()
        if root.is_dir():
            found += sorted(p for p in root.rglob("*")
                            if p.is_file() and not p.is_symlink() and p.suffix.lower() not in PICKED_ONLY and p.resolve().is_relative_to(root) 
                            and not any(x.startswith(".") or x.endswith(pictures.SUFFIX)
                                        for x in p.relative_to(root).parts))
        elif root.is_file():
            found.append(root)
    return list(dict.fromkeys(p for p in found if p.suffix.lower() in EXTENSIONS
                              and not p.name.startswith("~$")))


def write_new(path, text):
    """Write to path, or "name (2).md" and so on. Never overwrites. `text` may be a function of the final path."""
    path = Path(path)
    candidate, n = path, 1
    while True:
        try:
            f = open(candidate, "x", encoding="utf-8", newline="")  # as-is, no CRLF doubling
        except FileExistsError:
            n += 1
            candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
            continue
        try:
            with f:
                f.write(text(candidate) if callable(text) else text)
        except BaseException:
            candidate.unlink()  # no empty file is left behind
            raise
        return candidate


def _read(src, cancel, progress):
    """Return (markdown, {picture name: bytes})."""
    global _converter
    kind = src.suffix.lower()
    if kind in AUDIO:  # never MarkItDown: its audio converter sends the sound to Google
        return speech.transcribe(src, cancel, progress), {}
    if kind in IMAGES:
        return ocr.read_image(src, cancel), {}
    _converter = _converter or MarkItDown(enable_plugins=False)
    # convert_local only: never fetches URLs.
    text = _converter.convert_local(src, keep_data_uris=kind in (".docx", ".pptx")).markdown
    text = text.removeprefix("\ufeff")  # byte-order mark
    if kind in (".docx", ".pptx"):
        return pictures.from_data_uris(text)
    if kind != ".pdf":
        return text, {}
    if not text.strip():
        return ocr.read_pdf(src, cancel, progress), {}
    section, images = pictures.from_pdf(src, cancel, progress)
    return text + section, images


def convert_full(src, out_dir=None, cancel=None, progress=None):
    """Return a dict: status (done, empty, failed or stopped), markdown, out, message, template, images."""
    src = Path(src)
    result = {"status": "empty", "markdown": "", "out": None, "message": "No text found.",
              "template": "", "images": {}}
    try:
        template, images = _read(src, cancel, progress)
        if not template.strip():
            return result

        def final(out):
            result["markdown"] = pictures.place(template, images, out)
            return result["markdown"]

        out = write_new(Path(out_dir or src.parent) / f"{src.stem}.md", final)
        result.update(status="done", out=out, message=f"Saved as {out.name}", template=template, images=images)
    except Stopped:
        result.update(status="stopped", message="Stopped")
    except ocr.Unavailable:
        result.update(status="failed", message="Add an OCR language in Windows Settings > Time & language")
    except Exception as e:  # one bad file must not stop the batch
        logging.getLogger(__name__).warning("could not convert %s", src, exc_info=True)
        result.update(status="failed", message=_reason(e))
    return result


def convert(src, out_dir=None):
    """Return (status, markdown, out_path, message)."""
    r = convert_full(src, out_dir)
    return r["status"], r["markdown"], r["out"], r["message"]


def _reason(e):
    detail = f"{type(e).__name__}: {e}"
    if "password" in detail.lower() or "encrypt" in detail.lower():
        return "File is password protected"
    if isinstance(e, PermissionError):
        return "No permission to read or write here"
    if isinstance(e, FileNotFoundError):
        return "File or folder no longer exists"
    return "Could not read this file. It may be damaged."


def render(markdown):
    return _renderer.render(markdown)
