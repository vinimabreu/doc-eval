"""Deterministic synthetic invoice corpus with an exact golden answer set.

Five layout families:

  * acme        US office supplier, labelled columns, sales tax, discounts
  * nordwind    German freight company, bilingual labels, EU number and
                date formats (1.480,00 EUR and 14.05.2026)
  * brightside  minimal freelancer invoice, GBP, no tax, terms instead of
                a due date, invoice numbers with leading zeros
  * meridian    ALL-CAPS industrial invoice, MM/DD/YYYY dates, freight
                surcharges, tax-exempt variants, a P.O. Box in the remit
                address and a quote number in the notes as distractors
  * oneoff      six documents that follow none of the house layouts
                (a French facture, a UK consultancy invoice, an Australian
                tax invoice in AUD, a SaaS receipt, a utility statement
                and a barely formatted contractor invoice)

The first four are the layouts an extractor gets designed against. The
fifth exists because real corpora always contain a fifth layout, and the
whole point of the harness is to measure what happens when it shows up.

Every document is rendered from structured truth: amounts are computed,
then printed, then recorded, so the golden set is exact by construction.
Same SEED, same corpus, byte for byte.
"""

import json
import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

SEED = 13
ROOT = Path(__file__).resolve().parent
CENT = Decimal("0.01")

MONTHS = ["", "January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


# --- formatting helpers --------------------------------------------------------------

def q2(d: Decimal) -> Decimal:
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def fmt_us(d: Decimal) -> str:
    return f"{d:,.2f}"                       # 1,308.13


def fmt_eu(d: Decimal) -> str:
    s = f"{d:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")   # 3.522,40


def fmt_fr(d: Decimal) -> str:
    return f"{d:,.2f}".replace(",", " ").replace(".", ",")           # 2 700,00


def us_date(d: date) -> str:
    return f"{MONTHS[d.month]} {d.day}, {d.year}"                    # May 14, 2026


def pick_date(rng: random.Random) -> date:
    # Days both below and above 12, so date-format ambiguity is represented.
    return date(2026, rng.choice([3, 4, 5, 6]),
                rng.choice([3, 4, 7, 9, 11, 14, 17, 19, 22, 26]))


@dataclass
class Truth:
    vendor_name: str
    invoice_number: str
    invoice_date: date
    due_date: date | None
    po_number: str | None
    currency: str
    tax: Decimal | None
    total: Decimal

    def fields(self) -> dict:
        return {
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date.isoformat(),
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "vendor_name": self.vendor_name,
            "po_number": self.po_number,
            "currency": self.currency,
            "tax": str(self.tax) if self.tax is not None else None,
            "total": str(self.total),
        }


# --- house templates -----------------------------------------------------------------

ACME_ITEMS = [
    ("Copy paper, A4 (case)", Decimal("32.50")),
    ("Toner cartridge, black", Decimal("61.00")),
    ("Stapler, heavy duty", Decimal("23.75")),
    ("Whiteboard markers (box of 12)", Decimal("9.40")),
    ("Mailing labels (roll)", Decimal("12.85")),
    ("Desk organizer, walnut", Decimal("18.20")),
    ("Binder clips, large (box)", Decimal("4.95")),
    ("Letterhead stock (ream)", Decimal("27.30")),
]

ACME_NOTES = [
    "Customer service: (555) 014-2210, Mon-Fri 8am-5pm.",
    "Returns accepted within 30 days with original packaging.",
    "A 1.5% monthly finance charge applies to past-due balances.",
    "Contract pricing per quote QT-2026-118 issued April 2, 2026.",
]


def build_acme(rng: random.Random, used: set) -> tuple[str, Truth, str]:
    number = unique(used, lambda: f"INV-2026-{rng.randint(400, 999):04d}")
    inv_date = pick_date(rng)
    due = inv_date + timedelta(days=30) if rng.random() < 0.6 else None
    po = f"PO-{rng.randint(80000, 99999)}" if rng.random() < 0.7 else None
    items = [(d, rng.randint(1, 6), p)
             for d, p in rng.sample(ACME_ITEMS, rng.randint(2, 5))]
    subtotal = q2(sum((Decimal(q) * p for _, q, p in items), Decimal("0")))
    discount = Decimal(rng.choice(["25.00", "50.00", "75.00"])) \
        if rng.random() < 0.25 else None
    base = subtotal - (discount or Decimal("0"))
    tax = q2(base * Decimal("0.08875"))
    total = base + tax

    lines = [
        "ACME OFFICE SUPPLY LLC",
        "482 Harbor Avenue, Suite 12",
        "Portland, OR 97201",
        "",
        "INVOICE",
        "",
        f"Invoice #: {number}",
        f"Invoice date: {us_date(inv_date)}",
        f"Due date: {us_date(due)}" if due else "Terms: Net 30",
    ]
    if po:
        lines.append(f"PO number: {po}")
    lines += ["", f"{'Description':<38}{'Qty':>4}{'Unit':>12}{'Amount':>12}"]
    for desc, qty, price in items:
        lines.append(f"{desc:<38}{qty:>4}{'$' + fmt_us(price):>12}"
                     f"{'$' + fmt_us(q2(Decimal(qty) * price)):>12}")
    lines += ["", f"{'Subtotal:':>54}{'$' + fmt_us(subtotal):>12}"]
    if discount:
        lines.append(f"{'Discount (repeat customer):':>54}"
                     f"{'-$' + fmt_us(discount):>12}")
    lines += [
        f"{'Sales Tax (8.875%):':>54}{'$' + fmt_us(tax):>12}",
        f"{'TOTAL DUE:':>54}{'$' + fmt_us(total):>12}",
        "",
        f"Notes: {rng.choice(ACME_NOTES)}",
    ]
    truth = Truth("ACME OFFICE SUPPLY LLC", number, inv_date, due, po,
                  "USD", tax, total)
    return "\n".join(lines), truth, "acme"


NORDWIND_ITEMS = [
    ("Seefracht Container 20ft / Sea freight 20ft", Decimal("1480.00")),
    ("Luftfracht Zuschlag / Air freight surcharge", Decimal("240.00")),
    ("Zollabfertigung / Customs clearance", Decimal("185.50")),
    ("Lagerung pro Woche / Storage per week", Decimal("96.00")),
    ("Inlandstransport / Inland haulage", Decimal("410.00")),
]


def build_nordwind(rng: random.Random, used: set) -> tuple[str, Truth, str]:
    number = unique(used, lambda: f"NW-2026-{rng.randint(1000, 1999)}")
    inv_date = pick_date(rng)
    due = inv_date + timedelta(days=14) if rng.random() < 0.7 else None
    po = f"45{rng.randint(10000000, 99999999)}" if rng.random() < 0.6 else None
    items = [(d, rng.randint(1, 3), p)
             for d, p in rng.sample(NORDWIND_ITEMS, rng.randint(2, 4))]
    subtotal = q2(sum((Decimal(q) * p for _, q, p in items), Decimal("0")))
    tax = q2(subtotal * Decimal("0.19"))
    total = subtotal + tax

    lines = [
        "Nordwind Logistik GmbH",
        "Hafenstraße 18",
        "20457 Hamburg, Deutschland",
        "USt-IdNr.: DE 284 117 339",
        "",
        "RECHNUNG / INVOICE",
        "",
        f"Rechnungsnummer / Invoice no.: {number}",
        f"Rechnungsdatum / Invoice date: {inv_date:%d.%m.%Y}",
    ]
    if due:
        lines.append(f"Fälligkeitsdatum / Due date: {due:%d.%m.%Y}")
    if po:
        lines.append(f"Bestellnummer / PO number: {po}")
    lines += ["", f"{'Pos':<5}{'Beschreibung / Description':<46}"
                  f"{'Menge':>6}{'Einzelpreis':>15}{'Betrag':>15}"]
    for i, (desc, qty, price) in enumerate(items, 1):
        lines.append(f"{i:<5}{desc:<46}{qty:>6}{fmt_eu(price) + ' EUR':>15}"
                     f"{fmt_eu(q2(Decimal(qty) * price)) + ' EUR':>15}")
    lines += [
        "",
        f"Zwischensumme / Subtotal:  {fmt_eu(subtotal):>14} EUR",
        f"USt. 19% / VAT 19%:        {fmt_eu(tax):>14} EUR",
        f"GESAMTBETRAG / TOTAL:      {fmt_eu(total):>14} EUR",
    ]
    if not due:
        lines += ["", "Zahlbar innerhalb von 14 Tagen. / Payable within 14 days."]
    truth = Truth("Nordwind Logistik GmbH", number, inv_date, due, po,
                  "EUR", tax, total)
    return "\n".join(lines), truth, "nordwind"


BRIGHTSIDE_ITEMS = [
    ("Brand refresh, phase two", Decimal("600.00")),
    ("Icon set, 24 icons", Decimal("250.00")),
    ("Landing page design", Decimal("780.00")),
    ("Logo refinement", Decimal("320.00")),
    ("Social media kit", Decimal("450.00")),
    ("Pitch deck template", Decimal("540.00")),
]

BRIGHTSIDE_CLIENTS = ["Harper & Lane Ltd", "Fenwick Coffee Roasters",
                      "Bluedoor Property Group", "Tilley & Sons"]


def build_brightside(rng: random.Random, used: set) -> tuple[str, Truth, str]:
    number = unique(used, lambda: f"{rng.randint(40, 99):04d}")
    inv_date = pick_date(rng)
    due = inv_date + timedelta(days=14) if rng.random() < 0.5 else None
    items = rng.sample(BRIGHTSIDE_ITEMS, rng.randint(1, 3))
    total = q2(sum((p for _, p in items), Decimal("0")))

    lines = [
        "Brightside Studio",
        "14 Camden Mews, London NW1 9BX",
        "hello@brightside.studio",
        "",
        f"Invoice {number}",
        f"Date: {inv_date.isoformat()}",
        f"For: {rng.choice(BRIGHTSIDE_CLIENTS)}",
        "",
    ]
    for desc, price in items:
        lines.append(f"{desc} {'.' * (44 - len(desc))} £{fmt_us(price)}")
    lines += ["", f"Total due: £{fmt_us(total)}", ""]
    lines.append(f"Due: {due.isoformat()}" if due
                 else "Payment due within 14 days of the invoice date.")
    lines += [
        "No VAT charged: not VAT registered.",
        "Bank: Monzo, sort 04-00-04, account 91550217.",
    ]
    truth = Truth("Brightside Studio", number, inv_date, due, None,
                  "GBP", None, total)
    return "\n".join(lines), truth, "brightside"


MERIDIAN_ITEMS = [
    ("STEEL BRACKET, GALVANIZED 6IN", Decimal("14.20")),
    ("HEX BOLT KIT, GRADE 8 (100CT)", Decimal("38.75")),
    ("CONVEYOR ROLLER, 24IN", Decimal("96.50")),
    ("HYDRAULIC HOSE ASSEMBLY 3/8", Decimal("61.40")),
    ("BEARING, SEALED, 2IN BORE", Decimal("147.00")),
    ("SAFETY GUARD PANEL, MESH", Decimal("212.30")),
]


def build_meridian(rng: random.Random, used: set) -> tuple[str, Truth, str]:
    number = unique(used, lambda: f"MI-{rng.randint(70000, 79999)}")
    inv_date = pick_date(rng)
    due = inv_date + timedelta(days=30) if rng.random() < 0.8 else None
    po = f"PO-2026-{rng.randint(5000, 5999)}"
    items = [(d, rng.randint(2, 40), p)
             for d, p in rng.sample(MERIDIAN_ITEMS, rng.randint(2, 4))]
    subtotal = q2(sum((Decimal(q) * p for _, q, p in items), Decimal("0")))
    freight = Decimal(rng.choice(["180.00", "240.00", "315.00"])) \
        if rng.random() < 0.5 else None
    taxed = rng.random() < 0.6
    base = subtotal + (freight or Decimal("0"))
    tax = q2(base * Decimal("0.07")) if taxed else None
    total = base + (tax or Decimal("0"))

    lines = [
        "MERIDIAN INDUSTRIAL CO.",
        "2200 GATEWAY BLVD, GARY, IN 46402",
        "REMIT TO: P.O. BOX 4471, CHICAGO, IL 60680",
        "",
        "INVOICE",
        "",
        f"INVOICE NO: {number}            INVOICE DATE: {inv_date:%m/%d/%Y}",
        f"CUSTOMER PO: {po}" + (f"       DUE DATE: {due:%m/%d/%Y}" if due else ""),
        "TERMS: NET 30                   SHIP VIA: LTL FREIGHT",
        "",
        f"{'QTY':>4}   {'DESCRIPTION':<34}{'UNIT PRICE':>12}{'AMOUNT':>14}",
    ]
    for desc, qty, price in items:
        lines.append(f"{qty:>4}   {desc:<34}{'$' + fmt_us(price):>12}"
                     f"{'$' + fmt_us(q2(Decimal(qty) * price)):>14}")
    lines += ["", f"{'SUBTOTAL:':>52}{'$' + fmt_us(subtotal):>14}"]
    if freight:
        lines.append(f"{'FREIGHT:':>52}{'$' + fmt_us(freight):>14}")
    if taxed:
        lines.append(f"{'SALES TAX (7.000%):':>52}{'$' + fmt_us(tax):>14}")
    else:
        lines.append(f"{'TAX: EXEMPT, RESALE CERTIFICATE ON FILE':>66}")
    lines += [
        f"{'BALANCE DUE:':>52}{'$' + fmt_us(total):>14}",
        "",
        f"NOTE: QUOTE Q-2026-{rng.randint(100, 199)} DATED "
        f"{pick_date(rng):%m/%d/%Y} EXPIRES AFTER 90 DAYS.",
    ]
    truth = Truth("MERIDIAN INDUSTRIAL CO.", number, inv_date, due, po,
                  "USD", tax, total)
    return "\n".join(lines), truth, "meridian"


# --- the fifth layout: six one-off documents -----------------------------------------

def build_oneoffs() -> list[tuple[str, Truth, str]]:
    docs = []

    # 1. French facture. DMY dates with day <= 12, space as thousands
    # separator: every locale-blind assumption breaks at once.
    text = "\n".join([
        "Atelier Roux SARL",
        "8 rue des Vinaigriers, 75010 Paris",
        "SIRET 514 228 706 00031",
        "",
        "FACTURE N° F-2026-83",
        "Date d'émission : 05/04/2026",
        "Échéance : 05/05/2026",
        "Référence commande : AR-7741",
        "",
        "Prestation de conseil, 3 jours ............ 2 250,00 €",
        "TVA 20% : 450,00 €",
        "Total TTC : 2 700,00 €",
    ])
    docs.append((text, Truth("Atelier Roux SARL", "F-2026-83",
                             date(2026, 4, 5), date(2026, 5, 5), "AR-7741",
                             "EUR", Decimal("450.00"), Decimal("2700.00")),
                 "oneoff"))

    # 2. UK consultancy. Slashes inside the invoice number, "Amount
    # payable" instead of any label containing "total".
    text = "\n".join([
        "Greywell Associates LLP",
        "Registered in England no. 0C414880",
        "",
        "Invoice ref: GA/2026/019",
        "Issued: 14 May 2026",
        "Payment terms: 30 days from date of issue",
        "",
        "Regulatory readiness review, fixed fee     £4,000.00",
        "VAT (20%)                                    £800.00",
        "Amount payable                             £4,800.00",
    ])
    docs.append((text, Truth("Greywell Associates LLP", "GA/2026/019",
                             date(2026, 5, 14), None, None,
                             "GBP", Decimal("800.00"), Decimal("4800.00")),
                 "oneoff"))

    # 3. Australian tax invoice. AUD behind a dollar sign, DMY slashes.
    text = "\n".join([
        "Southern Cross Tooling Pty Ltd",
        "ABN 53 004 085 616",
        "",
        "TAX INVOICE",
        "Invoice: SCT-3308",
        "Date: 14/05/2026",
        "Customer order: WO-2210",
        "",
        "Carbide end mill set ................. A$640.00",
        "Regrind service, 12 tools ............ A$540.00",
        "GST 10%: A$118.00",
        "TOTAL inc GST: A$1,298.00",
        "Payment due 30 days from invoice date.",
    ])
    docs.append((text, Truth("Southern Cross Tooling Pty Ltd", "SCT-3308",
                             date(2026, 5, 14), None, "WO-2210",
                             "AUD", Decimal("118.00"), Decimal("1298.00")),
                 "oneoff"))

    # 4. SaaS receipt. A future charge in the renewal note is a planted
    # distractor: same shape as the real amount and date.
    text = "\n".join([
        "Cloudpine Inc.",
        "100 Congress Ave, Austin, TX 78701",
        "",
        "Receipt / Invoice #CP-558820",
        "Billing date: 2026-05-03",
        "Plan: Teams, annual, 12 seats",
        "",
        "Amount charged: $59.00",
        "Paid by card ending 4242.",
        "Auto-renewal: your card will be charged $59.00 on 2027-05-03.",
    ])
    docs.append((text, Truth("Cloudpine Inc.", "CP-558820",
                             date(2026, 5, 3), None, None,
                             "USD", None, Decimal("59.00")),
                 "oneoff"))

    # 5. Utility statement. An account number sits right next to the
    # statement number, and a late fee sits right under the total.
    text = "\n".join([
        "Lakeshore Power & Light",
        "PO Box 900, Cleveland, OH 44101",
        "",
        "Account number: 7733-481-002",
        "Statement number: 88301124",
        "Statement date: May 3, 2026",
        "Due by: May 24, 2026",
        "",
        "Electricity supply, April: $176.25",
        "Delivery charges: $20.00",
        "Taxes: $18.12",
        "Total amount due: $214.37",
        "",
        "A late fee of $10.00 applies after the due date.",
    ])
    docs.append((text, Truth("Lakeshore Power & Light", "88301124",
                             date(2026, 5, 3), date(2026, 5, 24), None,
                             "USD", Decimal("18.12"), Decimal("214.37")),
                 "oneoff"))

    # 6. Contractor invoice, barely formatted, lower case, dot leaders.
    text = "\n".join([
        "J. Alvarez Roofing",
        "licensed + insured, lic. C-39 884512",
        "",
        "invoice #27 - june 2, 2026",
        "job: 1182 Mapleview Dr, shingle repair",
        "",
        "labor ............. $480.00",
        "materials ......... $263.50",
        "total ............. $743.50",
        "",
        "thanks! please pay within 10 days. checks payable to J. Alvarez.",
    ])
    docs.append((text, Truth("J. Alvarez Roofing", "27",
                             date(2026, 6, 2), None, None,
                             "USD", None, Decimal("743.50")),
                 "oneoff"))

    return docs


# --- assembly ------------------------------------------------------------------------

def unique(used: set, make) -> str:
    while True:
        candidate = make()
        if candidate not in used:
            used.add(candidate)
            return candidate


def build_corpus() -> list[tuple[str, Truth, str]]:
    rng = random.Random(SEED)
    used: set = set()
    docs = []
    for builder, count in [(build_acme, 14), (build_nordwind, 11),
                           (build_brightside, 9), (build_meridian, 10)]:
        for _ in range(count):
            docs.append(builder(rng, used))
    docs.extend(build_oneoffs())
    rng.shuffle(docs)
    return docs


def main(out_dir: Path = ROOT) -> None:
    docs_dir = out_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    golden = {}
    for i, (text, truth, template) in enumerate(build_corpus(), 1):
        doc_id = f"inv-{i:03d}"
        (docs_dir / f"{doc_id}.txt").write_text(text + "\n", encoding="utf-8")
        golden[doc_id] = {"template": template, "fields": truth.fields()}
    (out_dir / "golden.json").write_text(
        json.dumps(golden, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    templates = [g["template"] for g in golden.values()]
    print(f"wrote {len(golden)} documents to {docs_dir}")
    for t in ["acme", "nordwind", "brightside", "meridian", "oneoff"]:
        print(f"  {t}: {templates.count(t)}")


if __name__ == "__main__":
    main()
