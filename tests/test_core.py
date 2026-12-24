import zipfile

import openpyxl
import pptx
import pytest

from nrvl_mid.core import collect, convert, render, write_new

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def docx(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>hello docx</w:t></w:r></w:p></w:body></w:document>')


def pdf(path, text="hello pdf"):
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
    objs = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            f"<</Length {len(stream)}>>stream\n{stream}\nendstream",
            "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = "%PDF-1.4\n", []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010} 00000 n \n" for o in offsets)
    out += f"trailer<</Size {len(objs) + 1}/Root 1 0 R>>\nstartxref\n{xref}\n%%EOF"
    path.write_bytes(out.encode())


def xlsx(path):
    book = openpyxl.Workbook()
    book.active.append(["hello xlsx"])
    book.save(path)


def slides(path):
    deck = pptx.Presentation()
    deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = "hello pptx"
    deck.save(path)


def text(content):
    return lambda path: path.write_text(content, encoding="utf-8")


def archive(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("a.csv", "hello zip,1\n")


@pytest.mark.parametrize("name,make", [
    ("a.docx", docx), ("a.pdf", pdf), ("a.xlsx", xlsx), ("a.pptx", slides),
    ("a.html", text("<h1>hello html</h1>")), ("a.csv", text("hello csv,1\n")),
    ("a.txt", text("hello txt")), ("a.ipynb", text('{"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": [{"cell_type": "markdown", "metadata": {}, "source": ["hello ipynb"]}]}')),
    ("a.md", text("hello md")), ("a.jsonl", text('{"k": "hello jsonl"}')),
    ("a.rss", text("<?xml version='1.0'?><rss version='2.0'><channel><title>hello rss</title><item><title>x</title><description>y</description></item></channel></rss>")),
    ("a.json", text('{"k": "hello json"}')), ("a.xml", text("<?xml version='1.0'?><a>hello xml</a>")),
    ("a.zip", archive),
])
def test_formats(tmp_path, name, make):
    make(tmp_path / name)
    status, md, out, message = convert(tmp_path / name)
    assert status == "done", message
    assert f"hello {name.split('.')[1]}" in md
    assert out.read_text(encoding="utf-8") == md


def test_byte_order_mark_is_dropped(tmp_path):
    (tmp_path / "a.txt").write_text("café", encoding="utf-8-sig")
    assert convert(tmp_path / "a.txt")[1] == "café"


def test_never_overwrites(tmp_path):
    (tmp_path / "a.md").write_text("mine")
    assert write_new(tmp_path / "a.md", "new").name == "a (2).md"
    assert write_new(tmp_path / "a.md", "new").name == "a (3).md"
    assert (tmp_path / "a.md").read_text() == "mine"


def test_line_endings_are_kept(tmp_path):
    assert write_new(tmp_path / "a.md", "a\r\nb\n").read_bytes() == b"a\r\nb\n"


def test_empty_writes_nothing(tmp_path):
    pdf(tmp_path / "scan.pdf", "")
    assert convert(tmp_path / "scan.pdf")[0] == "empty"
    assert not (tmp_path / "scan.md").exists()


def test_failures_are_reported(tmp_path):
    (tmp_path / "bad.docx").write_bytes(b"\x00\x01\xff\xfePK\x03\x04garbage" * 20)
    assert convert(tmp_path / "bad.docx")[0] == "failed"
    assert convert(tmp_path / "gone.pdf") == ("failed", "", None, "File or folder no longer exists")


def test_missing_output_folder(tmp_path):
    (tmp_path / "a.csv").write_text("x,1\n")
    assert convert(tmp_path / "a.csv", tmp_path / "nope")[0] == "failed"


def test_collect(tmp_path):
    for name in ["b.PDF", "skip.png", ".hidden.pdf", "~$lock.docx", "sub/a.csv", ".git/c.csv"]:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text("x")
    names = [p.name for p in collect([tmp_path, tmp_path / "b.PDF"])]
    assert names == ["b.PDF", "a.csv"]


def test_collect_ignores_symlinks(tmp_path):
    (tmp_path / "secret.csv").write_text("x")
    folder = tmp_path / "dropped"
    folder.mkdir()
    try:
        (folder / "link.csv").symlink_to(tmp_path / "secret.csv")
        (folder / "linkdir").symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        pytest.skip("this account may not create symlinks")
    assert collect([folder]) == []


def test_preview_does_not_run_html():
    out = render("<script>alert(1)</script> <img src=x onerror=alert(1)> [x](javascript:alert(1))")
    assert "<script" not in out and "<img" not in out and 'href="javascript' not in out


def test_markdown_is_taken_only_when_picked(tmp_path):
    for name in ("a.txt", "a.md"):
        (tmp_path / name).write_text("hi", encoding="utf-8")
    assert [p.name for p in collect([tmp_path])] == ["a.txt"]
    assert [p.name for p in collect([tmp_path / "a.md"])] == ["a.md"]
