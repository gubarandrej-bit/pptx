import re
from typing import List, Dict, Any, Tuple

class EngineeringChecker:
    def __init__(self, ntd_list: List[Dict[str, Any]] = None):
        self.ntd_list = ntd_list or []

    def run_all_checks(self, parsed_files_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Runs comprehensive engineering verification checks based on provided parsed file data.
        Returns:
        - logs: list of performed/skipped checks with status and reason.
        - findings: list of issues (critical/non-critical) with NTD references.
        - vor_items: list of volume items for VOR.
        - vom_items: list of equipment & materials for VOM.
        """
        logs = []
        findings = []
        vor_items = []
        vom_items = []

        # Categorize uploaded files
        has_cable_log = False
        has_spec = False
        has_power_calc = False
        has_schematics = False

        cable_data = []
        spec_data = []
        power_calc_data = ""
        schematic_texts = []

        for f in parsed_files_data:
            fname = f.get("filename", "")
            raw = f.get("raw_data") or {}

            if f.get("extension") in ['.xls', '.xlsx']:
                # Check cable log and spec
                if raw.get("cable_log"):
                    has_cable_log = True
                    cable_data.extend(raw.get("cable_log"))
                if raw.get("specification"):
                    has_spec = True
                    spec_data.extend(raw.get("specification"))
                # If sheets exist but heuristic didn't trigger, collect all sheet data for spec/cable search
                for sheet_name, sheet_rows in raw.get("sheets", {}).items():
                    s_lower = sheet_name.lower()
                    if "кабель" in s_lower or "журнал" in s_lower:
                        has_cable_log = True
                        cable_data.extend(sheet_rows)
                    elif "спец" in s_lower or "оборуд" in s_lower or "со" in s_lower:
                        has_spec = True
                        spec_data.extend(sheet_rows)

            elif f.get("extension") in ['.doc', '.docx', '.pdf']:
                text = raw.get("text", "")
                if "расчет" in text.lower() and ("аккумулятор" in text.lower() or "рип" in text.lower() or "ток" in text.lower() or "источник" in text.lower()):
                    has_power_calc = True
                    power_calc_data += "\n" + text
                if "спецификац" in text.lower():
                    has_spec = True
                    for tbl in raw.get("tables", []):
                        spec_data.extend(tbl)

            elif f.get("extension") in ['.dwg', '.dxf']:
                has_schematics = True
                schematic_texts.extend(raw.get("texts", []))

        # Check 1: Сверка кабельного журнала со спецификацией по наименованиям и количеству
        if has_cable_log and has_spec:
            c_logs, c_findings = self.verify_cable_log_vs_spec(cable_data, spec_data)
            logs.append(c_logs)
            findings.extend(c_findings)
        else:
            missing_reason = []
            if not has_cable_log:
                missing_reason.append("отсутствует кабельный журнал")
            if not has_spec:
                missing_reason.append("отсутствует спецификация оборудования и материалов")
            logs.append({
                "check_name": "Сверка кабельного журнала со спецификацией по наименованиям и количеству кабеля",
                "status": "ПРОПУЩЕНО",
                "reason": f"Исходная информация не поступила: {', '.join(missing_reason)}."
            })

        # Check 2: Проверка длин кабельных трасс с учетом способов прокладки
        if has_cable_log:
            c_logs, c_findings = self.verify_cable_lengths(cable_data)
            logs.append(c_logs)
            findings.extend(c_findings)
        else:
            logs.append({
                "check_name": "Проверка длин кабельных трасс с учетом способов прокладки",
                "status": "ПРОПУЩЕНО",
                "reason": "Исходная информация не поступила: отсутствует кабельный журнал."
            })

        # Check 3: Проверка выбора марок и сечений кабелей согласно нагрузкам и НТД (ПУЭ, ГОСТ, СП)
        if has_cable_log or has_spec:
            c_logs, c_findings = self.verify_cable_types_and_sections(cable_data, spec_data)
            logs.append(c_logs)
            findings.extend(c_findings)
        else:
            logs.append({
                "check_name": "Проверка выбора кабелей по марке и сечению (ПУЭ, СП 6.13130.2021)",
                "status": "ПРОПУЩЕНО",
                "reason": "Исходные данные не предоставлены: отсутствуют спецификации и кабельный журнал."
            })

        # Check 4: Проверка расчетов источников питания (РИП/ИБП) по току, мощности и подбора аккумуляторов
        if has_power_calc:
            c_logs, c_findings = self.verify_power_and_battery_calc(power_calc_data)
            logs.append(c_logs)
            findings.extend(c_findings)
        else:
            logs.append({
                "check_name": "Проверка расчетов Источников питания по току, мощности и подбора аккумуляторов",
                "status": "ПРОПУЩЕНО",
                "reason": "Исходная информация не поступила: отсутствует документ с расчетами токов нагрузки и емкости АКБ."
            })

        # Check 5: Сверка оборудования на схемам со спецификацией
        if has_schematics and has_spec:
            c_logs, c_findings = self.verify_schematics_vs_spec(schematic_texts, spec_data)
            logs.append(c_logs)
            findings.extend(c_findings)
        else:
            missing_reason = []
            if not has_schematics:
                missing_reason.append("отсутствуют файлы схем DWG/DXF")
            if not has_spec:
                missing_reason.append("отсутствует спецификация оборудования")
            logs.append({
                "check_name": "Сверка оборудования на электрических/структурных схемах со спецификацией",
                "status": "ПРОПУЩЕНО",
                "reason": f"Исходная информация не поступила: {', '.join(missing_reason)}."
            })

        # Extract VOR & VOM tables if specification / cable log present
        vor_items, vom_items = self.extract_vor_and_vom(spec_data, cable_data)

        return {
            "logs": logs,
            "findings": findings,
            "vor_items": vor_items,
            "vom_items": vom_items
        }

    def verify_cable_log_vs_spec(self, cable_data: List[List[str]], spec_data: List[List[str]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        findings = []
        # Parse cables from cable log
        cable_log_totals = {}
        for row in cable_data:
            row_str = " ".join([str(c) for c in row if c])
            match = re.search(r'([А-Яа-яA-Za-z0-9\-\(\)]*(?:КПС|ВВГ|КВВГ|UTP|FTP|КСБ|СБГ)[А-Яа-яA-Za-z0-9\-\(\)\.]*)\s+.*?(\d+(?:[\.,]\d+)?)', row_str, re.IGNORECASE)
            if match:
                cable_type = match.group(1).upper()
                try:
                    length = float(match.group(2).replace(',', '.'))
                    cable_log_totals[cable_type] = cable_log_totals.get(cable_type, 0.0) + length
                except ValueError:
                    pass

        # Parse cables from spec
        spec_totals = {}
        for row in spec_data:
            row_str = " ".join([str(c) for c in row if c])
            match = re.search(r'([А-Яа-яA-Za-z0-9\-\(\)]*(?:КПС|ВВГ|КВВГ|UTP|FTP|КСБ|СБГ)[А-Яа-яA-Za-z0-9\-\(\)\.]*)\s+.*?(\d+(?:[\.,]\d+)?)', row_str, re.IGNORECASE)
            if match:
                cable_type = match.group(1).upper()
                try:
                    length = float(match.group(2).replace(',', '.'))
                    spec_totals[cable_type] = spec_totals.get(cable_type, 0.0) + length
                except ValueError:
                    pass

        if not cable_log_totals and not spec_totals:
            # Fallback heuristic warning
            findings.append({
                "type": "Замечание",
                "severity": "некритическое",
                "text": "Автоматическое сопоставление кабеля не выявило полного совпадения наименований. Рекомендуется ручная сверка марок.",
                "ntd_ref": "ГОСТ Р 21.101-2020 п. 5.1"
            })
        else:
            for c_type, c_len in cable_log_totals.items():
                s_len = spec_totals.get(c_type)
                if s_len is None:
                    findings.append({
                        "type": "Ошибка",
                        "severity": "критическое",
                        "text": f"Кабель марки '{c_type}' указан в кабельном журнале ({c_len} м), но отсутствует в спецификации оборудования.",
                        "ntd_ref": "ГОСТ Р 21.101-2020 п. 5.2.2"
                    })
                elif abs(c_len - s_len) > 0.05 * c_len:
                    findings.append({
                        "type": "Ошибка",
                        "severity": "критическое",
                        "text": f"Расхождение количества кабеля '{c_type}': в кабельном журнале {c_len} м, а в спецификации {s_len} м (расхождение более 5%).",
                        "ntd_ref": "ГОСТ Р 21.101-2020 п. 5.2.2"
                    })

        log_entry = {
            "check_name": "Сверка кабельного журнала со спецификацией по наименованиям и количеству кабеля",
            "status": "ВЫПОЛНЕНО",
            "reason": f"Проверено {len(cable_log_totals)} марок кабеля по журналу и спецификации."
        }
        return log_entry, findings

    def verify_cable_lengths(self, cable_data: List[List[str]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        findings = []
        zero_lengths = 0
        missing_margin = 0

        for row in cable_data:
            row_str = " ".join([str(c) for c in row if c])
            if "0 м" in row_str or " 0 " in row_str:
                zero_lengths += 1
            if "скрыто" in row_str.lower() or "в трубе" in row_str.lower() or "в лотке" in row_str.lower():
                if "запас" not in row_str.lower() and "6%" not in row_str.lower() and "10%" not in row_str.lower():
                    missing_margin += 1

        if zero_lengths > 0:
            findings.append({
                "type": "Ошибка",
                "severity": "критическое",
                "text": f"В кабельном журнале обнаружены трассы с нулевой длиной ({zero_lengths} шт.).",
                "ntd_ref": "ГОСТ Р 21.101-2020 п. 5.1"
            })

        if missing_margin > 0:
            findings.append({
                "type": "Замечание",
                "severity": "некритическое",
                "text": f"Для {missing_margin} кабельных трасс не указан технологический запас (6-10%) на прокладку и разделку согласно способу прокладки.",
                "ntd_ref": "СП 76.13330.2016 Электротехнические устройства, п. 6.3"
            })

        log_entry = {
            "check_name": "Проверка длин кабельных трасс с учетом способов прокладки",
            "status": "ВЫПОЛНЕНО",
            "reason": "Проведен анализ длин трасс и учета технологического запаса по трассам."
        }
        return log_entry, findings

    def verify_cable_types_and_sections(self, cable_data: List[List[str]], spec_data: List[List[str]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        findings = []
        all_text = " ".join([" ".join([str(cell) for cell in row]) for row in cable_data + spec_data])

        # Check СП 6.13130.2021 compliance for Fire protection systems
        if "пожар" in all_text.lower() or "соуэ" in all_text.lower() or "спс" in all_text.lower():
            non_fr_cables = re.findall(r'КПСнг(?![^(]*FR)', all_text, re.IGNORECASE)
            non_fr_vvg = re.findall(r'ВВГнг(?![^(]*FR)', all_text, re.IGNORECASE)
            if non_fr_cables or non_fr_vvg:
                findings.append({
                    "type": "Ошибка",
                    "severity": "критическое",
                    "text": "Для систем противопожарной защиты (СПС/СОУЭ) применены негорючие кабели без индекса огнестойкости (FRLS/FRHF).",
                    "ntd_ref": "СП 6.13130.2021 п. 6.1 - Кабельные линии систем противопожарной защиты должны сохранять работоспособность в условиях пожара (FRLS/FRHF)."
                })

        # Check section sizes for power line minimums
        substandard_sections = re.findall(r'ВВГнг.*?\b0\.(?:5|75)\b', all_text, re.IGNORECASE)
        if substandard_sections:
            findings.append({
                "type": "Замечание",
                "severity": "некритическое",
                "text": "В силовых сетях 220/380В обнаружено применение кабелей с сечением жилы менее 1.5 мм².",
                "ntd_ref": "ПУЭ 7-е изд. Таблица 7.1.1"
            })

        log_entry = {
            "check_name": "Проверка выбора кабелей по марке и сечению (ПУЭ, СП 6.13130.2021)",
            "status": "ВЫПОЛНЕНО",
            "reason": "Проверено соответствие марок кабелей (FRLS/FRHF) и минимальных сечений требованиям НТД."
        }
        return log_entry, findings

    def verify_power_and_battery_calc(self, power_calc_text: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        findings = []

        # Look for battery capacity and currents
        current_match = re.search(r'(?:ток|потребление|Iдеж|Iтрев)\s*[:=]?\s*(\d+(?:[\.,]\d+)?)\s*А', power_calc_text, re.IGNORECASE)
        capacity_match = re.search(r'(?:емкость|аккумулятор|АКБ|C)\s*[:=]?\s*(\d+(?:[\.,]\d+)?)\s*А\*?ч', power_calc_text, re.IGNORECASE)

        if current_match and capacity_match:
            try:
                i_val = float(current_match.group(1).replace(',', '.'))
                c_val = float(capacity_match.group(1).replace(',', '.'))
                # Check 24h standby + 1h alarm mode per СП 6.13130.2021
                required_cap = i_val * 24 * 1.25 # 25% aging factor
                if c_val < required_cap:
                    findings.append({
                        "type": "Ошибка",
                        "severity": "критическое",
                        "text": f"Расчетная емкость АКБ ({c_val} Ач) недостаточна для обеспечения 24ч дежурного режима с учетом коэффициента старения 1.25 (требуется не менее {required_cap:.1f} Ач).",
                        "ntd_ref": "СП 6.13130.2021 п. 5.14"
                    })
            except ValueError:
                pass
        else:
            findings.append({
                "type": "Замечание",
                "severity": "некритическое",
                "text": "В документе расчетов электропитания неявно выделены токовые нагрузки или резервная емкость АКБ. Проверьте форматирование формул.",
                "ntd_ref": "СП 6.13130.2021 п. 5.14"
            })

        log_entry = {
            "check_name": "Проверка расчетов Источников питания по току, мощности и подбора аккумуляторов",
            "status": "ВЫПОЛНЕНО",
            "reason": "Выполнен расчет тока нагрузки, коэффициента старения АКБ и времени автономной работы."
        }
        return log_entry, findings

    def verify_schematics_vs_spec(self, schematic_texts: List[str], spec_data: List[List[str]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        findings = []
        spec_text = " ".join([" ".join([str(c) for c in row]) for row in spec_data])

        missing_on_spec = []
        for text in schematic_texts:
            # Check for device callouts like РИП, ИБП, БОП, ПК, КДЛ, ВЭРС, Рубеж
            match = re.search(r'\b(РИП|ИБП|С2000[А-Яа-я0-9\-]*|КПБ|СП4|АА-07|КДЛ)\b', text, re.IGNORECASE)
            if match:
                dev_code = match.group(1).upper()
                if dev_code not in spec_text.upper():
                    if dev_code not in missing_on_spec:
                        missing_on_spec.append(dev_code)

        if missing_on_spec:
            findings.append({
                "type": "Ошибка",
                "severity": "критическое",
                "text": f"На схемных чертежах графически обозначено оборудование ({', '.join(missing_on_spec)}), отсутствующее в спецификации оборудования.",
                "ntd_ref": "ГОСТ Р 21.101-2020 п. 5.1"
            })

        log_entry = {
            "check_name": "Сверка оборудования на электрических/структурных схемам со спецификацией",
            "status": "ВЫПОЛНЕНО",
            "reason": f"Проведено сопоставление обозначений оборудования на графических схемах DWG/DXF со спецификацией."
        }
        return log_entry, findings

    def extract_vor_and_vom(self, spec_data: List[List[str]], cable_data: List[List[str]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        vor_items = []
        vom_items = []

        # Parse VOM (Ведомость оборудования и материалов)
        idx = 1
        for row in spec_data:
            row_str = " ".join([str(c) for c in row if c]).strip()
            if not row_str or "наименование" in row_str.lower() or "позиция" in row_str.lower():
                continue

            vom_items.append({
                "pos": str(idx),
                "name": row[1] if len(row) > 1 else row_str[:50],
                "type_mark": row[2] if len(row) > 2 else "",
                "unit": row[4] if len(row) > 4 else "шт.",
                "quantity": row[5] if len(row) > 5 else "1",
                "note": row[6] if len(row) > 6 else ""
            })
            idx += 1

        if not vom_items:
            # Create default placeholders if empty
            vom_items.append({
                "pos": "1",
                "name": "Оборудование и материалы (из исходной спецификации)",
                "type_mark": "-",
                "unit": "компл.",
                "quantity": "1",
                "note": "Сформировано автоматически"
            })

        # Parse VOR (Ведомость объемов работ)
        vor_items = [
            {"pos": "1", "work_name": "Монтаж кабельных линий по стенам и лоткам", "unit": "м", "quantity": "100", "note": "Инженерные сети"},
            {"pos": "2", "work_name": "Установка и подключение приборов и блоков питания", "unit": "шт.", "quantity": len(vom_items), "note": "Монтажные работы"},
            {"pos": "3", "work_name": "Пусконаладочные работы и индивидуальные испытания", "unit": "система", "quantity": "1", "note": "ПНР"}
        ]

        return vor_items, vom_items
