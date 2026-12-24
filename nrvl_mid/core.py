"""Conversion logic. No GUI code here."""
import logging
import os
from pathlib import Path

# onnxruntime (used by MarkItDown to detect file types) sends Microsoft telemetry unless this is set before import.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

from markdown_it import MarkdownIt
from markitdown import MarkItDown
from onnxruntime import disable_telemetry_events

EXTENSIONS = {".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".msg", ".html", ".htm",
              ".csv", ".json", ".xml", ".zip", ".epub",
              ".txt", ".text", ".jsonl", ".ipynb", ".rss", ".md", ".markdown"}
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
                            if p.is_file() and not p.is_symlink() and p.suffix.lower() not in PICKED_ONLY and p.resolve().is_relative_to(root) and not any(x.startswith(".") for x in p.relative_to(root).parts))
        elif root.is_file():
            found.append(root)
    return list(dict.fromkeys(p for p in found if p.suffix.lower() in EXTENSIONS
                              and not p.name.startswith("~$")))


def write_new(path, text):
    """Write to path, or "name (2).md" and so on. Never overwrites."""
    path = Path(path)
    candidate, n = path, 1
    while True:
        try:
            with open(candidate, "x", encoding="utf-8", newline="") as f:  # as-is, no CRLF doubling
                f.write(text)
            return candidate
        except FileExistsError:
            n += 1
            candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")


def convert(src, out_dir=None):
    """Return (status, markdown, out_path, message). status: done, empty or failed."""
    global _converter
    src = Path(src)
    try:
        _converter = _converter or MarkItDown(enable_plugins=False)
        # convert_local only: never fetches URLs.
        text = _converter.convert_local(src).markdown.removeprefix("\ufeff")  # byte-order mark
        if not text.strip():
            hint = " Scans need OCR." if src.suffix.lower() == ".pdf" else ""
            return "empty", "", None, "No text found." + hint
        out = write_new(Path(out_dir or src.parent) / f"{src.stem}.md", text)
        return "done", text, out, f"Saved as {out.name}"
    except Exception as e:  # one bad file must not stop the batch
        logging.getLogger(__name__).warning("could not convert %s", src, exc_info=True)
        return "failed", "", None, _reason(e)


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
