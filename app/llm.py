"""The only module that talks to Claude.

The extraction prompt is built from the schema, so the prompt and the
scorer can never disagree about what the fields mean. The model sits
behind a Protocol, so every test in the suite runs against a ScriptedLLM:
no key, no network, fully deterministic.
"""

import json
import re
from typing import Protocol

from . import config
from .schema import FIELDS

EXTRACT_SYSTEM = (
    "You extract fields from one invoice document. Reply with a single "
    "JSON object and nothing else. The keys, in this order:\n\n"
    + "\n".join(f"- {f.name}: {f.description}" for f in FIELDS)
    + "\n\nRules:\n"
    "- Dates as YYYY-MM-DD. Read day/month order from the document's "
    "locale (a German or French document writes day first).\n"
    "- Amounts as plain numbers with a dot decimal separator and no "
    "currency symbol or thousands separators, e.g. 1308.13.\n"
    "- currency as an ISO 4217 code, e.g. USD, EUR, GBP, AUD.\n"
    "- Text fields copied exactly as printed, including leading zeros.\n"
    "- If a field is not printed on the document, use null. Never infer "
    "or compute a value that is not on the page: payment terms are not "
    "a due date, and a tax exemption is not a tax amount.\n"
)


class LLM(Protocol):
    def extract(self, document: str) -> dict: ...


class ClaudeLLM:
    def __init__(self, model: str | None = None):
        from anthropic import Anthropic   # lazy: tests load without the SDK

        self._client = Anthropic()
        self._model = model or config.ANTHROPIC_MODEL

    def extract(self, document: str) -> dict:
        message = self._client.messages.create(
            model=self._model, max_tokens=500, system=EXTRACT_SYSTEM,
            messages=[{"role": "user", "content": document}])
        return extract_json(message.content[0].text)


def extract_json(text: str) -> dict:
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError(f"no JSON in model response: {text[:120]!r}")
    return json.loads(text[start:end + 1])


class ScriptedLLM:
    """Test double: returns pre-scripted extractions in order.

    An entry that is an Exception instance is raised instead, so tests can
    script API failures as easily as successes.
    """

    def __init__(self, responses: list):
        self._responses = list(responses)
        self.documents_seen: list[str] = []

    def extract(self, document: str) -> dict:
        self.documents_seen.append(document)
        response = self._responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response
