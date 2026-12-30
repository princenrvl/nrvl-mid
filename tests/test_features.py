import hashlib
import base64
import io
import shutil
import subprocess
import sys
import re
import threading
import wave
import zipfile

import pptx
import pytest
from PIL import Image, ImageDraw, ImageFont

from nrvl_mid import app, core, ocr, pictures, speech
from nrvl_mid.jobs import Stopped

mac = pytest.mark.skipif(sys.platform != "darwin", reason="uses the Mac's say and OCR")


def words(path, text="Hello OCR world"):
    image = Image.new("RGB", (900, 200), "white")
    ImageDraw.Draw(image).text((30, 60), text, fill="black", font=ImageFont.load_default(60))
    image.save(path)


def png(color):
    data = io.BytesIO()
    Image.new("RGB", (100, 100), color).save(data, "PNG")
    return data.getvalue()


def test_ocr_reads_pictures_and_scans(tmp_path):
    words(tmp_path / "shot.png")
    words(tmp_path / "scan.pdf")
    try:
        assert "Hello OCR world" in ocr.read_image(tmp_path / "shot.png")
        assert "Hello OCR world" in core.convert(tmp_path / "scan.pdf")[1]
    except ocr.Unavailable:
        pytest.skip("no OCR language installed")


def test_data_uris_become_files(tmp_path):
    uri = "data:image/png;base64," + base64.b64encode(png("red")).decode()
    template, images = pictures.from_data_uris(f"![a]({uri}) ![b]({uri} \"t\")")
    assert list(images) == ["image1.png"]  # the same picture once
    (tmp_path / "my doc_md_images").mkdir()  # an existing folder is never written into
    out = pictures.place(template, images, tmp_path / "my doc.md")
    assert "](my%20doc%20%282%29_md_images/image1.png)" in out
    assert (tmp_path / "my doc (2)_md_images" / "image1.png").read_bytes() == png("red")
    assert "data:image/png;base64," in pictures.inline(template, images)
    assert "<img" in core.render(pictures.inline(template, images))
    assert core.collect([tmp_path]) == []  # exported pictures are not picked up again


def test_pdf_pictures(tmp_path):
    page = Image.new("RGB", (100, 100), "blue")
    page.save(tmp_path / "full.pdf")  # one picture covering the page is a scan, not a figure
    assert pictures.from_pdf(tmp_path / "full.pdf") == ("", {})


class Window:
    def __init__(self, picked=None):
        self.calls, self.picked = [], picked

    def run_js(self, code):
        self.calls.append(code)

    def create_file_dialog(self, *args, **kwargs):
        return self.picked


def api(picked=None):
    a = app.Api()
    a._window = Window(picked)
    a._loaded()
    return a


def test_folder_layout_is_kept(tmp_path):
    (tmp_path / "in" / "sub").mkdir(parents=True)
    (tmp_path / "out").mkdir()
    (tmp_path / "in" / "sub" / "a.csv").write_text("x,1\n")
    a = api()
    a._out_dir = tmp_path / "out"
    a._add([tmp_path / "in"])
    assert a.convert(1)["status"] == "done"
    assert (tmp_path / "out" / "in" / "sub" / "a.md").exists()


def test_files_opened_before_the_page_is_ready_are_kept(tmp_path):
    (tmp_path / "a.csv").write_text("x,1\n")
    a = app.Api()
    a._window = Window()
    a._add([str(tmp_path / "a.csv")])
    assert a._items == {}
    a._loaded()
    assert len(a._items) == 1


def test_merge(tmp_path):
    for name in ("a", "b"):
        (tmp_path / f"{name}.csv").write_text(f"{name},1\n")
    a = api([str(tmp_path / "all.md")])
    a._add([tmp_path / "a.csv", tmp_path / "b.csv"])
    a.convert(1), a.convert(2)
    assert a.merge([1, 2]) == "Saved all.md"
    merged = (tmp_path / "all.md").read_text()
    assert merged.index("# a.csv") < merged.index("---") < merged.index("# b.csv")


def test_watch_converts_only_new_files(tmp_path):
    (tmp_path / "old.csv").write_text("x,1\n")
    a, stop = api(), threading.Event()
    thread = threading.Thread(target=a._watch_folder, args=(tmp_path, stop, 0.05), daemon=True)
    thread.start()
    stop.wait(0.2)
    (tmp_path / "new.csv").write_text("x,1\n")
    stop.wait(0.5)
    stop.set()
    thread.join()
    assert [item["src"].name for item in a._items.values()] == ["new.csv"]


def test_model_download_is_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(speech, "model_path", lambda: tmp_path / "model.bin")
    monkeypatch.setattr(speech.update, "_open", lambda url: io.BytesIO(b"abc"))
    with pytest.raises(ValueError):
        speech.download_model(size=3, sha256="0" * 64)
    assert list(tmp_path.iterdir()) == []
    stopped = threading.Event()
    stopped.set()
    with pytest.raises(Stopped):
        speech.download_model(stopped, size=3, sha256=hashlib.sha256(b"abc").hexdigest())
    speech.download_model(size=3, sha256=hashlib.sha256(b"abc").hexdigest())
    assert (tmp_path / "model.bin").read_bytes() == b"abc"


@mac
def test_sound_of_audio_and_video_is_decoded(tmp_path):
    subprocess.run(["say", "-o", tmp_path / "s.aiff", "hello"], check=True)
    subprocess.run(["afconvert", tmp_path / "s.aiff", tmp_path / "s.m4a", "-f", "m4af", "-d", "aac"], check=True)
    shutil.copy(tmp_path / "s.m4a", tmp_path / "s.mp4")
    for name in ("s.m4a", "s.mp4"):
        assert len(speech.decode(tmp_path / name)) > 4000


@mac
def test_finder_service_passes_the_selected_files(tmp_path):
    from AppKit import NSPasteboard
    from Foundation import NSURL

    from nrvl_mid import macservice

    (tmp_path / "a.csv").write_text("x,1\n")
    got, done = [], threading.Event()
    provider = macservice.Provider.alloc().initWithAdd_(lambda paths: (got.extend(paths), done.set()))
    board = NSPasteboard.pasteboardWithUniqueName()
    board.writeObjects_([NSURL.fileURLWithPath_(str(tmp_path / "a.csv"))])
    provider.convertFiles_userData_error_(board, None, None)
    assert done.wait(5)
    assert got == [str(tmp_path / "a.csv")]


def test_sound_is_decoded_to_16k_mono(tmp_path):
    with wave.open(str(tmp_path / "s.wav"), "wb") as sound:
        sound.setnchannels(2), sound.setsampwidth(2), sound.setframerate(44100)
        sound.writeframes(b"\x00\x10\x00\x10" * 44100)  # one second
    assert 15000 < len(speech.decode(tmp_path / "s.wav")) < 17000


def word_with_picture(path):
    w, r, a = ("http://schemas.openxmlformats.org/wordprocessingml/2006/main",
               "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
               "http://schemas.openxmlformats.org/drawingml/2006/main")
    pkg = "http://schemas.openxmlformats.org/package/2006"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", f'<Types xmlns="{pkg}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", f'<Relationships xmlns="{pkg}/relationships"><Relationship Id="r1" Type="{r}/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/_rels/document.xml.rels", f'<Relationships xmlns="{pkg}/relationships"><Relationship Id="p1" Type="{r}/image" Target="media/p.png"/></Relationships>')
        z.writestr("word/media/p.png", png("red"))
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}" xmlns:r="{r}" xmlns:a="{a}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body><w:p><w:r><w:t>Report</w:t></w:r></w:p><w:p><w:r><w:drawing><wp:inline><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:blipFill><a:blip r:embed="p1"/></pic:blipFill></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p></w:body></w:document>')


def slide_with_picture(path):
    deck = pptx.Presentation()
    deck.slides.add_slide(deck.slide_layouts[6]).shapes.add_picture(io.BytesIO(png("red")), 0, 0)
    deck.save(path)


def pdf_with_picture(path):
    pixels = "FF0000" * (100 * 100) + ">"
    page = "BT /F1 12 Tf 72 720 Td (Report) Tj ET q 100 0 0 100 72 500 cm /Im1 Do Q"
    objs = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>/XObject<</Im1 6 0 R>>>>>>",
            f"<</Length {len(page)}>>stream\n{page}\nendstream", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
            "<</Type/XObject/Subtype/Image/Width 100/Height 100/ColorSpace/DeviceRGB/BitsPerComponent 8"
            f"/Filter/ASCIIHexDecode/Length {len(pixels)}>>stream\n{pixels}\nendstream"]
    out, offsets = "%PDF-1.4\n", []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010} 00000 n \n" for o in offsets)
    path.write_bytes((out + f"trailer<</Size {len(objs) + 1}/Root 1 0 R>>\nstartxref\n{xref}\n%%EOF").encode())


@pytest.mark.parametrize("name,make", [("a.docx", word_with_picture), ("a.pptx", slide_with_picture),
                                       ("a.pdf", pdf_with_picture)])
def test_document_pictures_are_saved_and_linked(tmp_path, name, make):
    make(tmp_path / name)
    status, md, out, message = core.convert(tmp_path / name)
    assert status == "done", message
    link = re.search(r"\]\((a_md_images/[^)\s]+)\)", md)
    assert link, md
    assert (tmp_path / link[1]).stat().st_size > 0


def test_a_failed_save_leaves_no_file(tmp_path):
    def fail(out):
        raise OSError("disk full")

    with pytest.raises(OSError):
        core.write_new(tmp_path / "a.md", fail)
    assert list(tmp_path.iterdir()) == []


def test_declined_model_download_stays_declined():
    a = app.Api()
    a.stop()
    a._cancel.clear()  # what the next file's conversion does
    assert a._model_cancel.is_set()


def test_preview_leaves_unsupported_pictures_as_links():
    assert pictures.inline(f"![a{pictures.MARK}i.emf)", {"i.emf": b"x"}) == f"![a{pictures.MARK}i.emf)"
