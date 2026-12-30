"""Pictures inside documents, saved in a folder next to the .md file."""
import base64
import hashlib
import io
import logging
import re
from pathlib import Path
from urllib.parse import quote

import pypdfium2
import pypdfium2.raw

from nrvl_mid.jobs import check

SUFFIX = "_md_images"  # folders with this ending are skipped when a folder is added again
MARK = "](nrvl-img:"  # stands for the picture folder until the .md file has its final name
_DATA = re.compile(r"\]\(data:image/([\w.+-]+);base64,([A-Za-z0-9+/=]+)(?=[\s)])")
_SHOWN = {"png": "png", "jpg": "jpeg", "jpeg": "jpeg", "gif": "gif", "webp": "webp"}
_EXT = {"jpeg": "jpg", "svg+xml": "svg", "x-emf": "emf", "x-wmf": "wmf"}


def from_data_uris(markdown):
    """Return (markdown pointing at MARK, {name: bytes}). The same picture is stored once."""
    images, names = {}, {}

    def take(match):
        data = base64.b64decode(match[2])
        key = hashlib.sha256(data).digest()
        if key not in names:
            names[key] = f"image{len(names) + 1}.{_EXT.get(match[1], re.sub(r'[^a-z0-9]', '', match[1].lower()))}"
            images[names[key]] = data
        return MARK + names[key]

    return _DATA.sub(take, markdown), images


def from_pdf(path, cancel=None, progress=None):
    """Pictures of a PDF as (markdown section, {name: bytes}). PDF text has no place for them inline."""
    document = pypdfium2.PdfDocument(path)
    lines, images, seen = [], {}, set()
    try:
        for number in range(len(document)):
            check(cancel)
            if progress and number % 10 == 0:
                progress(f"Looking for pictures, page {number + 1} of {len(document)}…")
            page = document[number]
            width, height = page.get_size()
            for obj in page.get_objects(filter=[pypdfium2.raw.FPDF_PAGEOBJ_IMAGE]):
                try:  # one unreadable picture must not cost the user the text
                    left, bottom, right, top = obj.get_bounds()
                    if (right - left) * (top - bottom) > 0.9 * width * height:
                        continue  # a scanned page, not a picture in the text
                    picture = obj.get_bitmap().to_pil()
                    if min(picture.size) < 64:
                        continue  # rules, bullets and logo slivers
                    data = io.BytesIO()
                    picture.save(data, "PNG")
                except Exception:
                    logging.getLogger(__name__).warning("picture skipped on page %d", number + 1, exc_info=True)
                    continue
                key = hashlib.sha256(data.getvalue()).digest()
                if key not in seen:
                    seen.add(key)
                    name = f"image{len(images) + 1}.png"
                    images[name] = data.getvalue()
                    lines.append(f"![Page {number + 1}{MARK}{name})")
    finally:
        document.close()
    return ("\n\n## Pictures\n\n" + "\n\n".join(lines) if lines else ""), images


def place(markdown, images, out):
    """Write the pictures beside the .md file `out` and return the markdown with real links."""
    if not images:
        return markdown
    out = Path(out)
    folder, n = out.with_name(out.stem + SUFFIX), 1
    while True:
        try:
            folder.mkdir()
            break
        except FileExistsError:  # never write into an existing folder
            n += 1
            folder = out.with_name(f"{out.stem} ({n}){SUFFIX}")
    for name, data in images.items():
        (folder / name).write_bytes(data)
    return markdown.replace(MARK, f"]({quote(folder.name)}/")


def inline(markdown, images):
    """For the preview: pictures as data URIs, so nothing is read from disk."""
    def data_uri(match):
        name = match[1]
        kind = _SHOWN.get(name.rsplit(".", 1)[-1])
        if name not in images or not kind:  # the preview cannot draw EMF, WMF, TIFF or SVG
            return match[0]
        return f"](data:image/{kind};base64,{base64.b64encode(images[name]).decode()}"

    return re.sub(re.escape(MARK) + r"([\w.-]+)", data_uri, markdown)
