import docx
from typing import Dict, Any, List

def parse_docx_file(file_path: str) -> Dict[str, Any]:
    doc = docx.Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

    tables_data = []
    for table in doc.tables:
        t_data = []
        for row in table.rows:
            row_vals = [cell.text.strip() for cell in row.cells]
            if any(row_vals):
                t_data.append(row_vals)
        if t_data:
            tables_data.append(t_data)

    return {
        "text": "\n".join(paragraphs),
        "paragraphs": paragraphs,
        "tables": tables_data
    }
