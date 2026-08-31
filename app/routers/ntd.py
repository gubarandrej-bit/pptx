from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

from app.database import get_db
from app.models import NTDDocument, User
from app.auth import get_current_user, get_admin_user

router = APIRouter(prefix="/api/ntd", tags=["ntd"])

class NTDCreateSchema(BaseModel):
    code: str
    title: str
    category: str
    status: Optional[str] = "Активен"
    details: Optional[str] = ""

class NTDUpdateSchema(BaseModel):
    code: Optional[str] = None
    title: Optional[str] = None
    category: Optional[str] = None
    status: Optional[str] = None
    details: Optional[str] = None

class NTDResponseSchema(BaseModel):
    id: int
    code: str
    title: str
    category: str
    status: str
    last_verified: datetime
    details: Optional[str] = None

    class Config:
        from_attributes = True

@router.get("", response_model=List[NTDResponseSchema])
def list_ntd(
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(NTDDocument)
    if category:
        query = query.filter(NTDDocument.category == category)
    return query.all()

@router.post("", response_model=NTDResponseSchema, status_code=status.HTTP_201_CREATED)
def create_ntd(
    doc: NTDCreateSchema,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    existing = db.query(NTDDocument).filter(NTDDocument.code == doc.code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Документ с таким шифром уже существует")

    ntd = NTDDocument(
        code=doc.code,
        title=doc.title,
        category=doc.category,
        status=doc.status or "Активен",
        details=doc.details
    )
    db.add(ntd)
    db.commit()
    db.refresh(ntd)
    return ntd

@router.put("/{doc_id}", response_model=NTDResponseSchema)
def update_ntd(
    doc_id: int,
    doc_data: NTDUpdateSchema,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    ntd = db.query(NTDDocument).filter(NTDDocument.id == doc_id).first()
    if not ntd:
        raise HTTPException(status_code=404, detail="Документ НТД не найден")

    if doc_data.code is not None:
        ntd.code = doc_data.code
    if doc_data.title is not None:
        ntd.title = doc_data.title
    if doc_data.category is not None:
        ntd.category = doc_data.category
    if doc_data.status is not None:
        ntd.status = doc_data.status
    if doc_data.details is not None:
        ntd.details = doc_data.details

    ntd.last_verified = datetime.utcnow()
    db.commit()
    db.refresh(ntd)
    return ntd

@router.post("/{doc_id}/verify-status", response_model=NTDResponseSchema)
def verify_ntd_status(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    ntd = db.query(NTDDocument).filter(NTDDocument.id == doc_id).first()
    if not ntd:
        raise HTTPException(status_code=404, detail="Документ НТД не найден")

    ntd.last_verified = datetime.utcnow()
    db.commit()
    db.refresh(ntd)
    return ntd

@router.delete("/{doc_id}")
def delete_ntd(
    doc_id: int,
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    ntd = db.query(NTDDocument).filter(NTDDocument.id == doc_id).first()
    if not ntd:
        raise HTTPException(status_code=404, detail="Документ НТД не найден")

    db.delete(ntd)
    db.commit()
    return {"message": "Документ НТД успешно удален"}
