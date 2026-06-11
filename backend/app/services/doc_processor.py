"""Document processing: parse files, split into chunks"""
import os
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from app.core.config import get_settings

settings = get_settings()


CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ".", "!", "?", ";", " ", ""],
)


async def parse_file(file_path: str, file_type: str) -> str:
    """Extract text from various file formats."""
    ext = file_type.lower()

    if ext in (".txt", ".md", ".csv", ".json", ".xml", ".html"):
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    elif ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    elif ext in (".docx", ".doc"):
        from docx import Document
        doc = Document(file_path)
        return "\n".join(p.text for p in doc.paragraphs)

    elif ext in (".xlsx", ".xls"):
        import openpyxl
        wb = openpyxl.load_workbook(file_path, data_only=True)
        text = []
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            text.append(f"=== Feuille: {sheet} ===")
            for row in ws.iter_rows(values_only=True):
                text.append(" | ".join(str(c) if c is not None else "" for c in row))
        return "\n".join(text)

    else:
        # Attempt plain text
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()


async def chunk_text(text: str) -> list[str]:
    """Split text into overlapping chunks."""
    return text_splitter.split_text(text)


async def process_document(file_path: str, filename: str) -> tuple[list[str], int]:
    """Full pipeline: parse → chunk. Returns (chunks, chunk_count)."""
    _, ext = os.path.splitext(filename)
    raw_text = await parse_file(file_path, ext)
    chunks = await chunk_text(raw_text)
    return chunks, len(chunks)
