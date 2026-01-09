import io
import re
from pathlib import Path
from typing import Optional
import PyPDF2
from docx import Document
from pptx import Presentation


def extract_text_from_txt(file_content: bytes) -> str:
    """Extract text from TXT file."""
    try:
        return file_content.decode('utf-8')
    except UnicodeDecodeError:
        return file_content.decode('cp949', errors='ignore')


def extract_text_from_docx(file_content: bytes) -> str:
    """Extract text from DOCX file."""
    doc = Document(io.BytesIO(file_content))
    paragraphs = []
    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text.strip())
    return '\n\n'.join(paragraphs)


def extract_text_from_pptx(file_content: bytes) -> str:
    """Extract text from PPTX file."""
    prs = Presentation(io.BytesIO(file_content))
    text_parts = []
    for slide in prs.slides:
        slide_text = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                slide_text.append(shape.text.strip())
        if slide_text:
            text_parts.append('\n'.join(slide_text))
    return '\n\n'.join(text_parts)


def extract_text_from_pdf(file_content: bytes) -> str:
    """Extract text from PDF file."""
    pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_content))
    text_parts = []
    for page in pdf_reader.pages:
        text = page.extract_text()
        if text and text.strip():
            text_parts.append(text.strip())
    return '\n\n'.join(text_parts)


def extract_text(file_content: bytes, filename: str) -> str:
    """Extract text from uploaded file based on extension."""
    ext = Path(filename).suffix.lower()
    
    supported = ['.txt', '.docx', '.pptx', '.pdf']
    
    if ext == '.txt':
        return extract_text_from_txt(file_content)
    elif ext == '.docx':
        return extract_text_from_docx(file_content)
    elif ext == '.pptx':
        return extract_text_from_pptx(file_content)
    elif ext == '.pdf':
        return extract_text_from_pdf(file_content)
    else:
        raise ValueError(
            f"지원하지 않는 파일 형식입니다: '{ext}'\n"
            f"지원 형식: {', '.join(supported)}\n"
            f"파일명: {filename}"
        )


def get_supported_extensions() -> list:
    """Return list of supported file extensions."""
    return ['.txt', '.docx', '.pptx', '.pdf']
