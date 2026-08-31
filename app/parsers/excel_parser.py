import openpyxl
from typing import List, Dict, Any

def parse_excel_file(file_path: str) -> Dict[str, Any]:
    wb = openpyxl.load_workbook(file_path, data_only=True)
    result = {"sheets": {}}

    cable_log = []
    specification = []

    for sheet_name in wb.sheetnames:
        sheet = wb[sheet_name]
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            continue

        sheet_data = []
        for r in rows:
            if any(cell is not None for cell in r):
                sheet_data.append([str(c) if c is not None else "" for c in r])

        result["sheets"][sheet_name] = sheet_data

        # Simple heuristic to extract cable log or specification
        sheet_lower = sheet_name.lower()
        if "кабель" in sheet_lower or "кж" in sheet_lower:
            cable_log.extend(sheet_data)
        elif "спецификац" in sheet_lower or "со" in sheet_lower:
            specification.extend(sheet_data)

    result["cable_log"] = cable_log
    result["specification"] = specification
    return result
