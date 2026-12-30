"""Text from pictures and scanned PDFs, using the OCR built into macOS or Windows."""
import asyncio
import io
import sys

import pypdfium2
from PIL import Image, ImageOps, ImageSequence

from nrvl_mid.jobs import check

MAX_SIDE = 4000


class Unavailable(Exception):
    """This computer has no OCR language installed."""


def _upright(image, max_side):
    image = ImageOps.exif_transpose(image).convert("RGBA")  # phone photos carry their rotation in EXIF
    background = Image.new("RGBA", image.size, "white")
    image = Image.alpha_composite(background, image).convert("RGB")
    image.thumbnail((max_side, max_side))
    return image


def _mac(image):
    import Vision
    from Foundation import NSData

    data = io.BytesIO()
    image.save(data, "PNG")
    raw = data.getvalue()
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
    request.setAutomaticallyDetectsLanguage_(True)
    handler = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(raw, len(raw)), None)
    ok, error = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError(f"OCR failed: {error}")
    return "\n".join(str(r.topCandidates_(1)[0].string()) for r in request.results() or [])


def _windows(image):
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise Unavailable
    image = image.copy()
    image.thumbnail((OcrEngine.max_image_dimension,) * 2)
    writer = DataWriter()
    writer.write_bytes(image.convert("RGBA").tobytes("raw", "BGRA"))
    bitmap = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8, *image.size)

    async def recognize():
        return await engine.recognize_async(bitmap)

    return "\n".join(line.text for line in asyncio.run(recognize()).lines)


def read(image):
    image = _upright(image, MAX_SIDE)
    return (_windows if sys.platform == "win32" else _mac)(image).strip()


def read_image(path, cancel=None):
    with Image.open(path) as picture:
        pages = []
        for frame in ImageSequence.Iterator(picture):  # a TIFF can hold several pages
            check(cancel)
            pages.append(read(frame.copy()))
    return "\n\n".join(filter(None, pages))


def read_pdf(path, cancel=None, progress=None):
    document = pypdfium2.PdfDocument(path)
    try:
        pages = []
        for number in range(len(document)):
            check(cancel)
            if progress:
                progress(f"Reading page {number + 1} of {len(document)}…")
            page = document[number]
            scale = min(200 / 72, MAX_SIDE / max(page.get_size()))
            pages.append(read(page.render(scale=scale).to_pil()))
    finally:
        document.close()
    return "\n\n".join(filter(None, pages))
