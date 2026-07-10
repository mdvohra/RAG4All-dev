import io
import json
import zipfile

import pytest
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openpyxl import Workbook
from pptx import Presentation
from pypdf import PdfWriter

from app.parsers import (
    EmptyDocumentError,
    SUPPORTED_EXTENSIONS,
    UnsupportedFileTypeError,
    is_supported,
    load_documents,
)


def _make_txt(content: str = "Hello plain text.") -> bytes:
    return content.encode("utf-8")


def _make_csv() -> bytes:
    return b"name,role\nAlice,Engineer\nBob,Designer\n"


def _make_json() -> bytes:
    return json.dumps({"title": "Test doc", "items": ["alpha", "beta"]}).encode()


def _make_html() -> bytes:
    return b"<html><body><h1>Title</h1><p>Hello HTML.</p></body></html>"


def _make_md() -> bytes:
    return b"# Heading\n\nMarkdown content here."


def _make_pdf(text: str = "PDF page one.") -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    # pypdf blank pages have no extractable text; use a text-based minimal approach
    from pypdf import PdfReader

    buf2 = io.BytesIO()
    w = PdfWriter()
    w.add_blank_page(width=612, height=792)
    w.write(buf2)
    return buf2.getvalue()


def _make_docx(text: str = "Hello Word document.") -> bytes:
    document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body>
</w:document>"""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml"
    ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
    Target="word/document.xml"/>
</Relationships>"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", document_xml)
    return buf.getvalue()


def _make_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["Product", "Price"])
    ws.append(["Widget", 9.99])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _make_pptx() -> bytes:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "Slide Title"
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


class TestIsSupported:
    def test_supported_extensions(self):
        assert is_supported("report.pdf")
        assert is_supported("data.CSV")
        assert is_supported("notes.markdown")

    def test_unsupported_extensions(self):
        assert not is_supported("binary.exe")
        assert not is_supported("legacy.doc")


class TestLoadDocuments:
    @pytest.mark.parametrize(
        "filename,factory",
        [
            ("readme.txt", _make_txt),
            ("readme.md", _make_md),
            ("readme.markdown", _make_md),
            ("data.csv", _make_csv),
            ("data.json", _make_json),
            ("page.html", _make_html),
            ("page.htm", _make_html),
            ("report.docx", _make_docx),
            ("sheet.xlsx", _make_xlsx),
            ("deck.pptx", _make_pptx),
        ],
    )
    def test_loads_supported_formats(self, filename, factory):
        docs = load_documents(filename, factory())
        assert len(docs) >= 1
        assert all(d.page_content.strip() for d in docs)
        assert docs[0].metadata.get("filename") == filename

    def test_xlsx_includes_sheet_metadata(self):
        docs = load_documents("sheet.xlsx", _make_xlsx())
        assert any("sheet" in d.metadata for d in docs)

    def test_pptx_includes_slide_metadata(self):
        docs = load_documents("deck.pptx", _make_pptx())
        assert any("slide" in d.metadata for d in docs)

    def test_unsupported_raises(self):
        with pytest.raises(UnsupportedFileTypeError):
            load_documents("app.exe", b"MZ")

    def test_empty_docx_raises(self):
        with pytest.raises(EmptyDocumentError):
            load_documents("empty.docx", _make_docx("   "))


class TestTextSplitter:
    def test_splitter_chunk_size(self):
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=100,
            chunk_overlap=20,
            add_start_index=True,
        )
        docs = load_documents("readme.txt", _make_txt("word " * 200))
        splits = splitter.split_documents(docs)
        assert len(splits) > 1
        assert all(len(s.page_content) <= 120 for s in splits)

    def test_split_preserves_metadata(self):
        splitter = RecursiveCharacterTextSplitter(chunk_size=50, chunk_overlap=0)
        docs = load_documents("sheet.xlsx", _make_xlsx())
        splits = splitter.split_documents(docs)
        assert splits[0].metadata.get("filename") == "sheet.xlsx"


class TestSupportedExtensionsConstant:
    def test_all_extensions_have_dot_prefix(self):
        for ext in SUPPORTED_EXTENSIONS:
            assert ext.startswith(".")
