from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from openpyxl import load_workbook


class XlsxLoader(BaseLoader):
    def __init__(self, file_path: str) -> None:
        self.file_path = file_path

    def load(self) -> list[Document]:
        wb = load_workbook(self.file_path, read_only=True, data_only=True)
        docs: list[Document] = []
        try:
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                rows: list[str] = []
                for row in ws.iter_rows(values_only=True):
                    cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
                    if cells:
                        rows.append("\t".join(cells))
                if rows:
                    docs.append(
                        Document(
                            page_content="\n".join(rows),
                            metadata={"source": self.file_path, "sheet": sheet_name},
                        )
                    )
        finally:
            wb.close()
        return docs
