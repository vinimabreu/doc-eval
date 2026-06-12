"""The extraction schema: the one list every other module derives from.

The generator writes golden values for these fields, both extractors must
produce them, the normalizer knows their types, the scorer knows which are
nullable, and the LLM prompt is built from the descriptions. Add a field
here and the whole pipeline follows; there is no second place to update.

Nullable fields are the interesting ones. A field that is sometimes absent
turns extraction into a detection problem: the extractor can be wrong by
inventing a value that is not on the page, not just by misreading one that
is. That is why nullable fields get precision and recall, not only accuracy.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    name: str
    kind: str        # "text" | "date" | "money" | "currency"
    nullable: bool
    description: str  # goes verbatim into the extraction prompt


FIELDS = [
    Field("invoice_number", "text", False,
          "the invoice's own identifier, copied exactly as printed, "
          "including any leading zeros"),
    Field("invoice_date", "date", False,
          "the date the invoice was issued"),
    Field("due_date", "date", True,
          "the payment due date, ONLY when an explicit date is printed; "
          "terms like 'Net 30' or 'payable within 14 days' are not a due "
          "date and must yield null"),
    Field("vendor_name", "text", False,
          "the company that issued the invoice, not the customer it bills"),
    Field("po_number", "text", True,
          "the customer's purchase order reference, if one is printed"),
    Field("currency", "currency", False,
          "the ISO 4217 code of the currency the invoice charges in"),
    Field("tax", "money", True,
          "the tax amount, ONLY when a tax amount is printed; 'tax exempt' "
          "or 'not VAT registered' must yield null"),
    Field("total", "money", False,
          "the final amount payable, after tax, discounts and surcharges"),
]

FIELD_NAMES = [f.name for f in FIELDS]
BY_NAME = {f.name: f for f in FIELDS}
NULLABLE_NAMES = [f.name for f in FIELDS if f.nullable]
