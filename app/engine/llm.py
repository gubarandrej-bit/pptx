import os
import requests
from typing import Dict, Any, List, Optional

SYSTEM_PROMPT = """Ты эксперт по рабочей и проектной документации на строительство инженерных систем в Российской Федерации.
Выполняй аудит и проверку документации строго по действующим нормативно-техническим документам (ПУЭ, СП, ГОСТ).

СТРОГИЕ ПРАВИЛА ПРОВЕРКИ:
1. Если не хватает исходных данных - НЕ НАДО НИЧЕГО ПРИДУМЫВАТЬ! Явно запроси недостающую информацию у пользователя в диалоговом окне.
2. Если какие-либо проверки документации не проводились, ОБЯЗАТЕЛЬНО сообщи об этом в диалоговом окне с указанием, что именно не проведено и по какой конкретно причине (например, отсутствие файлов схематики DWG, кабельного журнала и т.д.).
3. НЕ НАДО НИЧЕГО ПРИДУМЫВАТЬ ИЛИ ВЫДУМЫВАТЬ! Давай ответ строго как есть на основе переданных фактов и расчетов.

Формируй замечания с обязательным разделением на критические и некритические, а также ссылайся на конкретные пункты НТД.
"""

class LLMEngine:
    def __init__(self, mode: str = "local", model_name: str = "qwen2.5:7b-instruct-q4_K_M"):
        self.mode = mode.lower()  # 'local', 'cloud', 'hybrid'
        self.model_name = model_name
        self.ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
        self.cloud_api_key = os.environ.get("OPENAI_API_KEY", "")

    def generate_audit_summary(
        self,
        logs: List[Dict[str, Any]],
        findings: List[Dict[str, Any]],
        raw_text_summary: str = ""
    ) -> Dict[str, Any]:
        """
        Generates AI review summary or falls back to rule-based engine synthesis based on mode.
        """
        prompt = f"{SYSTEM_PROMPT}\n\nРезультаты инженерной проверки:\n"
        prompt += f"Выполненные / пропущенные проверки:\n"
        for l in logs:
            prompt += f"- [{l.get('status')}] {l.get('check_name')}. Причина / детали: {l.get('reason')}\n"

        prompt += f"\nВыявленные замечания и нарушения:\n"
        for f in findings:
            prompt += f"- {f.get('type')} ({f.get('severity')}): {f.get('text')} [Ссылка: {f.get('ntd_ref')}]\n"

        if raw_text_summary:
            prompt += f"\nВыдержка из исходных документов:\n{raw_text_summary[:1500]}\n"

        prompt += "\nСформируй итоговое заключение и выводы по проверке рабочей документации."

        if self.mode == "local":
            ai_response = self._call_ollama(prompt)
        elif self.mode == "cloud":
            ai_response = self._call_cloud_api(prompt)
        else: # hybrid
            ai_response = self._call_ollama(prompt)
            if not ai_response:
                ai_response = self._call_cloud_api(prompt)

        if not ai_response:
            # Fallback deterministic text generation
            ai_response = self._synthesize_deterministic_summary(logs, findings)

        return {
            "mode": self.mode,
            "model": self.model_name,
            "summary": ai_response
        }

    def _call_ollama(self, prompt: str) -> Optional[str]:
        try:
            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_ctx": 4096
                }
            }
            resp = requests.post(self.ollama_url, json=payload, timeout=5.0)
            if resp.status_code == 200:
                return resp.json().get("response")
        except Exception:
            pass
        return None

    def _call_cloud_api(self, prompt: str) -> Optional[str]:
        if not self.cloud_api_key:
            return None
        try:
            headers = {
                "Authorization": f"Bearer {self.cloud_api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.1
            }
            resp = requests.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers, timeout=10.0)
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"]
        except Exception:
            pass
        return None

    def _synthesize_deterministic_summary(self, logs: List[Dict[str, Any]], findings: List[Dict[str, Any]]) -> str:
        summary_lines = []
        summary_lines.append("### ЗАКЛЮЧЕНИЕ ПО РЕЗУЛЬТАТАМ ПРОВЕРКИ РАБОЧЕЙ ДОКУМЕНТАЦИИ\n")

        crit_count = sum(1 for f in findings if f.get("severity") == "критическое")
        non_crit_count = sum(1 for f in findings if f.get("severity") == "некритическое")
        skipped_count = sum(1 for l in logs if l.get("status") == "ПРОПУЩЕНО")

        if crit_count > 0:
            summary_lines.append(f"**Статус документации:** ТРЕБУЕТ ДОРАБОТКИ (Выявлено {crit_count} критических замечаний).")
        elif non_crit_count > 0:
            summary_lines.append(f"**Статус документации:** СОГЛАСОВАНО С ЗАМЕЧАНИЯМИ (Выявлено {non_crit_count} некритических замечаний).")
        else:
            summary_lines.append("**Статус документации:** СОГЛАСОВАНО БЕЗ ЗАМЕЧАНИЙ.")

        if skipped_count > 0:
            summary_lines.append(f"\n**ВНИМАНИЕ:** {skipped_count} проверок не было проведено из-за нехватки исходных данных. Рекомендуется запросить недостающую информацию.")

        summary_lines.append("\n**Основные замечания и рекомендации:**")
        if not findings:
            summary_lines.append("- Замечаний по представленным разделам не обнаружено.")
        else:
            for i, f in enumerate(findings, 1):
                summary_lines.append(f"{i}. [{f.get('severity').upper()}] {f.get('text')} (НТД: {f.get('ntd_ref')})")

        return "\n".join(summary_lines)
