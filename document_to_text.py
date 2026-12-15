from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from PyPDF2 import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".md", ".txt"}


def _pdf_to_text(input_path):
    reader = PdfReader(str(input_path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _docx_to_text(input_path):
    document = Document(str(input_path))
    sections = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            sections.append("\t".join(cell.text.strip() for cell in row.cells))
    return "\n".join(sections)


def _xlsx_to_text(input_path):
    workbook = load_workbook(input_path, read_only=True, data_only=True)
    sections = []
    for worksheet in workbook.worksheets:
        sections.append(f"Sheet: {worksheet.title}")
        for row in worksheet.iter_rows(values_only=True):
            values = ["" if value is None else str(value) for value in row]
            if any(values):
                sections.append("\t".join(values))
    return "\n".join(sections)


def extract_document_text(input_path, output_path):
    """Extract supported document content into the shared TXT index file."""
    input_path = Path(input_path)
    output_path = Path(output_path)
    extension = input_path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported document type. Supported types: {supported}")

    if extension == ".pdf":
        text = _pdf_to_text(input_path)
    elif extension == ".docx":
        text = _docx_to_text(input_path)
    elif extension == ".xlsx":
        text = _xlsx_to_text(input_path)
    else:
        text = input_path.read_text(encoding="utf-8")

    output_path.write_text(text, encoding="utf-8")
    return output_path, len(text)
