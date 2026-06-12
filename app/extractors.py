"""The two extractors under test.

RuleExtractor is the honest baseline: label-list regexes written in good
faith against the four house layouts, the way most teams actually start.
It is not a strawman; on the layouts it was written for it scores high.
What the harness exists to measure is what happens on the layout it was
NOT written for.

LlmExtractor sends the whole document to a model with a schema-derived
prompt. The model is behind the LLM protocol (llm.py), so the pipeline
around it is testable without a key. A model failure (API error, broken
JSON) is recorded on the Extraction and scored as a miss, never raised:
an evaluation harness that crashes on a bad response would be measuring
its own fragility.
"""

import re
from dataclasses import dataclass, field

from .schema import FIELD_NAMES

# Horizontal whitespace only: a label and its value live on one line.
H = r"[^\S\n]*"

DATE = (r"(\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{4}"
        r"|[A-Za-z]+ \d{1,2}, \d{4}|\d{1,2} [A-Za-z]+ \d{4})")

MONEY_TOKEN = re.compile(r"\d[\d.,]*\d|\d")

INVOICE_NUMBER_PATTERNS = [
    rf"invoice{H}(?:no\.?|number|ref|#){H}:?{H}#?([\w/-]+)",
    rf"rechnungsnummer[^:\n]*:{H}([\w/-]+)",
    rf"invoice{H}#?{H}:?{H}#?([\w/-]+)",
]

INVOICE_DATE_LABELS = ["invoice date", "rechnungsdatum", "billing date",
                       "statement date", "issued", "date"]
DUE_DATE_LABELS = ["due date", "due by", "due"]

PO_PATTERNS = [
    rf"(?:customer{H})?po{H}(?:no\.?|number|#|:){H}:?{H}([\w/-]+)",
    rf"bestellnummer[^:\n]*:{H}([\w/-]+)",
    rf"customer{H}order{H}:?{H}([\w/-]+)",
]

TAX_LABELS = ["sales tax", "vat", "ust", "gst", "tax", "taxes"]
TOTAL_LABELS = ["total due", "balance due", "total amount due", "grand total",
                "amount charged", "gesamtbetrag", "total"]

# Lines where a generic "date" or money label must not be read from.
DISTRACTOR_WORDS = ("due", "expire", "renewal", "quote", "late fee",
                    "terms", "dated")


@dataclass
class Extraction:
    doc_id: str
    fields: dict = field(default_factory=dict)   # raw values, None = absent
    error: str | None = None                     # model crash or broken JSON


class RuleExtractor:
    name = "rules"

    def extract(self, doc_id: str, text: str) -> Extraction:
        lines = [ln for ln in text.splitlines() if ln.strip()]
        out = dict.fromkeys(FIELD_NAMES)
        out["vendor_name"] = lines[0].strip() if lines else None
        out["invoice_number"] = self._first(INVOICE_NUMBER_PATTERNS, text)
        out["invoice_date"] = self._labelled_date(INVOICE_DATE_LABELS, lines,
                                                  skip_distractors=True)
        out["due_date"] = self._labelled_date(DUE_DATE_LABELS, lines)
        out["po_number"] = self._first(PO_PATTERNS, text)
        out["currency"] = self._currency(text)
        out["tax"] = self._labelled_money(TAX_LABELS, lines)
        out["total"] = self._labelled_money(TOTAL_LABELS, lines)
        return Extraction(doc_id, out)

    @staticmethod
    def _first(patterns: list[str], text: str) -> str | None:
        for pat in patterns:
            m = re.search(pat, text, flags=re.IGNORECASE)
            if m:
                return m.group(1)
        return None

    @staticmethod
    def _labelled_date(labels: list[str], lines: list[str],
                       skip_distractors: bool = False) -> str | None:
        for label in labels:
            pat = re.compile(rf"\b{re.escape(label)}\b[^\n]*?{DATE}",
                             flags=re.IGNORECASE)
            for line in lines:
                if skip_distractors and any(w in line.casefold()
                                            for w in DISTRACTOR_WORDS):
                    continue
                m = pat.search(line)
                if m:
                    return m.group(1)
        return None

    @staticmethod
    def _labelled_money(labels: list[str], lines: list[str]) -> str | None:
        for label in labels:
            pat = re.compile(rf"\b{re.escape(label)}\b", flags=re.IGNORECASE)
            for line in lines:
                if not pat.search(line):
                    continue
                tokens = MONEY_TOKEN.findall(
                    line[pat.search(line).end():]) or MONEY_TOKEN.findall(line)
                amounts = [t for t in tokens if any(c in t for c in ".,")
                           or len(t) >= 2]
                if amounts:
                    return amounts[-1]
        return None

    @staticmethod
    def _currency(text: str) -> str | None:
        if "€" in text or re.search(r"\bEUR\b", text):
            return "EUR"
        if "£" in text or re.search(r"\bGBP\b", text):
            return "GBP"
        if "$" in text or re.search(r"\bUSD\b", text):
            return "USD"
        return None


class LlmExtractor:
    name = "claude"

    def __init__(self, llm):
        self.llm = llm

    def extract(self, doc_id: str, text: str) -> Extraction:
        try:
            raw = self.llm.extract(text)
        except Exception as exc:                       # scored, not raised
            return Extraction(doc_id, dict.fromkeys(FIELD_NAMES),
                              error=f"{type(exc).__name__}: {exc}")
        fields = {name: raw.get(name) for name in FIELD_NAMES}
        return Extraction(doc_id, fields)
