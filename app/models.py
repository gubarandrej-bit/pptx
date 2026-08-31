from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="user")  # 'admin' or 'user'
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class NTDDocument(Base):
    __tablename__ = "ntd_documents"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, index=True, nullable=False)  # e.g., "ПУЭ 7", "СП 6.13130.2021"
    title = Column(String, nullable=False)
    category = Column(String, nullable=False)  # e.g., "Электроснабжение", "Пожарные системы"
    status = Column(String, default="Активен")  # 'Активен', 'Заменен', 'Отменен'
    last_verified = Column(DateTime, default=datetime.utcnow)
    details = Column(Text, nullable=True)

class AuditTask(Base):
    __tablename__ = "audit_tasks"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    mode = Column(String, default="local")  # 'local', 'cloud', 'hybrid'
    ai_model = Column(String, default="qwen2.5:7b-instruct-q4_K_M")
    status = Column(String, default="completed")  # 'pending', 'processing', 'completed', 'failed'
    input_files = Column(JSON, nullable=True)  # List of file names
    logs = Column(JSON, nullable=True)  # Logs of checks executed/skipped

    reports = relationship("AuditReport", back_populates="task", cascade="all, delete-orphan")

class AuditReport(Base):
    __tablename__ = "audit_reports"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("audit_tasks.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    summary = Column(Text, nullable=True)
    findings = Column(JSON, nullable=True)  # Array of {type, text, ntd_ref, severity}
    vor_data = Column(JSON, nullable=True)  # Ведомость объемов работ
    vom_data = Column(JSON, nullable=True)  # Ведомость оборудования и материалов
    docx_path = Column(String, nullable=True)
    xlsx_path = Column(String, nullable=True)

    task = relationship("AuditTask", back_populates="reports")
