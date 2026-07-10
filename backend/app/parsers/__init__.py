from langchain_core.documents import Document

from app.parsers._io import bytes_to_tempfile
from app.parsers.errors import EmptyDocumentError, UnsupportedFileTypeError
from app.parsers.registry import (
    SUPPORTED_EXTENSIONS,
    file_extension,
    file_suffix,
    get_loader_factory,
)


def is_supported(filename: str) -> bool:
    return file_extension(filename) in SUPPORTED_EXTENSIONS


def load_documents(filename: str, data: bytes) -> list[Document]:
    ext = file_extension(filename)
    if not ext:
        raise UnsupportedFileTypeError(filename, SUPPORTED_EXTENSIONS)

    factory = get_loader_factory(ext)
    if factory is None:
        raise UnsupportedFileTypeError(filename, SUPPORTED_EXTENSIONS)

    suffix = file_suffix(filename)
    with bytes_to_tempfile(data, suffix=suffix) as path:
        loader = factory(path)
        docs = loader.load()

    non_empty = [d for d in docs if (d.page_content or "").strip()]
    if not non_empty:
        raise EmptyDocumentError(filename)

    for doc in non_empty:
        doc.metadata.setdefault("source", filename)
        doc.metadata["filename"] = filename

    return non_empty


__all__ = [
    "SUPPORTED_EXTENSIONS",
    "EmptyDocumentError",
    "UnsupportedFileTypeError",
    "is_supported",
    "load_documents",
]
