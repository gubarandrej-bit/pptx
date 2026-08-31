import os
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, SessionLocal
from app.models import User, NTDDocument
from app.auth import get_password_hash
from app.engine.checker import EngineeringChecker
from app.reports.report_generator import ReportGenerator

client = TestClient(app)

@pytest.fixture(scope="module")
def test_setup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # Ensure test admin user exists
    test_user = db.query(User).filter(User.username == "test_admin").first()
    if not test_user:
        user = User(
            username="test_admin",
            hashed_password=get_password_hash("password123"),
            role="admin",
            is_active=True
        )
        db.add(user)
        db.commit()
    db.close()
    yield
    # Cleanup if needed

def test_login(test_setup):
    response = client.post(
        "/api/users/login",
        data={"username": "test_admin", "password": "password123"}
    )
    assert response.status_code == 200
    json_data = response.json()
    assert "access_token" in json_data
    assert json_data["username"] == "test_admin"
    assert json_data["role"] == "admin"

def test_ntd_list(test_setup):
    login_res = client.post(
        "/api/users/login",
        data={"username": "test_admin", "password": "password123"}
    )
    token = login_res.json()["access_token"]

    response = client.get("/api/ntd", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    docs = response.json()
    assert isinstance(docs, list)
    assert len(docs) > 0

def test_engineering_checker_logic():
    checker = EngineeringChecker()
    parsed_sample = [
        {
            "filename": "cable_log.xlsx",
            "extension": ".xlsx",
            "raw_data": {
                "cable_log": [
                    ["1", "Кабель КПСнг(A)-FRLS 2x2x0.75", "100 м", "в лотке"],
                    ["2", "Кабель ВВГнг-LS 3x1.5", "0 м", "скрыто"]
                ],
                "specification": [
                    ["1", "Кабель КПСнг(A)-FRLS 2x2x0.75", "КПСнг(A)-FRLS", "м", "м", "100", ""]
                ]
            }
        },
        {
            "filename": "calc.docx",
            "extension": ".docx",
            "raw_data": {
                "text": "Расчет электропитания РИП-12. Ток потребления 2.0 А. Емкость аккумуляторов АКБ 17 Ач."
            }
        }
    ]

    res = checker.run_all_checks(parsed_sample)
    assert "logs" in res
    assert "findings" in res
    assert len(res["logs"]) == 5
    # Should detect 0 length cable and battery undercapacity (2A * 24h * 1.25 = 60Ah vs 17Ah provided)
    critical_findings = [f for f in res["findings"] if f["severity"] == "критическое"]
    assert len(critical_findings) > 0

def test_report_generation(tmp_path):
    gen = ReportGenerator(output_dir=str(tmp_path))
    docx_file = gen.generate_docx_report(
        task_id=999,
        summary="Тестовое заключение",
        logs=[{"check_name": "Тестовая проверка", "status": "ВЫПОЛНЕНО", "reason": "OK"}],
        findings=[{"type": "Замечание", "severity": "некритическое", "text": "Тест", "ntd_ref": "ГОСТ 1"}],
        files_list=["test.xlsx"]
    )
    assert os.path.exists(docx_file)

    xlsx_file = gen.generate_xlsx_report_and_sheets(
        task_id=999,
        logs=[{"check_name": "Тестовая проверка", "status": "ВЫПОЛНЕНО", "reason": "OK"}],
        findings=[{"type": "Замечание", "severity": "некритическое", "text": "Тест", "ntd_ref": "ГОСТ 1"}],
        vor_items=[{"pos": "1", "work_name": "Монтаж", "unit": "м", "quantity": "10", "note": ""}],
        vom_items=[{"pos": "1", "name": "Извещатель", "type_mark": "ИП", "unit": "шт", "quantity": "5", "note": ""}]
    )
    assert os.path.exists(xlsx_file)
