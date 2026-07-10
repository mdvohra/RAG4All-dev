import json
from pathlib import Path
from typing import Any

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document


def _flatten(value: Any, prefix: str = "") -> list[str]:
    lines: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            lines.extend(_flatten(item, path))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            path = f"{prefix}[{i}]"
            lines.extend(_flatten(item, path))
    elif value is not None:
        text = str(value).strip()
        if text:
            label = prefix or "value"
            lines.append(f"{label}: {text}")
    return lines


class JsonLoader(BaseLoader):
    def __init__(self, file_path: str) -> None:
        self.file_path = file_path

    def load(self) -> list[Document]:
        raw = Path(self.file_path).read_text(encoding="utf-8")
        data = json.loads(raw)
        lines = _flatten(data)
        content = "\n".join(lines) if lines else json.dumps(data, indent=2)
        return [
            Document(
                page_content=content,
                metadata={"source": self.file_path},
            )
        ]
