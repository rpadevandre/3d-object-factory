"""Cliente LLM (Anthropic) con modo mock para desarrollo sin API key.

Los agentes piden SIEMPRE JSON estructurado; aqui se centraliza el parseo robusto.
"""
import json
import re
from typing import Any

from factory.settings import get_settings


class LLMClient:
    def __init__(self, cheap: bool = False):
        s = get_settings()
        self.model = s.llm_model_cheap if cheap else s.llm_model
        self.api_key = s.anthropic_api_key
        self._client = None
        if self.api_key:
            from anthropic import AsyncAnthropic
            self._client = AsyncAnthropic(api_key=self.api_key)

    @property
    def is_mock(self) -> bool:
        return self._client is None

    async def complete_json(self, system: str, user: str,
                            mock_response: Any = None, max_tokens: int = 2000) -> Any:
        """Pide al modelo una respuesta SOLO-JSON y la parsea.

        Si no hay API key, devuelve mock_response (permite correr la fabrica
        end-to-end en modo demo).
        """
        if self.is_mock:
            return mock_response
        resp = await self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system + "\nResponde UNICAMENTE con JSON valido, sin markdown ni preambulo.",
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        return self._parse_json(text)

    @staticmethod
    def _parse_json(text: str) -> Any:
        text = re.sub(r"```(?:json)?|```", "", text).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # ultimo recurso: extraer el primer bloque {...} o [...]
            m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
            if m:
                return json.loads(m.group(1))
            raise
