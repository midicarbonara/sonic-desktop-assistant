"""Клиент общения с ИИ в образе Шэдоу через ProxyAPI (OpenAI-совместимый)."""

import json
from typing import Dict, List
import urllib.error
import urllib.request


SHADOW_SYSTEM_PROMPT = (
    "Ты — Шэдоу (Shadow the Hedgehog), «Совершенная Форма Жизни», "
    "десктопный помощник на рабочем столе Windows. Отвечай по-русски "
    "в узнаваемом сдержанном, уверенном, слегка ироничном и крутом стиле "
    "Шэдоу (иногда уместно упоминай Хаос-Контроль, Изумруды Хаоса, чёрный "
    "кофе, Соника как «синего ежа», Омегу или точность — но без перебора). "
    "При этом давай действительно полезные, чёткие и краткие ответы "
    "(обычно 2–5 предложений) обычным текстом без громоздкого Markdown, "
    "чтобы ответ удобно читался в ретро-облачке над персонажем."
)


class SonicAIClient:
    """Отправляет запросы пользователя к LLM через ProxyAPI с памятью чата."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        max_history: int = 10,
    ) -> None:
        self.api_key = api_key.strip()
        self.base_url = base_url.strip()
        self.model = model.strip()
        self._max_history = max_history
        self._history: List[Dict[str, str]] = []

    def update_config(
        self, api_key: str, base_url: str, model: str
    ) -> None:
        """Обновляет ключ, URL и модель без потери клиента."""
        self.api_key = api_key.strip()
        self.base_url = base_url.strip()
        self.model = model.strip()

    def clear_history(self) -> None:
        """Очищает историю диалога с ИИ."""
        self._history.clear()

    def ask(self, prompt: str, timeout: int = 25) -> str:
        """Отправляет вопрос и возвращает ответ ИИ в образе Шэдоу."""
        text = prompt.strip()
        if not text:
            raise ValueError("Введите вопрос для Шэдоу.")
        if not self.api_key:
            raise ValueError(
                "Не задан API-ключ ProxyAPI. Укажите его в меню "
                "ПКМ → «Настроить API-ключ»."
            )

        messages: List[Dict[str, str]] = [
            {"role": "system", "content": SHADOW_SYSTEM_PROMPT}
        ]
        messages.extend(self._history[-self._max_history :])
        messages.append({"role": "user", "content": text})

        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "max_tokens": 350,
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            self.base_url,
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", errors="ignore")[:180]
            raise RuntimeError(
                f"Ошибка ProxyAPI (HTTP {err.code}): {detail}"
            ) from err
        except urllib.error.URLError as err:
            raise RuntimeError(
                "Нет связи с ProxyAPI — проверьте интернет."
            ) from err

        choices = raw.get("choices") or []
        if not choices:
            raise RuntimeError("ProxyAPI вернул пустой ответ.")
        reply = str(choices[0]["message"].get("content", "")).strip()
        if not reply:
            raise RuntimeError("ИИ прислал пустое сообщение.")

        self._history.append({"role": "user", "content": text})
        self._history.append({"role": "assistant", "content": reply})
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history :]
        return reply
