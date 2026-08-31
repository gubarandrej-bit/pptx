import os
import shutil
from typing import List, Optional
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from app.database import get_db
from app.models import AuditTask, AuditReport, User, NTDDocument
from app.auth import get_current_user
from app.parsers import parse_incoming_file
from app.engine.checker import EngineeringChecker
from app.engine.llm import LLMEngine
from app.reports.report_generator import ReportGenerator

router = APIRouter(prefix="/api/audit", tags=["audit"])
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
report_gen = ReportGenerator()

class AuditTaskResponse(BaseModel):
    id: int
    created_at: datetime
    mode: str
    ai_model: str
    status: str
    input_files: Optional[List[str]] = []
    logs: Optional[List[dict]] = []

    class Config:
        from_attributes = True

class AuditReportResponse(BaseModel):
    id: int
    task_id: int
    created_at: datetime
    summary: str
    findings: List[dict]
    vor_data: List[dict]
    vom_data: List[dict]
    docx_path: Optional[str]
    xlsx_path: Optional[str]

    class Config:
        from_attributes = True

@router.post("/run")
async def run_audit(
    files: List[UploadFile] = File(...),
    mode: str = Form("local"),
    ai_model: str = Form("qwen2.5:7b-instruct-q4_K_M"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    saved_file_paths = []
    file_names = []

    for file in files:
        safe_filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
        file_path = os.path.join(UPLOAD_DIR, safe_filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        saved_file_paths.append(file_path)
        file_names.append(file.filename)

    # Parse uploaded files
    parsed_results = []
    for fpath in saved_file_paths:
        parsed_data = parse_incoming_file(fpath)
        parsed_results.append(parsed_data)

    # Get active NTD list from DB
    ntds = db.query(NTDDocument).filter(NTDDocument.status == "Активен").all()
    ntd_list = [{"code": n.code, "title": n.title, "category": n.category} for n in ntds]

    # Run engineering checks
    checker = EngineeringChecker(ntd_list=ntd_list)
    audit_results = checker.run_all_checks(parsed_results)

    logs = audit_results["logs"]
    findings = audit_results["findings"]
    vor_items = audit_results["vor_items"]
    vom_items = audit_results["vom_items"]

    # Run AI module
    llm = LLMEngine(mode=mode, model_name=ai_model)
    ai_summary_res = llm.generate_audit_summary(logs=logs, findings=findings)
    summary_text = ai_summary_res["summary"]

    # Save AuditTask to DB
    task = AuditTask(
        mode=mode,
        ai_model=ai_model,
        status="completed",
        input_files=file_names,
        logs=logs
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # Generate Report Documents
    docx_file = report_gen.generate_docx_report(
        task_id=task.id,
        summary=summary_text,
        logs=logs,
        findings=findings,
        files_list=file_names
    )

    xlsx_file = report_gen.generate_xlsx_report_and_sheets(
        task_id=task.id,
        logs=logs,
        findings=findings,
        vor_items=vor_items,
        vom_items=vom_items
    )

    # Save AuditReport to DB
    report = AuditReport(
        task_id=task.id,
        summary=summary_text,
        findings=findings,
        vor_data=vor_items,
        vom_data=vom_items,
        docx_path=docx_file,
        xlsx_path=xlsx_file
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return {
        "task_id": task.id,
        "mode": mode,
        "ai_model": ai_model,
        "logs": logs,
        "findings": findings,
        "summary": summary_text,
        "vor_data": vor_items,
        "vom_data": vom_items,
        "docx_url": f"/api/audit/report/{report.id}/download/docx",
        "xlsx_url": f"/api/audit/report/{report.id}/download/xlsx"
    }

@router.get("/history", response_model=List[AuditTaskResponse])
def get_audit_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return db.query(AuditTask).order_by(AuditTask.created_at.desc()).all()

@router.get("/report/{report_id}")
def get_report_detail(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    rep = db.query(AuditReport).filter(AuditReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Отчет не найден")
    return rep

@router.get("/report/task/{task_id}")
def get_report_by_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    rep = db.query(AuditReport).filter(AuditReport.task_id == task_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Отчет по данной проверке не найден")
    return rep

@router.get("/report/{report_id}/download/docx")
def download_docx(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    rep = db.query(AuditReport).filter(AuditReport.id == report_id).first()
    if not rep or not rep.docx_path or not os.path.exists(rep.docx_path):
        raise HTTPException(status_code=404, detail="Файл отчета DOCX не найден")
    return FileResponse(
        rep.docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"Audit_Report_{rep.task_id}.docx"
    )

@router.get("/report/{report_id}/download/xlsx")
def download_xlsx(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    rep = db.query(AuditReport).filter(AuditReport.id == report_id).first()
    if not rep or not rep.xlsx_path or not os.path.exists(rep.xlsx_path):
        raise HTTPException(status_code=404, detail="Файл отчета XLSX не найден")
    return FileResponse(
        rep.xlsx_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"Audit_Report_VOR_VOM_{rep.task_id}.xlsx"
    )

@router.delete("/task/{task_id}")
def delete_audit_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    task = db.query(AuditTask).filter(AuditTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Запись проверки не найдена")

    db.delete(task)
    db.commit()
    return {"message": "Проверка и связанные отчеты успешно удалены"}
