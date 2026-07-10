class UnsupportedFileTypeError(ValueError):
    def __init__(self, filename: str, supported: tuple[str, ...]) -> None:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "unknown"
        supported_list = ", ".join(sorted(supported))
        super().__init__(f"Unsupported file type '.{ext}'. Supported: {supported_list}")
        self.filename = filename
        self.supported = supported


class EmptyDocumentError(ValueError):
    def __init__(self, filename: str) -> None:
        super().__init__(f"No text could be extracted from '{filename}'")
        self.filename = filename
