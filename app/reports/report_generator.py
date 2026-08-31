import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from typing import Dict, Any, List

class ReportGenerator:
    def __init__(self, output_dir: str = "reports_output"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def generate_docx_report(
        self,
        task_id: int,
        summary: str,
        logs: List[Dict[str, Any]],
        findings: List[Dict[str, Any]],
        files_list: List[str]
    ) -> str:
        doc = docx.Document()

        # Page Setup
        section = doc.sections[0]
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

        # Title
        title_p = doc.add_paragraph()
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = title_p.add_run(f"ОТЧЕТ О ПРОВЕРКЕ РАБОЧЕЙ ДОКУМЕНТАЦИИ № {task_id}")
        run.bold = True
        run.font.size = Pt(16)
        run.font.color.rgb = RGBColor(30, 41, 59)

        subtitle_p = doc.add_paragraph()
        subtitle_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub_run = subtitle_p.add_run("Инженерные системы и сети. Соответствие НТД РФ.")
        sub_run.font.size = Pt(11)
        sub_run.font.italic = True
        sub_run.font.color.rgb = RGBColor(100, 116, 139)

        doc.add_paragraph()

        # Section 1: Uploaded Files
        doc.add_heading("1. Исходная информация (предоставленные файлы)", level=2)
        if files_list:
            for fname in files_list:
                doc.add_paragraph(f"• {fname}", style='List Bullet')
        else:
            doc.add_paragraph("Исходные файлы не были загружены.")

        # Section 2: Verification Checklist & Status
        doc.add_heading("2. Перечень проведенных и пропущенных проверок", level=2)
        table_logs = doc.add_table(rows=1, cols=3)
        table_logs.autofit = False
        hdr_cells = table_logs.rows[0].cells
        hdr_cells[0].text = "Наименование проверки"
        hdr_cells[1].text = "Статус"
        hdr_cells[2].text = "Причина / Детали"

        for cell in hdr_cells:
            cell.paragraphs[0].runs[0].font.bold = True
            shading = parse_xml(r'<w:shd {} w:fill="2563EB"/>'.format(nsdecls('w')))
            cell._tc.get_or_add_tcPr().append(shading)
            cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)

        for l in logs:
            row_cells = table_logs.add_row().cells
            row_cells[0].text = str(l.get("check_name", ""))
            row_cells[1].text = str(l.get("status", ""))
            row_cells[2].text = str(l.get("reason", ""))

        doc.add_paragraph()

        # Section 3: Detailed Findings & Deviations
        doc.add_heading("3. Результаты аудита и выявленные замечания", level=2)
        if not findings:
            p = doc.add_paragraph("Замечаний и нарушений требований НТД не выявлено.")
            p.runs[0].font.color.rgb = RGBColor(16, 185, 129)
        else:
            table_find = doc.add_table(rows=1, cols=4)
            hdr_f = table_find.rows[0].cells
            hdr_f[0].text = "№"
            hdr_f[1].text = "Категория / Критичность"
            hdr_f[2].text = "Описание замечания"
            hdr_f[3].text = "Ссылка на НТД"

            for cell in hdr_f:
                cell.paragraphs[0].runs[0].font.bold = True
                shading = parse_xml(r'<w:shd {} w:fill="1E293B"/>'.format(nsdecls('w')))
                cell._tc.get_or_add_tcPr().append(shading)
                cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)

            for idx, f in enumerate(findings, 1):
                row_cells = table_find.add_row().cells
                row_cells[0].text = str(idx)
                row_cells[1].text = f"{f.get('type', 'Замечание')} [{f.get('severity', 'некритическое')}]"
                row_cells[2].text = str(f.get("text", ""))
                row_cells[3].text = str(f.get("ntd_ref", ""))

        doc.add_paragraph()

        # Section 4: AI Summary & Recommendations
        doc.add_heading("4. Итоговые выводы и экспертное заключение", level=2)
        doc.add_paragraph(summary)

        file_path = os.path.join(self.output_dir, f"audit_report_{task_id}.docx")
        doc.save(file_path)
        return file_path

    def generate_xlsx_report_and_sheets(
        self,
        task_id: int,
        logs: List[Dict[str, Any]],
        findings: List[Dict[str, Any]],
        vor_items: List[Dict[str, Any]],
        vom_items: List[Dict[str, Any]]
    ) -> str:
        wb = openpyxl.Workbook()

        # Sheet 1: Сводный Отчет
        ws_report = wb.active
        ws_report.title = "Отчет о проверке"

        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        border_thin = Border(
            left=Side(style='thin', color='CBD5E1'),
            right=Side(style='thin', color='CBD5E1'),
            top=Side(style='thin', color='CBD5E1'),
            bottom=Side(style='thin', color='CBD5E1')
        )

        ws_report.append(["Отчет о проверке рабочей документации №", task_id])
        ws_report.append([])
        ws_report.append(["Выполненные и пропущенные проверки"])
        ws_report.append(["Наименование проверки", "Статус", "Причина / Результат"])

        for col_idx in range(1, 4):
            cell = ws_report.cell(row=4, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font

        r_idx = 5
        for l in logs:
            ws_report.append([l.get("check_name"), l.get("status"), l.get("reason")])
            for c in range(1, 4):
                ws_report.cell(row=r_idx, column=c).border = border_thin
            r_idx += 1

        ws_report.append([])
        ws_report.append(["Реестр замечаний"])
        start_find_row = r_idx + 2
        ws_report.append(["№", "Тип", "Критичность", "Содержание замечания", "Ссылка на НТД"])

        for col_idx in range(1, 6):
            cell = ws_report.cell(row=start_find_row, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font

        r_idx = start_find_row + 1
        for idx, f in enumerate(findings, 1):
            ws_report.append([idx, f.get("type"), f.get("severity"), f.get("text"), f.get("ntd_ref")])
            for c in range(1, 6):
                ws_report.cell(row=r_idx, column=c).border = border_thin
            r_idx += 1

        # Sheet 2: Ведомость объемов работ (ВОР)
        ws_vor = wb.create_sheet(title="ВОР (Объемы работ)")
        ws_vor.append(["ВЕДОМОСТЬ ОБЪЕМОВ РАБОТ (ВОР)"])
        ws_vor.append(["№ п/п", "Наименование работ", "Ед. изм.", "Количество", "Примечание"])

        for col_idx in range(1, 6):
            cell = ws_vor.cell(row=2, column=col_idx)
            cell.fill = PatternFill(start_color="2563EB", end_color="2563EB", fill_type="solid")
            cell.font = header_font

        for idx, item in enumerate(vor_items, 1):
            ws_vor.append([item.get("pos", idx), item.get("work_name"), item.get("unit"), item.get("quantity"), item.get("note")])
            for c in range(1, 6):
                ws_vor.cell(row=idx+2, column=c).border = border_thin

        # Sheet 3: Ведомость оборудования и материалов (ВОМ)
        ws_vom = wb.create_sheet(title="ВОМ (Оборудование и материалы)")
        ws_vom.append(["ВЕДОМОСТЬ ОБОРУДОВАНИЯ И МАТЕРИАЛОВ (ВОМ)"])
        ws_vom.append(["№ п/п", "Наименование и техническая характеристика", "Тип, марка", "Ед. изм.", "Количество", "Примечание"])

        for col_idx in range(1, 7):
            cell = ws_vom.cell(row=2, column=col_idx)
            cell.fill = PatternFill(start_color="0D9488", end_color="0D9488", fill_type="solid")
            cell.font = header_font

        for idx, item in enumerate(vom_items, 1):
            ws_vom.append([item.get("pos", idx), item.get("name"), item.get("type_mark"), item.get("unit"), item.get("quantity"), item.get("note")])
            for c in range(1, 7):
                ws_vom.cell(row=idx+2, column=c).border = border_thin

        file_path = os.path.join(self.output_dir, f"audit_report_{task_id}.xlsx")
        wb.save(file_path)
        return file_path
