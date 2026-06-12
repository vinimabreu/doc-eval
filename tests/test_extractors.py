"""Both extractors: the rules baseline and the LLM wrapper."""

from app.extractors import LlmExtractor, RuleExtractor
from app.llm import ScriptedLLM
from app.schema import FIELD_NAMES

CLEAN_INVOICE = """\
Riverbed Supplies Inc.
10 Dock Street, Albany, NY

INVOICE

Invoice #: RB-1001
Invoice date: May 5, 2026
Due date: June 4, 2026
PO number: PO-777

Rope, 50m coil                    2     $40.00     $80.00

Subtotal:                  $80.00
Sales Tax (10%):            $8.00
TOTAL DUE:                 $88.00
"""


def test_rules_extract_all_fields_from_a_clean_invoice():
    out = RuleExtractor().extract("doc", CLEAN_INVOICE).fields
    assert out["vendor_name"] == "Riverbed Supplies Inc."
    assert out["invoice_number"] == "RB-1001"
    assert out["invoice_date"] == "May 5, 2026"
    assert out["due_date"] == "June 4, 2026"
    assert out["po_number"] == "PO-777"
    assert out["currency"] == "USD"
    assert out["tax"] == "8.00"
    assert out["total"] == "88.00"


def test_rules_return_none_for_absent_fields():
    text = "Acme Co.\n\nInvoice #: A-1\nDate: 2026-05-01\nTotal: $10.00\n"
    out = RuleExtractor().extract("doc", text).fields
    assert out["po_number"] is None
    assert out["due_date"] is None
    assert out["tax"] is None


def test_rules_ignore_po_box_and_quote_distractors():
    text = ("Meridian Co.\nREMIT TO: P.O. BOX 4471, CHICAGO\n"
            "Invoice #: M-9\nInvoice date: 05/01/2026\n"
            "TOTAL DUE: $5.00\n"
            "NOTE: QUOTE Q-2026-118 DATED 04/02/2026 EXPIRES SOON.\n")
    out = RuleExtractor().extract("doc", text).fields
    assert out["po_number"] is None
    assert out["invoice_date"] == "05/01/2026"


def test_llm_extractor_maps_known_fields_and_drops_extras():
    llm = ScriptedLLM([{"invoice_number": "X-1", "total": "9.99",
                        "made_up_key": "ignored"}])
    out = LlmExtractor(llm).extract("doc", "some document")
    assert out.fields["invoice_number"] == "X-1"
    assert out.fields["total"] == "9.99"
    assert "made_up_key" not in out.fields
    assert out.fields["vendor_name"] is None       # missing key reads as null
    assert out.error is None


def test_llm_extractor_records_model_failure_instead_of_raising():
    llm = ScriptedLLM([RuntimeError("api down")])
    out = LlmExtractor(llm).extract("doc", "some document")
    assert out.error == "RuntimeError: api down"
    assert all(v is None for v in out.fields.values())
    assert set(out.fields) == set(FIELD_NAMES)
