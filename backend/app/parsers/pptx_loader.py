from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from pptx import Presentation


class PptxLoader(BaseLoader):
    def __init__(self, file_path: str) -> None:
        self.file_path = file_path

    def load(self) -> list[Document]:
        prs = Presentation(self.file_path)
        docs: list[Document] = []
        for i, slide in enumerate(prs.slides, start=1):
            texts: list[str] = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    texts.append(shape.text.strip())
            if texts:
                docs.append(
                    Document(
                        page_content="\n".join(texts),
                        metadata={"source": self.file_path, "slide": i},
                    )
                )
        return docs
