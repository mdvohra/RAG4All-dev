from collections.abc import Callable
from typing import Any

from langchain_community.document_loaders import (
    BSHTMLLoader,
    CSVLoader,
    Docx2txtLoader,
    PyPDFLoader,
    TextLoader,
)

from app.parsers.json_loader import JsonLoader

from app.parsers.pptx_loader import PptxLoader
from app.parsers.xlsx_loader import XlsxLoader

LoaderFactory = Callable[[str], Any]

SUPPORTED_EXTENSIONS: tuple[str, ...] = (
    ".pdf",
    ".docx",
    ".xlsx",
    ".pptx",
    ".csv",
    ".json",
    ".txt",
    ".md",
    ".markdown",
    ".html",
    ".htm",
)

_EXTENSION_SUFFIXES: dict[str, str] = {
    ".pdf": ".pdf",
    ".docx": ".docx",
    ".xlsx": ".xlsx",
    ".pptx": ".pptx",
    ".csv": ".csv",
    ".json": ".json",
    ".txt": ".txt",
    ".md": ".md",
    ".markdown": ".markdown",
    ".html": ".html",
    ".htm": ".htm",
}


def _ext(filename: str) -> str:
    lower = filename.lower()
    for ext in sorted(SUPPORTED_EXTENSIONS, key=len, reverse=True):
        if lower.endswith(ext):
            return ext
    return ""


def get_loader_factory(ext: str) -> LoaderFactory | None:
    factories: dict[str, LoaderFactory] = {
        ".pdf": lambda path: PyPDFLoader(path),
        ".docx": lambda path: Docx2txtLoader(path),
        ".xlsx": lambda path: XlsxLoader(path),
        ".pptx": lambda path: PptxLoader(path),
        ".csv": lambda path: CSVLoader(file_path=path),
        ".json": lambda path: JsonLoader(path),
        ".txt": lambda path: TextLoader(path, encoding="utf-8"),
        ".md": lambda path: TextLoader(path, encoding="utf-8"),
        ".markdown": lambda path: TextLoader(path, encoding="utf-8"),
        ".html": lambda path: BSHTMLLoader(path),
        ".htm": lambda path: BSHTMLLoader(path),
    }
    return factories.get(ext)


def file_extension(filename: str) -> str:
    return _ext(filename)


def file_suffix(filename: str) -> str:
    ext = _ext(filename)
    return _EXTENSION_SUFFIXES.get(ext, ext or ".bin")
