from app.database import engine, Base, SessionLocal
from app.models import User, NTDDocument
from passlib.context import CryptContext
from datetime import datetime

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def init_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # Check if admin user exists
    admin = db.query(User).filter(User.username == "admin").first()
    if not admin:
        hashed = pwd_context.hash("admin123")
        admin_user = User(
            username="admin",
            hashed_password=hashed,
            role="admin",
            is_active=True
        )
        db.add(admin_user)

    # Check if initial NTD base exists
    if db.query(NTDDocument).count() == 0:
        initial_ntd = [
            NTDDocument(code="ПУЭ Глава 1.3", title="Выбор проводников по нагреву, плотности тока и по условиям коронения", category="Электроснабжение", status="Активен", details="Правила устройства электроустановок. Сечения кабелей и токовые нагрузки."),
            NTDDocument(code="ПУЭ Глава 3.1", title="Защита электрических сетей напряжением до 1000 В", category="Электроснабжение", status="Активен", details="Выбор аппаратов защиты по постоянному и переменному току."),
            NTDDocument(code="СП 6.13130.2021", title="Системы противопожарной защиты. Электрооборудование. Требования пожарной безопасности", category="Пожарные системы", status="Активен", details="Кабельные линии СПЗ, огнестойкость FRLS/FRHF, время работы от АКБ."),
            NTDDocument(code="СП 484.1311500.2020", title="Системы противопожарной защиты. Системы пожарной сигнализации и автоматизация систем противопожарной защиты", category="Пожарные системы", status="Активен", details="Проектирование СПС, зон контроля пожарной сигнализации (ЗКПС), расстановка извещателей."),
            NTDDocument(code="СП 3.13130.2009", title="Системы противопожарной защиты. Система оповещения и управления эвакуацией людей при пожаре", category="Пожарные системы", status="Активен", details="Типы СОУЭ, уровень звукового давления, расчет мощности звуковых вещателей."),
            NTDDocument(code="ГОСТ Р 56571-2015", title="Слаботочные системы. Кабельные системы", category="Сети связи", status="Активен", details="Структурированные кабельные системы (СКС), нормативы длины линий до 90м/100м."),
            NTDDocument(code="ГОСТ Р 51558-2014", title="Средства и системы охранные телевизионные. Технические требования и методы испытаний", category="Видеонаблюдение", status="Активен", details="Требования к видеокамерам, серверам записи и электропитанию."),
            NTDDocument(code="ГОСТ Р 51241-2008", title="Средства и системы контроля и управления доступом. Классификация. Общие технические требования", category="СКУД", status="Активен", details="Идентификация, контроллеры, преграждающие устройства."),
            NTDDocument(code="ГОСТ 21.1101-2013", title="Основные требования к проектной и рабочей документации", category="Общие", status="Заменен", details="Заменен на ГОСТ Р 21.101-2020."),
            NTDDocument(code="ГОСТ Р 21.101-2020", title="Система проектной документации для строительства. Основные требования к проектной и рабочей документации", category="Общие", status="Активен", details="Состав проектной и рабочей документации, правила оформления спецификаций и схем.")
        ]
        db.add_all(initial_ntd)

    db.commit()
    db.close()

if __name__ == "__main__":
    init_db()
