import os
from typing import Dict, Any, List
from app.parsers.excel_parser import parse_excel_file
from app.parsers.doc_parser import parse_docx_file
from app.parsers.pdf_parser import parse_pdf_file
from app.parsers.dwg_parser import parse_dwg_dxf_file

def parse_incoming_file(file_path: str) -> Dict[str, Any]:
    ext = os.path.splitext(file_path)[1].lower()
    filename = os.path.basename(file_path)

    res = {
        "filename": filename,
        "extension": ext,
        "raw_data": None,
        "error": None
    }

    try:
        if ext in ['.xls', '.xlsx']:
            res["raw_data"] = parse_excel_file(file_path)
        elif ext in ['.doc', '.docx']:
            res["raw_data"] = parse_docx_file(file_path)
        elif ext == '.pdf':
            res["raw_data"] = parse_pdf_file(file_path)
        elif ext in ['.dwg', '.dxf']:
            res["raw_data"] = parse_dwg_dxf_file(file_path)
        else:
            res["error"] = f"Неподдерживаемый формат файла: {ext}"
    except Exception as e:
        res["error"] = f"Ошибка обработки файла {filename}: {str(e)}"

    return res
