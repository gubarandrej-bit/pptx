import pypdf
from typing import Dict, Any

def parse_pdf_file(file_path: str) -> Dict[str, Any]:
    reader = pypdf.PdfReader(file_path)
    text_content = []

    for i, page in enumerate(reader.pages):
        page_text = page.extract_text() or ""
        text_content.append(f"--- Страница {i+1} ---\n{page_text}")

    full_text = "\n".join(text_content)
    return {
        "num_pages": len(reader.pages),
        "text": full_text
    }
