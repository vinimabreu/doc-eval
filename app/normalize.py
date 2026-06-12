"""Canonicalize values before comparing them.

Without this layer the scorer lies. "May 14, 2026" and "2026-05-14" are the
same date; "$1,308.13" and "1308.13" are the same amount; "3.522,40 EUR" is
not 3.52. An eval that string-compares raw values reports formatting
disagreements as extraction errors, and the numbers it prints stop meaning
anything. So both golden and predicted values pass through here first, and
only the canonical forms are compared.

Policies live here on purpose, written down once:

  * dates with dots are day.month.year (the only locale that prints them);
  * dates with slashes are tried month/day/year first, then day/month/year
    when the first read is impossible (month 14 does not exist). A French
    05/04/2026 with both parts below 13 stays genuinely ambiguous, and the
    corpus contains one so the report shows what that costs;
  * a single separator followed by exactly two digits is a decimal mark,
    anything else is a thousands mark;
  * values that cannot be parsed are returned as collapsed raw text: they
    will not match a canonical golden value, which is the correct score
    for an unreadable extraction, and nothing crashes.
"""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

NONE_WORDS = {"", "null", "none", "n/a", "na", "-", "not present", "absent"}

CURRENCY_MAP = {
    "$": "USD", "us$": "USD", "usd": "USD",
    "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR",
    "£": "GBP", "gbp": "GBP",
    "a$": "AUD", "au$": "AUD", "aud": "AUD",
}

DATE_FORMATS = ["%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%d.%m.%Y",
                "%m/%d/%Y", "%d/%m/%Y", "%d %B %Y", "%d %b %Y"]


def collapse(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def norm_text(raw: str) -> str:
    return collapse(raw).casefold()


def norm_date(raw: str) -> str:
    s = collapse(raw)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return norm_text(s)


def norm_money(raw: str) -> str:
    s = collapse(raw)
    s = re.sub(r"(?i)\b(eur|usd|gbp|aud)\b", "", s)
    s = re.sub(r"[€£$]|a\$|us\$|\s", "", s, flags=re.IGNORECASE)
    s = s.strip("+")
    negative = s.startswith("-")
    s = s.lstrip("-")
    if not re.fullmatch(r"[\d.,]+", s or ""):
        return norm_text(raw)
    if "." in s and "," in s:
        decimal_sep = "." if s.rindex(".") > s.rindex(",") else ","
        thousands_sep = "," if decimal_sep == "." else "."
        s = s.replace(thousands_sep, "").replace(decimal_sep, ".")
    elif "," in s or "." in s:
        sep = "," if "," in s else "."
        head, _, tail = s.rpartition(sep)
        if len(tail) == 2 and s.count(sep) == 1:
            s = head.replace(sep, "") + "." + tail
        else:
            s = s.replace(sep, "")
    try:
        value = Decimal(s)
    except InvalidOperation:
        return norm_text(raw)
    if negative:
        value = -value
    return str(value.quantize(Decimal("0.01")))


def norm_currency(raw: str) -> str:
    s = collapse(raw).casefold().rstrip(".")
    return CURRENCY_MAP.get(s, s.upper())


NORMALIZERS = {"text": norm_text, "date": norm_date,
               "money": norm_money, "currency": norm_currency}


def normalize(kind: str, raw) -> str | None:
    """Canonical comparison form of a raw extracted or golden value."""
    if raw is None:
        return None
    s = str(raw)
    if s.strip().casefold() in NONE_WORDS:
        return None
    return NORMALIZERS[kind](s)
