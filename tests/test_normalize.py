"""The normalizer policies, pinned case by case."""

from app.normalize import normalize


def test_money_us_format():
    assert normalize("money", "$1,308.13") == "1308.13"
    assert normalize("money", "-$50.00") == "-50.00"


def test_money_european_format():
    assert normalize("money", "3.522,40 EUR") == "3522.40"
    assert normalize("money", "1.480") == "1480.00"     # 3 digits = thousands


def test_money_french_space_thousands():
    assert normalize("money", "2 700,00 €") == "2700.00"


def test_money_bare_and_symbol_variants():
    assert normalize("money", "480") == "480.00"
    assert normalize("money", "£4,800.00") == "4800.00"
    assert normalize("money", "A$1,298.00") == "1298.00"


def test_dates_all_corpus_formats_to_iso():
    assert normalize("date", "2026-05-14") == "2026-05-14"
    assert normalize("date", "May 14, 2026") == "2026-05-14"
    assert normalize("date", "14.05.2026") == "2026-05-14"
    assert normalize("date", "05/14/2026") == "2026-05-14"
    assert normalize("date", "14 May 2026") == "2026-05-14"


def test_slash_dates_fall_back_to_day_first_when_month_is_impossible():
    assert normalize("date", "14/05/2026") == "2026-05-14"


def test_unparseable_values_degrade_to_text_not_crash():
    assert normalize("date", "next Tuesday") == "next tuesday"
    assert normalize("money", "TBD") == "tbd"


def test_currency_symbols_and_codes():
    assert normalize("currency", "$") == "USD"
    assert normalize("currency", "eur") == "EUR"
    assert normalize("currency", "£") == "GBP"
    assert normalize("currency", "A$") == "AUD"


def test_none_words_become_none():
    assert normalize("text", None) is None
    assert normalize("text", "") is None
    assert normalize("text", "null") is None
    assert normalize("money", "N/A") is None


def test_text_collapses_whitespace_and_case():
    assert normalize("text", "  ACME  Office\nSupply ") == "acme office supply"
